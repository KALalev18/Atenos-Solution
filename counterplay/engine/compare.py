"""STEP 6 COMPARE: distributions, finding detectors, cascade frequencies,
ablation, and the auto-generated strengthened move (M4).

python -m counterplay.engine.compare            # aggregate everything -> outputs/compare.json
python -m counterplay.engine.compare --make-m4  # write outputs/moves_generated.yaml from M1's weaknesses
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import yaml

from counterplay.engine.round import FIXES, GEN_MOVES, load_moves
from counterplay.world.economics import margin_pct, surcharge_to_restore
from counterplay.world.params import v

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "outputs" / "runs"
OUT = ROOT / "outputs" / "compare.json"

KPIS = [
    ("revenue_growth_pct", "Revenue growth 2027 vs last 12 m", "%"),
    ("us_equipment_margin_pct", "US equipment margin", "%"),
    ("orders_slipped", "Open US orders late/cancelled (of 11)", ""),
    ("renewal_rate_pct", "US service renewal rate 2027", "%"),
    ("budget_left_eur_m", "Spearhead budget left (after diversions)", "€M"),
    ("sea_uplift_vs_plan_pct", "SEA uplift delivered vs plan", "%"),
    ("severe_cascades", "Severe cascades per run", ""),
]

DRIFT_LEVERS = {"focus_effort_us", "chase_na_accelerator", "hiring_stalls", "attrition_risk", "push_us_sales_office"}

FINDINGS = {
    "F1": ("Incentive plan pulls the sales force away from the SEA bet",
           "realign_incentives", "By the December 2026 incentive review"),
    "F2": ("Harbor Ridge rebate is paid out of the spearhead's own budget",
           "rebate_out_of_growth_budget", "Before the 2027 budget is released (January 2027)"),
    "F3": ("Brno tripwire fired weeks before leadership's instrument could see it",
           "weekly_brno_instrument", "This week (orders ship from 30 Nov)"),
    "F4": ("Surcharge -> price protection -> service lapses are one cascade, not three issues",
           "price_protect_overlap", "Before the Brindlemoor (4 Dec) and Rushholt (20 Dec) renewals"),
    "F5": ("October's 30% lost-on-price is a one-month dip; trailing 12 m is 43%",
           "lost_on_price_t12m", "Next instrument reading"),
    "F6": ("A low-probability tariff deal flips the SEA-vs-US logic",
           "tariff_contingency", "Pre-agree now; trigger when the deal lands"),
}


# ───────────────────────────────────────── loading
def load_runs(variant: str = "main") -> list[dict]:
    d = RUNS / variant
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))] if d.exists() else []


# ───────────────────────────────────────── cascades
def _label(d: dict) -> str:
    if d["cause_type"] == "lever":
        return f"{d['actor']}:{d['lever']}"
    if d["cause_type"] == "surprise":
        return d["actor"]
    if d["cause_type"] == "company":
        return f"company:{d['var']}"
    if d["cause_type"] == "move":
        return f"move:{d['var']}"
    return d["var"]


def chains(run: dict) -> list[tuple[tuple[str, ...], float]]:
    tr = {d["id"]: d for d in run["trace"]}
    children = defaultdict(list)
    for d in run["trace"]:
        for p in d["parents"]:
            children[p].append(d["id"])
    out = []
    for d in run["trace"]:
        if children[d["id"]]:
            continue  # only leaves
        path, cur, seen = [], d, set()
        while cur and cur["id"] not in seen:
            seen.add(cur["id"])
            lab = _label(cur)
            if not path or path[-1] != lab:
                path.append(lab)
            cur = tr.get(cur["parents"][0]) if cur["parents"] else None
        path = tuple(reversed(path))
        impact = d.get("eur_impact", 0.0)
        if len(path) >= 2:
            out.append((path, impact))
    return out


def severe(chain: tuple, impact: float) -> bool:
    kpi_end = chain[-1] in ("order_slip", "order_cancel", "renewal_rate", "budget_diverted", "sea_shortfall") or "cancel" in chain[-1]
    return len(chain) >= 3 and (kpi_end or abs(impact) >= 250_000)


def _distinct(path: tuple) -> tuple:
    out = []
    for x in path:
        if x not in out:
            out.append(x)
    return tuple(out)


def cascade_families(rs: list[dict]) -> tuple[Counter, dict]:
    """Count, per run, every distinct-node prefix (length >= 3) of a severe chain; keep the
    most frequent, preferring longer chains, without listing a prefix of an equally frequent chain."""
    cnt, imp = Counter(), defaultdict(float)
    for r in rs:
        seen = {}
        for c, i in chains(r):
            if not severe(c, i):
                continue
            p = _distinct(c)
            for L in range(3, len(p) + 1):
                seen[p[:L]] = seen.get(p[:L], 0) + i
        for p, i in seen.items():
            cnt[p] += 1
            imp[p] += i
    # drop prefixes dominated by a longer chain with the same count
    keep = Counter()
    for p, n in cnt.items():
        if any(len(q) > len(p) and q[:len(p)] == p and m == n for q, m in cnt.items()):
            continue
        keep[p] = n
    ranked = Counter({p: n for p, n in keep.items()})
    return ranked, imp


# ───────────────────────────────────────── detectors
def detect(run: dict) -> dict[str, dict]:
    k = run["kpis"]
    acts = run["actors"]
    tr = run["trace"]
    res = {}
    drift = [a for a in acts if a["side"] == "inside" and a["lever"] in DRIFT_LEVERS
             and any("incentive_plan_2027" in e for e in a["evidence"])]
    sea_alloc = next((d["after"] for d in tr if d["var"] == "alloc"), "")
    has_sea = "'sea': 0.0" not in str(sea_alloc)
    res["F1"] = {"hit": bool(drift) and has_sea and k["sea_uplift_vs_plan_pct"] < 85,
                 "n_drift_choices": len(drift), "sea_uplift_vs_plan_pct": k["sea_uplift_vs_plan_pct"],
                 "actors": sorted({a["actor"] for a in drift}),
                 "evidence": sorted({e for a in drift for e in a["evidence"] if "incentive_plan" in e})}
    reb = [d for d in tr if d["var"] == "budget_diverted"]
    ring = [a for a in acts if a["lever"] == "ring_fence_budget"]
    diverted = max([d["after"] or 0 for d in reb] or [0])
    res["F2"] = {"hit": diverted > 0, "diverted_eur_m": diverted,
                 "cfo_noticed": bool(ring), "evidence": ["incentive_plan_2027.csv:Distributor rebate"]}
    seen = run["flags"].get("brno_seen_week")
    blind_weeks = None
    if seen:
        import pandas as pd
        blind_weeks = int((pd.Timestamp(seen) - pd.Timestamp("2026-11-09")).days / 7)
    breach = any(d["var"] == "brno_breach" for d in tr)
    # 2 weeks of blindness had already happened before "today" (breach on 2026-11-09); count what the move adds
    res["F3"] = {"hit": breach and (blind_weeks is None or blind_weeks > 2 or k["orders_slipped"] > 0), "blind_weeks": blind_weeks,
                 "orders_slipped": k["orders_slipped"],
                 "evidence": ["brno_assembly_hours_weekly.csv:2026-11-16", "instruments.csv:brno-assembly-hours"]}
    pp = any(a["lever"] in ("demand_price_protection", "pass_price_protection_requests") and a["intensity"] > 0 for a in acts)
    unprotected = any(o["price_protection_requested"] and o["surcharge_pct"] > 0 and not o["price_protected"]
                      for o in run.get("orders", []))
    low_ren = any(d["var"] == "renewal_rate" and (d["after"] or 1) < 0.9 for d in tr)
    res["F4"] = {"hit": pp and unprotected and low_ren, "renewal_rate_pct": k["renewal_rate_pct"],
                 "evidence": ["us_separator_orders_open.csv:price_protection_requested", "us_service_renewals_quarterly.csv:2026-Q3"]}
    res["F5"] = {"hit": True, "source": "instrument audit (agent/watch.py) - a reading error, not an actor behaviour",
                 "evidence": ["us_lost_deals_price_share_monthly.csv:2026-10"]}
    deal = any(c == "tariff_deal" for _, c in run["surprises"])
    res["F6"] = {"hit": deal, "evidence": ["us_tariffs_end_probability_daily.csv:2026-11-23"]}
    return res


# ───────────────────────────────────────── aggregation
def pct(xs, q):
    return float(np.percentile(xs, q)) if xs else float("nan")


def summarize(runs: list[dict]) -> dict:
    by = defaultdict(list)
    for r in runs:
        sev = [c for c, imp in chains(r) if severe(c, imp)]
        r["kpis"]["severe_cascades"] = len({c for c in sev})
        by[r["move"]].append(r)
    out = {}
    for m, rs in sorted(by.items()):
        kp = {}
        for key, _, _ in KPIS:
            xs = [r["kpis"][key] for r in rs]
            kp[key] = {"p10": pct(xs, 10), "median": pct(xs, 50), "p90": pct(xs, 90)}
        det = [detect(r) for r in rs]
        fr = {f: sum(d[f]["hit"] for d in det) for f in FINDINGS}
        cc, imp = cascade_families(rs)
        levers = Counter((a["actor"], a["lever"]) for r in rs for a in r["actors"])
        out[m] = {
            "n": len(rs), "kpis": kp, "findings": fr,
            "details": det,
            "cascades": [{"chain": list(c), "runs": n, "avg_eur_impact": imp[c] / n}
                         for c, n in sorted(cc.items(), key=lambda x: (-x[1], -len(x[0])))[:8]],
            "levers": [{"actor": a, "lever": l, "count": n} for (a, l), n in levers.most_common()],
            "rejections": sum(len(r["rejections"]) for r in rs),
            "actor_calls": sum(len(r["actors"]) for r in rs),
            "seeds": [r["seed"] for r in rs],
            "revenue_by_seed": {r["seed"]: r["kpis"]["revenue_2027_eur_m"] for r in rs},
            "deal_seeds": [r["seed"] for r in rs if any(c == "tariff_deal" for _, c in r["surprises"])],
        }
    return out


def tariff_flip(main: dict, forced: dict) -> dict:
    """M1 vs M2 revenue gap and US margin with and without the tariff deal (paired seeds)."""
    res = {"margin": {}}
    for m in ("M1", "M2"):
        if m in main and m in forced:
            res["margin"][m] = {"no_deal": main[m]["kpis"]["us_equipment_margin_pct"]["median"],
                                "deal": forced[m]["kpis"]["us_equipment_margin_pct"]["median"]}
    shift = 0
    for r in load_runs("main_forced-deal"):
        if r["move"] == "M1" and any(x["picked"] == "shift_budget_us" for x in r["company"]):
            shift += 1
    res["m1_shifted_budget_runs"] = shift
    res["m1_deal_runs"] = forced.get("M1", {}).get("n", 0)
    for name, src in (("no_deal", main), ("deal", forced)):
        if "M1" in src and "M2" in src:
            m1, m2 = src["M1"]["revenue_by_seed"], src["M2"]["revenue_by_seed"]
            seeds = [s for s in m1 if s in m2 and (name == "deal" or s not in src["M1"]["deal_seeds"])]
            gaps = [m2[s] - m1[s] for s in seeds]
            res[name] = {"m2_minus_m1_eur_m_median": float(np.median(gaps)) if gaps else None, "n": len(gaps)}
    return res


def strengtheners(summary: dict) -> dict:
    out = {}
    for m, s in summary.items():
        out[m] = [{"finding": f, "title": FINDINGS[f][0], "fix": FINDINGS[f][1], "fix_text": FIXES[FINDINGS[f][1]],
                   "runs": f"{n}/{s['n']}"} for f, n in s["findings"].items() if n >= max(1, s["n"] // 2) and f != "F5"]
    return out


def make_m4(summary: dict) -> dict:
    s = summary["M1"]
    fixes = [FINDINGS[f][1] for f, n in s["findings"].items() if f != "F5" and n >= max(1, s["n"] // 2)]
    # F6 is rare by construction (low probability) but high impact: always add the contingency
    if "tariff_contingency" not in fixes:
        fixes.append("tariff_contingency")
    base = dict(load_moves()["M1"])
    m4 = {**base, "name": "SEA spearhead + simulator fixes",
          "desc": "M1 strengthened with the fixes for M1's most frequent weaknesses: " + "; ".join(FIXES[f] for f in fixes),
          "fixes": fixes, "derived_from": {f: f"{n}/{s['n']} runs" for f, n in s["findings"].items()}}
    GEN_MOVES.parent.mkdir(parents=True, exist_ok=True)
    GEN_MOVES.write_text(yaml.safe_dump({"M4": m4}, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return m4


def economics_facts() -> dict:
    c = v("cogs_ratio_separators")
    return {
        "margin_5": margin_pct(1, c, 5) * 100, "margin_15": margin_pct(1, c, 15) * 100,
        "margin_15_sur12": margin_pct(1, c, 15, 12) * 100,
        "surcharge_to_restore_31": surcharge_to_restore(0.31, c, 15),
    }


def build() -> dict:
    main = summarize(load_runs("main"))
    out = {"main": main, "strengtheners": strengtheners(main), "economics": economics_facts()}
    abl = summarize(load_runs("outside_only"))
    if abl:
        out["ablation"] = {"outside_only": abl.get("M1"), "outside_inside": main.get("M1")}
    forced = summarize(load_runs("main_forced-deal"))
    if forced:
        out["tariff_deal_stress"] = forced
        out["tariff_flip"] = tariff_flip(main, forced)
    tv = {}
    for t in ("hold", "us_assembly"):
        s = summarize(load_runs(f"main_tariff-{t}"))
        if s:
            tv[t] = s.get("M1")
    if tv:
        tv["surcharge"] = main.get("M1")
        out["tariff_variants"] = tv
    OUT.write_text(json.dumps(out, default=str, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--make-m4", action="store_true")
    a = ap.parse_args()
    if a.make_m4:
        m4 = make_m4(summarize(load_runs("main")))
        print("M4 fixes:", m4["fixes"], m4["derived_from"])
    else:
        out = build()
        for m, s in out["main"].items():
            print(m, "findings", s["findings"], "rev med %.2f" % s["kpis"]["revenue_growth_pct"]["median"])
