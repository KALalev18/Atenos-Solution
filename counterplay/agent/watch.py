"""Daily watch: evaluate every instrument as of a date, straight from the raw
data files, compare with what leadership's official reading says, and raise
alerts when a status changes. Re-simulates the decisions that rest on the
assumption (cache-backed) and writes a digest.

python -m counterplay.agent.watch --as-of 2026-11-23
"""
from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from counterplay.data import load

ROOT = Path(__file__).resolve().parents[2]
STATE_DIR = Path(os.getenv("COUNTERPLAY_STATE", ROOT / "outputs" / "agent"))

# Scripted by the Atenos demo environment but left out of the data (README).
# Exact days are not given: we assume mid-January and 1 February (flagged).
SCRIPTED_EVENTS = [
    {"date": "2027-01-15", "kind": "tariff_deal", "text": "US-EU tariff deal announced (scripted in the demo env; day assumed)",
     "tariff_end_prob": 85, "duty_sep": 15.0, "duty_pump": 15.0},
    {"date": "2027-02-01", "kind": "tariffs_end", "text": "US tariffs on EU goods end (scripted in the demo env; day assumed)",
     "tariff_end_prob": 100, "duty_sep": 2.0, "duty_pump": 1.7},
]


@dataclass
class Reading:
    instrument_id: str
    question: str
    value: float | None
    unit: str
    status: str
    official_value: float | None
    official_status: str | None
    official_date: str | None
    as_of_row: str
    note: str = ""


def _band(text: str, x: float) -> bool:
    t = str(text).strip().lower()
    if m := re.match(r"below ([\d.]+)", t):
        return x < float(m.group(1))
    if m := re.match(r"([\d.]+) or more", t):
        return x >= float(m.group(1))
    if m := re.match(r"([\d.]+) to ([\d.]+)", t):
        return float(m.group(1)) <= x < float(m.group(2))
    return False


def status(inst: pd.Series, x: float | None) -> str:
    if x is None:
        return "no data"
    for col in ("holding", "weakened", "not_holding"):
        if _band(inst[col], x):
            return col.replace("_", " ")
    return "unknown"


def _scripted(as_of: str) -> dict:
    st = {}
    for e in SCRIPTED_EVENTS:
        if e["date"] <= as_of:
            st = e
    return st


def latest(instrument_id: str, as_of: str) -> tuple[float | None, str, str]:
    """Value of the instrument's underlying series as of a date, at its own granularity."""
    month = as_of[:7]
    sc = _scripted(as_of)
    if instrument_id == "tariff-rate":
        ts = load("tariff_schedule")
        sep = ts[ts.product_group.str.startswith("Process equipment")]
        sep = sep[(sep.effective_from.fillna("0000") <= as_of)]
        val = float(sep.iloc[-1].tariff_pct)
        if sc:
            val = sc["duty_sep"]
        return val, f"tariff_schedule.csv:{sep.iloc[-1].effective_from}", ""
    if instrument_id == "brno-assembly-hours":
        b = load("brno_assembly_hours_weekly")
        b = b[b.week_start <= as_of]
        r = b.iloc[-1]
        return float(r.assembly_hours_us_orders), f"brno_assembly_hours_weekly.csv:{r.week_start}", \
            f"weekly ({r.basis}); fitters on US orders {r.fitters_on_us_orders}"
    if instrument_id == "renewals":
        q = load("us_service_renewals_quarterly").dropna(subset=["reading_date"])
        q = q[q.reading_date <= as_of]
        if q.empty:
            return None, "", ""
        r = q.iloc[-1]
        c = load("us_service_contract_renewals")
        cut = min(as_of, "2026-11-23")  # contract outcomes are known up to the data's "today"
        cur = c[(c.anniversary_date <= cut) & (c.quarter > r.quarter)]
        run = ""
        if len(cur):
            ok = (cur.outcome == "renewed at list price").sum()
            run = f"current quarter so far: {ok} of {len(cur)} renewed at list" + (" (data ends 2026-11-23)" if as_of > cut else "")
        return float(r.renewal_rate_pct), f"us_service_renewals_quarterly.csv:{r.quarter}", run
    if instrument_id == "us-duty-rate":
        d = load("us_duty_rate_eu_dosing_pumps_monthly")
        d = d[d.month < month] if as_of[8:] < "05" else d[d.month <= month]
        val = float(d.iloc[-1].effective_duty_rate_pct)
        if sc:
            val = sc["duty_pump"] if sc["kind"] == "tariffs_end" else val
        return val, f"us_duty_rate_eu_dosing_pumps_monthly.csv:{d.iloc[-1].month}", ""
    if instrument_id == "tariffs-end-probability":
        p = load("us_tariffs_end_probability_daily")
        p = p[p.date <= as_of]
        val = float(p.iloc[-1].probability_pct)
        if sc:
            val = float(sc["tariff_end_prob"])
        return val, f"us_tariffs_end_probability_daily.csv:{p.iloc[-1].date}", ""
    if instrument_id == "lost-on-price":
        lp = load("us_lost_deals_price_share_monthly")
        lp = lp[(lp.month < month) | ((lp.month == month) & (as_of >= "2026-11-23"))]
        r = lp.iloc[-1]
        return float(r.price_share_pct), f"us_lost_deals_price_share_monthly.csv:{r.month}", \
            f"trailing 12 months {r.trailing_12m_price_share_pct:.1f}%"
    return None, "", ""


