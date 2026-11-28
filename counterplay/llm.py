"""Thin LLM wrapper: OpenRouter (default) or Anthropic, with disk cache,
retries, JSON/pydantic validation, a running cost counter and a hard budget guard.

Env: PROVIDER, OPENROUTER_API_KEY / ANTHROPIC_API_KEY, MODEL_ACTOR, MODEL_SYNTH, BUDGET_USD.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import threading
from pathlib import Path
from typing import Any, TypeVar

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

CACHE_DIR = Path(os.getenv("CACHE_DIR", ROOT / "outputs" / "cache"))
COST_FILE = Path(os.getenv("COST_FILE", ROOT / "outputs" / "llm_cost.json"))
PROVIDER = os.getenv("PROVIDER", "openrouter")
MODEL_ACTOR = os.getenv("MODEL_ACTOR", "anthropic/claude-haiku-5.5")
MODEL_SYNTH = os.getenv("MODEL_SYNTH", "anthropic/claude-sonnet-5.5")
BUDGET_USD = float(os.getenv("BUDGET_USD", "10"))
OFFLINE = os.getenv("COUNTERPLAY_OFFLINE") == "1"  # cache-only (make demo)

# $/token fallback if the provider returns no cost (per 1M tokens: in, out)
_FALLBACK_PRICE = {
    "anthropic/claude-haiku-5.5": (0.10, 0.50),
    "anthropic/claude-sonnet-5.5": (2.00, 10.00),
}

# Models where reasoning can be switched off (Sonnet 5.5 refuses: "Reasoning is mandatory").
NO_REASONING_MODELS = {"anthropic/claude-haiku-5.5", MODEL_ACTOR}

T = TypeVar("T", bound=BaseModel)
_lock = threading.Lock()


class BudgetExceeded(RuntimeError):
    pass


class CacheMiss(RuntimeError):
    pass


# ---------------------------------------------------------------- cost ledger
def _read_ledger() -> dict:
    if COST_FILE.exists():
        return json.loads(COST_FILE.read_text())
    return {"total_usd": 0.0, "calls": 0, "cache_hits": 0, "by_model": {}}


def _write_ledger(d: dict) -> None:
    COST_FILE.parent.mkdir(parents=True, exist_ok=True)
    COST_FILE.write_text(json.dumps(d, indent=2))


def spent() -> float:
    return _read_ledger()["total_usd"]


def remaining() -> float:
    return BUDGET_USD - spent()


def _record(model: str, cost: float, usage: dict) -> None:
    with _lock:
        d = _read_ledger()
        d["total_usd"] = round(d["total_usd"] + cost, 6)
        d["calls"] += 1
        m = d["by_model"].setdefault(model, {"usd": 0.0, "calls": 0, "in": 0, "out": 0})
        m["usd"] = round(m["usd"] + cost, 6)
        m["calls"] += 1
        m["in"] += usage.get("prompt_tokens", 0)
        m["out"] += usage.get("completion_tokens", 0)
        _write_ledger(d)


def _cache_hit() -> None:
    with _lock:
        d = _read_ledger()
        d["cache_hits"] += 1
        _write_ledger(d)


def estimate_usd(model: str, n_calls: int, tokens_in: int = 3000, tokens_out: int = 250) -> float:
    pin, pout = _FALLBACK_PRICE.get(model, (2.0, 10.0))
    return n_calls * (tokens_in * pin + tokens_out * pout) / 1e6


def guard_batch(model: str, n_calls: int, **kw) -> float:
    """Raise BudgetExceeded if an estimated batch would overrun the budget."""
    est = estimate_usd(model, n_calls, **kw)
    if est > remaining():
        raise BudgetExceeded(
            f"Batch of {n_calls} calls on {model} estimated ${est:.2f} > remaining ${remaining():.2f}"
        )
    return est


# ---------------------------------------------------------------- cache
def _key(model: str, messages: list[dict], seed: int, extra: dict) -> str:
    blob = json.dumps({"m": model, "msg": messages, "seed": seed, **extra}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def _cache_get(k: str) -> dict | None:
    p = CACHE_DIR / k[:2] / f"{k}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _cache_put(k: str, value: dict) -> None:
    p = CACHE_DIR / k[:2] / f"{k}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- providers
async def _call_openrouter(client: httpx.AsyncClient, model, messages, max_tokens, temperature, seed, json_mode, reasoning=False):
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "seed": seed,
        "usage": {"include": True},
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if not reasoning and model in NO_REASONING_MODELS:
        body["reasoning"] = {"enabled": False}  # otherwise hidden reasoning eats max_tokens
    r = await client.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
        json=body,
        timeout=120,
    )
    r.raise_for_status()
    d = r.json()
    if "error" in d:
        raise RuntimeError(d["error"])
    text = d["choices"][0]["message"]["content"] or ""
    usage = d.get("usage", {})
    cost = usage.get("cost")
    if cost is None:
        pin, pout = _FALLBACK_PRICE.get(model, (2.0, 10.0))
        cost = (usage.get("prompt_tokens", 0) * pin + usage.get("completion_tokens", 0) * pout) / 1e6
    return text, usage, float(cost)


async def _call_anthropic(client: httpx.AsyncClient, model, messages, max_tokens, temperature, seed, json_mode, reasoning=False):
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    msgs = [m for m in messages if m["role"] != "system"]
    r = await client.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
        json={"model": model.split("/")[-1], "system": system, "messages": msgs,
              "max_tokens": max_tokens, "temperature": temperature},
        timeout=120,
    )
    r.raise_for_status()
    d = r.json()
    text = "".join(b.get("text", "") for b in d["content"])
    u = d.get("usage", {})
    usage = {"prompt_tokens": u.get("input_tokens", 0), "completion_tokens": u.get("output_tokens", 0)}
    pin, pout = _FALLBACK_PRICE.get(model, (2.0, 10.0))
    return text, usage, (usage["prompt_tokens"] * pin + usage["completion_tokens"] * pout) / 1e6


# ---------------------------------------------------------------- public API
_sem = asyncio.Semaphore(int(os.getenv("LLM_CONCURRENCY", "16")))


async def acomplete(
    messages: list[dict],
    *,
    model: str | None = None,
    seed: int = 0,
    max_tokens: int = 600,
    temperature: float = 0.7,
    json_mode: bool = False,
    reasoning: bool = False,
    client: httpx.AsyncClient | None = None,
) -> str:
    model = model or MODEL_ACTOR
    k = _key(model, messages, seed, {"t": temperature, "j": json_mode, "mt": max_tokens, "r": reasoning})
    hit = _cache_get(k)
    if hit is not None:
        _cache_hit()
        return hit["text"]
    if OFFLINE:
        raise CacheMiss(k)
    if remaining() <= 0:
        raise BudgetExceeded(f"Budget ${BUDGET_USD} used up (spent ${spent():.2f})")

    call = _call_openrouter if PROVIDER == "openrouter" else _call_anthropic
    own = client is None
    client = client or httpx.AsyncClient()
    try:
        delay = 1.0
        for attempt in range(5):
            try:
                async with _sem:
                    text, usage, cost = await call(client, model, messages, max_tokens, temperature, seed, json_mode, reasoning)
                break
            except (httpx.HTTPError, RuntimeError, KeyError) as e:
                status = getattr(getattr(e, "response", None), "status_code", None)
                if status in (400, 401, 402, 403) or attempt == 4:
                    raise
                await asyncio.sleep(delay)
                delay *= 2
    finally:
        if own:
            await client.aclose()
    _record(model, cost, usage)
    _cache_put(k, {"model": model, "text": text, "usage": usage, "cost": cost})
    return text


def extract_json(text: str) -> Any:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1)
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=0)
    return json.loads(text[start:])


async def acomplete_model(messages: list[dict], schema: type[T], **kw) -> T:
    """Call, parse JSON, validate with pydantic. One repair retry on failure."""
    text = await acomplete(messages, json_mode=True, **kw)
    try:
        return schema.model_validate(extract_json(text))
    except (ValidationError, json.JSONDecodeError, ValueError) as e:
        repair = messages + [
            {"role": "assistant", "content": text},
            {"role": "user", "content": f"Invalid: {str(e)[:400]}. Reply with corrected JSON only."},
        ]
        text = await acomplete(repair, json_mode=True, **kw)
        return schema.model_validate(extract_json(text))


def complete(messages: list[dict], **kw) -> str:
    return asyncio.run(acomplete(messages, **kw))


if __name__ == "__main__":
    print(complete([{"role": "user", "content": "Reply with the word OK."}], max_tokens=5, temperature=0))
    print(json.dumps(_read_ledger(), indent=2))
