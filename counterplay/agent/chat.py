"""'What if ...' chat. The LLM only parses the question into the moves schema
(constrained JSON); everything else is the deterministic engine.

Instant answer: deterministic economics of the variant vs its base move.
Full answer: a small Monte Carlo (runs=2-4) in the background; ask "results".
"""
from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path

from pydantic import BaseModel, Field

from counterplay import llm
from counterplay.agent.watch import STATE_DIR
from counterplay.engine.round import FIXES, load_moves
from counterplay.world.economics import margin_pct, surcharge_to_restore
from counterplay.world.params import v

ROOT = Path(__file__).resolve().parents[2]


class Variation(BaseModel):
    base_move: str = Field(pattern=r"^M[1-4]$")
    surcharge_pct: float | None = Field(default=None, ge=0, le=40)
    tariff_response: str | None = Field(default=None, pattern=r"^(hold|surcharge|us_assembly)$")
    alloc_sea: float | None = Field(default=None, ge=0, le=6)
    alloc_us: float | None = Field(default=None, ge=0, le=6)
    fixes: list[str] = []
    force_tariff_deal: bool = False
    summary: str = ""


PARSE = """Turn the leadership team's question into JSON for the Counterplay simulator. Moves:
M1 SEA spearhead (€6M SEA, 12% separator surcharge); M2 US spearhead; M3 split 3/3; M4 = M1 + fixes.
Fields: base_move (M1-M4), surcharge_pct (0-40, US separator surcharge), tariff_response (hold|surcharge|us_assembly),
alloc_sea and alloc_us (€M, sum 6), fixes (subset of FIXLIST), force_tariff_deal (bool), summary (<=15 words).
Only set fields the question changes. JSON only.""".replace("FIXLIST", str(list(FIXES)))


async def parse(question: str) -> Variation:
    msgs = [{"role": "system", "content": PARSE}, {"role": "user", "content": question}]
    return await llm.acomplete_model(msgs, Variation, model=llm.MODEL_ACTOR, temperature=0, max_tokens=300)


def to_overrides(x: Variation) -> dict:
    o: dict = {}
    if x.surcharge_pct is not None:
        o["surcharge_pct"] = x.surcharge_pct
        o["tariff_response"] = "surcharge" if x.surcharge_pct > 0 else "hold"
    if x.tariff_response:
        o["tariff_response"] = x.tariff_response
    if x.alloc_sea is not None or x.alloc_us is not None:
        sea = x.alloc_sea if x.alloc_sea is not None else 6 - (x.alloc_us or 0)
        o["alloc"] = {"sea": sea, "us": 6 - sea}
    if x.fixes:
        base = load_moves()[x.base_move].get("fixes", [])
        o["fixes"] = sorted(set(base) | {f for f in x.fixes if f in FIXES})
    return o


def instant(x: Variation) -> str:
    """Deterministic, no actors: what the margin maths alone says."""
    c = v("cogs_ratio_separators")
    base = load_moves()[x.base_move]
    s0 = float(base.get("surcharge_pct", 0)) if base.get("tariff_response") == "surcharge" else 0.0
    s1 = x.surcharge_pct if x.surcharge_pct is not None else s0
    if x.tariff_response in ("hold", "us_assembly") and x.surcharge_pct is None:
        s1 = 0.0
    duty = 2.0 if x.force_tariff_deal else 15.0
    m0, m1 = margin_pct(1, c, 15, s0) * 100, margin_pct(1, c, duty, s1) * 100
    el = v("price_elasticity_per_pt")
    return (f"Instant (economics only): separator margin {m0:.1f}% -> {m1:.1f}% at {duty:.0f}% duty and {s1:.0f}% surcharge; "
            f"price gap vs local rivals {101.4 + s0:.1f} -> {101.4 + s1:.1f} (~{-el*(s1-s0)*100:+.1f}% US separator volume). "
            f"Note: commission and duty are charged on the surcharge too; restoring 31% would need "
            f"{surcharge_to_restore(0.31, c, duty):.0f}%.")


ROWS = (("revenue_2027_eur_m", "revenue 2027 €M"), ("us_equipment_margin_pct", "US equipment margin %"),
        ("orders_slipped", "late US orders (of 11)"), ("renewal_rate_pct", "US renewal rate %"),
        ("budget_left_eur_m", "spearhead budget left €M"), ("sea_uplift_vs_plan_pct", "SEA uplift vs plan %"))