def official(instrument_id: str, as_of: str) -> tuple[float | None, str | None]:
    rd = load("instrument_readings")
    rd = rd[(rd.instrument_id == instrument_id) & (rd.read_at <= as_of)].sort_values("read_at")
    if rd.empty:
        return None, None
    return float(rd.iloc[-1].value), rd.iloc[-1].read_at


def evaluate(as_of: str) -> list[Reading]:
    out = []
    for _, inst in load("instruments").iterrows():
        val, row, note = latest(inst.instrument_id, as_of)
        ov, od = official(inst.instrument_id, as_of)
        out.append(Reading(inst.instrument_id, inst.question, val, inst.unit, status(inst, val), ov,
                           status(inst, ov) if ov is not None else None, od, row, note))
    return out


# ───────────────────────────────────────── proposed new instruments (from the simulation)
def new_instruments(as_of: str) -> list[dict]:
    out = []
    b = load("brno_assembly_hours_weekly")
    b = b[b.week_start <= as_of].tail(3)
    out.append({"id": "brno-hours-weekly", "why": "31-day cadence missed the breach (F3)",
                "value": ", ".join(f"{r.week_start}: {r.assembly_hours_us_orders}" for r in b.itertuples()),
                "breach": bool((b.assembly_hours_us_orders < 400).any())})
    lp = load("us_lost_deals_price_share_monthly")
    lp = lp[(lp.month < as_of[:7]) | ((lp.month == as_of[:7]) & (as_of >= "2026-11-23"))].tail(1)
    if len(lp):
        out.append({"id": "lost-on-price-t12m", "why": "monthly reading is noisy (F5)",
                    "value": f"{lp.iloc[0].trailing_12m_price_share_pct:.1f}% (monthly {lp.iloc[0].price_share_pct:.1f}%)",
                    "breach": False})
    out.append({"id": "incentive-review-deadline", "why": "the 2027 plan locks at the December review (F1)",
                "value": "December 2026 review" + (" - OPEN NOW" if "2026-12-01" <= as_of <= "2026-12-31" else
                                                   (" - upcoming" if as_of < "2026-12-01" else " - locked for 2027")),
                "breach": "2026-11-23" <= as_of <= "2026-12-31"})
    out.append({"id": "growth-budget-leakage", "why": "Harbor Ridge rebate is paid from the growth budget (F2)",
                "value": "rebate settles quarterly; any US recovery draws on the €6M", "breach": False})
    return out


# ───────────────────────────────────────── alerts and digest
def _load_state() -> dict:
    p = STATE_DIR / "watch_state.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _save_state(st: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    (STATE_DIR / "watch_state.json").write_text(json.dumps(st, indent=1))


def alerts(readings: list[Reading], prev: dict, as_of: str) -> list[str]:
    a = []
    for r in readings:
        was = prev.get(r.instrument_id, {}).get("status")
        if r.value is None:
            continue
        if was and was != r.status:
            a.append(f"STATUS CHANGE {r.instrument_id}: {was} -> {r.status} ({r.value:g} {r.unit}, {r.as_of_row})")
        if r.official_status and r.official_status != r.status:
            key = f"gap_{r.instrument_id}"
            if not prev.get(key):
                a.append(f"BLIND SPOT {r.instrument_id}: data says {r.value:g} ({r.status}), the official reading "
                         f"says {r.official_value:g} ({r.official_status}) from {r.official_date}")
    for e in SCRIPTED_EVENTS:
        if prev.get("as_of", "0000") < e["date"] <= as_of:
            a.append(f"EVENT {e['date']}: {e['text']}")
    if prev.get("as_of", "0000") < "2026-12-01" <= as_of:
        a.append("DEADLINE: the December incentive review is open. Realign the 2027 plan now or it is locked for all of 2027.")
    return a


