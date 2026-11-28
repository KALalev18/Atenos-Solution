"""N seeded runs per move. Results go to outputs/runs/<variant>/<move>_<seed>.json.

python -m counterplay.engine.montecarlo --moves M1 M2 M3 --runs 6
python -m counterplay.engine.montecarlo --moves M1 --runs 6 --outside-only
python -m counterplay.engine.montecarlo --moves M1 --runs 3 --tariff hold
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from counterplay import llm
from counterplay.actors.actor import actor_ids
from counterplay.engine.round import load_moves, run_one

ROOT = Path(__file__).resolve().parents[2]
RUNS_DIR = ROOT / "outputs" / "runs"
MAX_CALLS_WITHOUT_OK = 2000


def variant_name(inside_on: bool, tariff: str | None, tag: str | None = None) -> str:
    v = "main" if inside_on else "outside_only"
    if tariff:
        v += f"_tariff-{tariff}"
    if tag:
        v += f"_{tag}"
    return v


def estimate_calls(moves: list[str], runs: int, inside_on: bool) -> int:
    return len(moves) * runs * 4 * len(actor_ids(inside_on))


async def run_many(moves: list[str], runs: int, inside_on: bool = True, tariff: str | None = None,
                   tag: str | None = None, overrides: dict | None = None, seed0: int = 1,
                   save: bool = True, forced: dict | None = None) -> list[dict]:
    allm = load_moves()
    jobs = []
    for mid in moves:
        mv = dict(allm[mid])
        if tariff:
            mv["tariff_response"] = tariff
        if overrides:
            mv.update(overrides)
        for seed in range(seed0, seed0 + runs):
            jobs.append(run_one(mid, mv, seed, inside_on=inside_on, forced_surprises=forced))
    results = await asyncio.gather(*jobs)
    if save:
        d = RUNS_DIR / variant_name(inside_on, tariff, tag)
        d.mkdir(parents=True, exist_ok=True)
        for r in results:
            (d / f"{r['move']}_{r['seed']}.json").write_text(json.dumps(r, default=str, ensure_ascii=False), encoding="utf-8")
    return results


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--moves", nargs="+", default=["M1", "M2", "M3"])
    ap.add_argument("--runs", type=int, default=6)
    ap.add_argument("--outside-only", action="store_true")
    ap.add_argument("--tariff", choices=["hold", "surcharge", "us_assembly"])
    ap.add_argument("--yes", action="store_true", help="allow > 2000 calls")
    ap.add_argument("--force-deal", action="store_true", help="force the scripted Jan-2027 tariff deal in R1")
    a = ap.parse_args(argv)
    inside = not a.outside_only
    n = estimate_calls(a.moves, a.runs, inside)
    est = llm.estimate_usd(llm.MODEL_ACTOR, n, tokens_in=1300, tokens_out=130)
    print(f"Planned: {n} actor calls (~${est:.2f}); spent so far ${llm.spent():.3f} of ${llm.BUDGET_USD}")
    if n > MAX_CALLS_WITHOUT_OK and not a.yes:
        sys.exit("More than 2000 calls: rerun with --yes after the user approves.")
    llm.guard_batch(llm.MODEL_ACTOR, n, tokens_in=1300, tokens_out=130)
    forced = {1: ["tariff_deal"]} if a.force_deal else None
    res = asyncio.run(run_many(a.moves, a.runs, inside, a.tariff, tag="forced-deal" if a.force_deal else None, forced=forced))
    rej = sum(len(r["rejections"]) for r in res)
    print(f"Done: {len(res)} runs, {rej} rejected actor outputs; spent ${llm.spent():.3f}")


if __name__ == "__main__":
    main()