def _paired_table(base: list[dict], var: list[dict], noise_check: bool) -> str:
    """Seed-by-seed differences (common random numbers). Median delta and range across seeds."""
    import numpy as np
    bk = {r["seed"]: r["kpis"] for r in base}
    lines = []
    for key, name in ROWS:
        d = [v["kpis"][key] - bk[v["seed"]][key] for v in var if v["seed"] in bk]
        if not d:
            continue
        med, lo, hi = float(np.median(d)), min(d), max(d)
        b = float(np.median([bk[v["seed"]][key] for v in var if v["seed"] in bk]))
        tag = ""
        if noise_check and lo < 0 < hi:
            tag = "  ~ noise (sign differs across runs)"
        elif abs(med) < 1e-9 and lo == hi == 0:
            tag = "  = no change"
        lines.append(f"{name:26s} {b:8.2f} -> {b+med:8.2f}  ({med:+.2f}; runs {lo:+.2f}..{hi:+.2f}){tag}")
    return "\n".join(lines)


def paired_mechanics(x: "Variation") -> str:
    """Instant, exact: same 6 saved runs, same actor decisions, new move. Isolates the mechanical effect."""
    from counterplay.engine.compare import load_runs
    from counterplay.engine.round import replay_runs
    saved = [r for r in load_runs("main") if r["move"] == x.base_move]
    if not saved:
        return ""
    mv = {**load_moves()[x.base_move], **to_overrides(x)}
    forced = {1: ["tariff_deal"]} if x.force_tariff_deal else None
    var = replay_runs(saved, mv, forced)
    return (f"Same {len(saved)} runs, same actor behaviour, new move (exact, paired by seed):\n"
            + _paired_table(saved, var, noise_check=False))


def _job_file() -> Path:
    return STATE_DIR / "chat_job.json"


def _run_bg(x: Variation, runs: int) -> None:
    from counterplay.engine.montecarlo import run_many
    from counterplay.engine.compare import summarize
    ov = to_overrides(x)
    forced = {1: ["tariff_deal"]} if x.force_tariff_deal else None
    try:
        res = asyncio.run(run_many([x.base_move], runs, overrides=ov, forced=forced, save=False))
        from counterplay.engine.compare import load_runs
        base = [r for r in load_runs("main") if r["move"] == x.base_move and r["seed"] <= runs]
        var = summarize(res)[x.base_move]
        top = var["cascades"][0]["chain"] if var["cascades"] else []
        txt = (f"What if: {x.summary or json.dumps(to_overrides(x))}\n"
               f"Behaviour re-simulated ({runs} new runs, actors free to react), paired with baseline seeds 1-{runs}:\n"
               + _paired_table(base, res, noise_check=True)
               + (f"\nTop cascade: {' -> '.join(top)}" if top else "")
               + "\n'~ noise' = runs disagree on the sign; trust the exact mechanical answer.")
        _job_file().write_text(json.dumps({"status": "done", "text": txt}), encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        _job_file().write_text(json.dumps({"status": "error", "text": f"Simulation failed: {e}"}), encoding="utf-8")


def ask(question: str, runs: int = 3) -> str:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    x = asyncio.run(parse(question))
    _job_file().write_text(json.dumps({"status": "running", "question": question}), encoding="utf-8")
    try:
        mech = paired_mechanics(x)
    except Exception as e:  # noqa: BLE001
        mech = f"(paired replay unavailable: {e})"
    threading.Thread(target=_run_bg, args=(x, runs), daemon=True).start()
    return (f"Parsed as {x.base_move} with {json.dumps(to_overrides(x))}"
            f"{' + forced tariff deal' if x.force_tariff_deal else ''}.\n{instant(x)}\n\n{mech}\n\n"
            f"Now re-simulating behaviour ({runs} runs x 4 rounds x 14 actors); send 'results' in about a minute.")


def results() -> str:
    f = _job_file()
    if not f.exists():
        return "No simulation has been requested yet. Ask 'what if ...'."
    j = json.loads(f.read_text(encoding="utf-8"))
    return j["text"] if j["status"] != "running" else f"Still running: {j.get('question')}"