def resim_note(alert: str) -> str:
    """Point an alert at the simulated consequences (cache-backed results in outputs/compare.json)."""
    cj = ROOT / "outputs" / "compare.json"
    if not cj.exists():
        return ""
    c = json.loads(cj.read_text(encoding="utf-8"))
    m1 = c["main"].get("M1", {})
    m4 = c["main"].get("M4", {})
    if "brno" in alert:
        f3 = [d["F3"] for d in m1.get("details", [])]
        slipped = sorted(x["orders_slipped"] for x in f3)
        m4s = sorted(d["F3"]["orders_slipped"] for d in m4.get("details", [])) if m4 else []
        return (f"Re-simulated (M1, {len(f3)} runs): leadership sees it ~{f3[0]['blind_weeks'] if f3 else '?'} weeks late; "
                f"late/cancelled US orders per run {slipped}. With a weekly instrument + playbook (M4): {m4s}. "
                "Suggested play: approve 2 temporary fitters + overtime now.")
    if "tariff" in alert.lower() or "duty" in alert.lower() or "EVENT" in alert:
        tf = c.get("tariff_flip", {})
        if tf and tf.get("margin", {}).get("M1"):
            mg = tf["margin"]["M1"]
            return (f"Re-simulated with the deal (forced, {tf.get('m1_deal_runs', 0)} runs): US equipment margin under the SEA plan "
                    f"{mg['no_deal']:.0f}% -> {mg['deal']:.0f}%. The proposal's premise (US uncompetitive at 15%) is gone and its own "
                    "revisit rule (duty < 5%) fires. Pre-agreed play (M4): drop US surcharges, move €2M of unspent spearhead to the US.")
    if "renewals" in alert:
        return f"Re-simulated (M1): median 2027 renewal rate {m1['kpis']['renewal_rate_pct']['median']:.0f}%."
    if "incentive" in alert.lower():
        f1 = m1.get("findings", {}).get("F1", 0)
        return (f"In {f1}/{m1.get('n', 0)} simulated runs the sales force drifts to the US under the 2027 plan; "
                f"median SEA uplift {m1['kpis']['sea_uplift_vs_plan_pct']['median']:.0f}% of plan.")
    return ""


def digest(as_of: str, persist: bool = True) -> str:
    prev = _load_state()
    rs = evaluate(as_of)
    al = alerts(rs, prev, as_of)
    lines = [f"Counterplay daily watch, {as_of}"]
    said = set()
    for a in al:
        lines.append(f"! {a}")
        n = resim_note(a)
        if n and n not in said:
            said.add(n)
            lines.append(f"  -> {n}")
    lines.append("Instruments (data vs official reading):")
    for r in rs:
        off = f" | official {r.official_value:g} ({r.official_status}, {r.official_date})" if r.official_value is not None else ""
        lines.append(f"  - {r.instrument_id}: {r.value if r.value is not None else '-'} {r.unit} [{r.status}]{off}"
                     f"{' | ' + r.note if r.note else ''}")
    lines.append("Missing instruments the simulation recommends:")
    for n in new_instruments(as_of):
        lines.append(f"  - {n['id']}: {n['value']}{'  <-- ACT' if n['breach'] else ''} ({n['why']})")
    if persist:
        st = {r.instrument_id: asdict(r) for r in rs}
        st["as_of"] = as_of
        for r in rs:
            if r.official_status and r.official_status != r.status:
                st[f"gap_{r.instrument_id}"] = True
        _save_state(st)
        (STATE_DIR / "digests").mkdir(parents=True, exist_ok=True)
        (STATE_DIR / "digests" / f"{as_of}.txt").write_text("\n".join(lines), encoding="utf-8")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default="2026-11-23")
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args()
    if a.fresh and (STATE_DIR / "watch_state.json").exists():
        (STATE_DIR / "watch_state.json").unlink()
    print(digest(a.as_of))
