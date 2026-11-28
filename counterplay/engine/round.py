"""The Atenos loop for one simulated run.

1 CHOOSE MOVE -> for each round: 5 NEXT ROUND (surprises) -> 2 ACTORS REACT ->
3 UPDATE WORLD -> 4 COMPANY RESPONDS.   (6 COMPARE lives in compare.py)
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict
from pathlib import Path

import yaml

from counterplay.actors import actor as A
from counterplay.engine import company, surprises
from counterplay.engine.levers import LEVERS, Ctx
from counterplay.world import economics as E
from counterplay.world.calibrate import initial_state
from counterplay.world.params import v
from counterplay.world.state import ROUNDS, WorldState

ROOT = Path(__file__).resolve().parents[2]
MOVES_FILE = Path(__file__).parent / "moves.yaml"
GEN_MOVES = ROOT / "outputs" / "moves_generated.yaml"


def load_moves() -> dict:
    m = yaml.safe_load(MOVES_FILE.read_text(encoding="utf-8"))
    if GEN_MOVES.exists():
        m.update(yaml.safe_load(GEN_MOVES.read_text(encoding="utf-8")) or {})
    return m


# ───────────────────────────────────────── step 1
def apply_move(s: WorldState, move: dict) -> None:
    kw = dict(cause_type="move", actor="move")
    s.set("alloc", dict(move["alloc"]), f"MOVE: spearhead €6M -> SEA €{move['alloc']['sea']}M / US €{move['alloc']['us']}M",
          evidence=["spearhead_budget.csv:Total"], **kw)
    tr = move.get("tariff_response", "surcharge")
    s.tariff_response = tr
    if tr == "surcharge":
        pct = float(move.get("surcharge_pct", 12))
        s.set("surcharge_sep_pct", pct, f"MOVE: tariff response = {pct:.0f}% surcharge on US separator invoices",
              evidence=["decisions.csv:hold-us-prices"], **kw)
        for o in s.orders:
            if o.planned_ship > "2026-11-30":
                o.surcharge_pct = pct
    elif tr == "hold":
        s.set("surcharge_sep_pct", 0.0, "MOVE: tariff response = hold US list prices, absorb the tariff",
              evidence=["decisions.csv:hold-us-prices"], **kw)
    elif tr == "us_assembly":
        s.set("us_assembly_from_round", 3, "MOVE: tariff response = bring US final assembly forward (duty on modules only from Q3-2027)",
              evidence=["decisions.csv:hold-us-prices"], **kw)
        if s.alloc.get("us", 0) < 1.5:
            s.flags["one_off_cost_eur"] = s.flags.get("one_off_cost_eur", 0) + v("us_assembly_cost_eur")
    if "surcharge_pump_pct" in move:
        s.set("surcharge_pump_pct", float(move["surcharge_pump_pct"]), "MOVE: US pump surcharge set to "
              f"{move['surcharge_pump_pct']}%", evidence=["price_position_monthly.csv:surcharge demo-env"], **kw)
    elif move.get("alloc", {}).get("us", 0) >= 6:
        s.set("surcharge_pump_pct", 6.0, "MOVE: US price response funded by the spearhead, pump surcharge 12% -> 6%",
              evidence=["price_position_monthly.csv:surcharge demo-env"], **kw)
    if move.get("grant_price_protection"):
        company._grant_pp(s)
    # fixes (M4 and chat variants)
    for fx in move.get("fixes", []):
        apply_fix(s, fx)


FIXES = {
    "realign_incentives": "At the December 2026 review: extend the 1.5x accelerator to SEA, pay SEA new hires commission "
                          "from month one, count group/SEA growth in the sales director's bonus and SEA revenue in the exec LTI",
    "rebate_out_of_growth_budget": "Pay the Harbor Ridge rebate from the US channel margin, not the international growth budget",
    "weekly_brno_instrument": "Read Brno US hours weekly (not every 31 days) with a pre-agreed playbook: overtime + 2 temp fitters on first breach",
    "price_protect_overlap": "Grant price protection to the 4 requesting customers and pair it with service renewals at list",
    "tariff_contingency": "Pre-agree: if a US-EU tariff deal lands, drop surcharges and move €2M of unspent spearhead to the US",
    "lost_on_price_t12m": "Read lost-on-price as a trailing-12-month share, not the latest month",
}


def apply_fix(s: WorldState, fx: str) -> None:
    kw = dict(cause_type="move", actor="move", evidence=["incentive_plan_2027.csv:Review"])
    if fx == "realign_incentives":
        s.set("incentive_aligned", True, "FIX: " + FIXES[fx], **kw)
    elif fx == "rebate_out_of_growth_budget":
        s.set("rebate_in_growth_budget", False, "FIX: " + FIXES[fx],
              **{**kw, "evidence": ["incentive_plan_2027.csv:Distributor rebate"]})
    elif fx == "weekly_brno_instrument":
        s.set("weekly_brno_instrument", True, "FIX: " + FIXES[fx],
              **{**kw, "evidence": ["instruments.csv:brno-assembly-hours"]})
    elif fx == "price_protect_overlap":
        company._grant_pp(s)
    elif fx == "tariff_contingency":
        s.set("tariff_contingency", True, "FIX: " + FIXES[fx],
              **{**kw, "evidence": ["instruments.csv:tariffs-end-probability"]})


# ───────────────────────────────────────── one run
async def run_one(move_id: str, move: dict, seed: int, inside_on: bool = True, verbose: bool = False,
                  forced_surprises: dict | None = None, scripted: dict | None = None) -> dict:
    """scripted: {(round, actor): decision dict} replays saved actor choices instead of calling the LLM
    (paired, zero-cost what-ifs and sensitivity analysis: same behaviour, different world)."""
    s = initial_state(inside_on=inside_on)
    rejections: list = []
    timeline: list[str] = []
    say = timeline.append

    say(f"=== {move_id}: {move['name']} | seed {seed} | {'outside+inside' if inside_on else 'OUTSIDE ONLY (ablation)'}")
    say("STEP 1 CHOOSE MOVE")
    n0 = len(s.trace)
    apply_move(s, move)
    for d in s.trace[n0:]:
        say(f"  {d.reason}")

    actors = A.actor_ids(inside_on)
    for r in range(1, 5):
        s.round = r
        label, start, end = ROUNDS[r - 1]
        say(f"\n--- ROUND {r}: {label} ---")
        hit = surprises.draw(s, r, seed, (forced_surprises or {}).get(r))
        say(f"STEP 5 NEXT ROUND / surprises: {', '.join(hit) if hit else 'none'}")

        say("STEP 2 ACTORS REACT")
        if scripted is not None:
            decisions = [A.Decision(**{k: v for k, v in scripted[(r, a)].items() if k in A.Decision.model_fields})
                         if (r, a) in scripted else A.Decision(lever="do_nothing", intensity=0, rationale="(not in script)",
                                                              evidence=["decisions.csv:spearhead-southeast-asia"], confidence=0)
                         for a in actors]
        else:
            decisions = await asyncio.gather(*[A.decide(s, a, seed, rejections) for a in actors])

        say("STEP 3 UPDATE WORLD")
        for a, d in zip(actors, decisions):
            lever = LEVERS[d.lever]
            parents = [p for p in [s.last_delta(*lever.triggers)] if p is not None] if lever.triggers else []
            n0 = len(s.trace)
            lever.effect(s, Ctx(a, d.lever, d.intensity, d.evidence, d.rationale, parents))
            s.actor_log.append({"round": r, "actor": a, "side": A.cards()[a]["side"], **d.model_dump(),
                                "deltas": [x.id for x in s.trace[n0:]]})
            say(f"  [{A.cards()[a]['side'][:3]}] {a:18s} -> {d.lever} ({d.intensity:.1f}) :: {d.rationale}  "
                f"{{{', '.join(d.evidence[:2])}}}")
        if any(o.shipped_on is None and not o.cancelled for o in s.orders):
            n0 = len(s.trace)
            E.run_brno(s, start, end)
            for x in s.trace[n0:]:
                say(f"  * {x.reason}")
        out = E.settle_round(s, r)
        m, n = s.us_eq_margin[r]
        say(f"  = revenue {sum(out.values())/1e6:.1f} €M (US {out['United States']/1e6:.1f}, SEA {out['Southeast Asia']/1e6:.1f}); "
            f"US equipment margin {m/n*100:.1f}%; renewals {s.renewal_rate*100:.0f}%; rebate €{s.rebates[r]/1e3:.0f}k; "
            f"budget diverted €{s.budget_diverted:.2f}M")

        say("STEP 4 COMPANY RESPONDS")
        for x in company.respond(s, move.get("policy", "as_planned")):
            alts = ", ".join(f"{a['id']}={a['projected_value_eur']/1e6:.2f}" for a in x["alternatives"])
            say(f"  {x['issue']}: picked {x['picked']} ({x['desc']})  [alternatives €M: {alts}]")
        if s.flags.get("incentive_change_requested") and not s.incentive_aligned and r == 1:
            s.note("incentive_locked", "Incentive change requested but the plan only changes at fiscal-year start: "
                   "locked for all of 2027 (review was December 2026)", "mechanic",
                   evidence=["incentive_plan_2027.csv:Reviewed each December"],
                   parents=[s.last_delta("incentive_lobby")] if s.last_delta("incentive_lobby") is not None else [])
            say("  ! incentive change requested, but the plan is locked for 2027")

    k = E.kpis(s)
    k["one_off_cost_eur_m"] = s.flags.get("one_off_cost_eur", 0) / 1e6
    say("\nSTEP 6 (per run) KPIs: " + ", ".join(f"{a}={b:.2f}" for a, b in k.items()))
    if verbose:
        print("\n".join(timeline))
    return {
        "move": move_id, "seed": seed, "inside_on": inside_on, "kpis": k,
        "trace": [asdict(d) for d in s.trace], "actors": s.actor_log, "company": s.company_log,
        "surprises": s.surprise_log, "rejections": rejections,
        "flags": {k2: v2 for k2, v2 in s.flags.items() if k2 not in ("sea_uplift", "sea_uplift_plan")},
        "orders": [asdict(o) for o in s.orders], "timeline": timeline,
    }


def script_of(run: dict) -> dict:
    return {(a["round"], a["actor"]): a for a in run["actors"]}


def replay_runs(saved: list[dict], move: dict, forced: dict | None = None) -> list[dict]:
    """Re-run saved runs (same seeds, same actor decisions) under a changed move or changed parameters."""
    return [asyncio.run(run_one(r["move"], move, r["seed"], inside_on=r["inside_on"], forced_surprises=forced,
                                scripted=script_of(r))) for r in saved]
