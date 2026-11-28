"""Deterministic economics. No LLM here: actors only pick levers, this module
turns state into numbers. Pure functions first, then the round settlement
that writes every change to the causal trace."""
from __future__ import annotations

import pandas as pd

from counterplay.world.calibrate import baselines
from counterplay.world.params import SEA_RAMP, US_RAMP, v
from counterplay.world.state import ROUNDS, WorldState

CHRISTMAS_WEEKS = {"2026-12-21", "2026-12-28"}
# The 31-day instrument: last read 2026-10-19; the 2026-11-19 reading was never taken
# (decisions.csv still says "last reading 410"), so the next ones fall on these dates.
OFFICIAL_READINGS = ["2026-12-20", "2027-01-20", "2027-02-20", "2027-03-23"]


# ───────────────────────────────────────────────────────── pure margin maths
def margin_pct(list_pre: float, cogs_ratio: float, duty_pct: float, surcharge_pct: float = 0.0,
               commission_pct: float = 23.0, duty_base: float = 1.0) -> float:
    """US delivered-duty-paid margin on net revenue.

    Invoice L = list * (1 + surcharge). Harbor Ridge takes commission on L,
    duty is charged on L (customs value; `duty_base` < 1 when only imported
    modules pay duty). COGS does not move with the surcharge.
    """
    L = list_pre * (1 + surcharge_pct / 100)
    net = L * (1 - commission_pct / 100)
    duty = L * duty_base * duty_pct / 100
    cogs = list_pre * cogs_ratio
    return (net - cogs - duty) / net if net else 0.0


def surcharge_to_restore(target_margin: float, cogs_ratio: float, duty_pct: float,
                         commission_pct: float = 23.0) -> float:
    """Surcharge % that restores `target_margin` (closed form of margin_pct)."""
    c = 1 - commission_pct / 100
    d = duty_pct / 100
    # (c - d) - cogs/(1+s) = target*c  ->  1+s = cogs / (c - d - target*c)
    denom = c - d - target_margin * c
    return (cogs_ratio / denom - 1) * 100


def rebate(volume_const: float, prior_year_volume_const: float, rate: float = 0.03) -> float:
    """Harbor Ridge growth rebate: 3% of the YoY increase in quarterly volume at constant prices."""
    return max(0.0, volume_const - prior_year_volume_const) * rate


def brno_week_hours(s: WorldState, week: str) -> float:
    if not s.inside_on:
        h = s.official_brno_reading  # ablation: believe the dashboard
    else:
        fitters = s.fitters_us + sum(n for w, n in s.temp_fitters_pending if w <= week)
        h = fitters * v("hours_per_fitter_week") + s.overtime_h - s.absence_h + s.extra_capacity_h
    if week in CHRISTMAS_WEEKS:
        h *= v("christmas_capacity_factor")
    return max(h, 0.0)


def weeks(start: str, end: str) -> list[str]:
    d0 = pd.Timestamp(start)
    d0 = d0 - pd.Timedelta(days=d0.weekday())
    return [d.strftime("%Y-%m-%d") for d in pd.date_range(d0, end, freq="7D")]


# ───────────────────────────────────────────────────────── Brno scheduler
def run_brno(s: WorldState, start: str, end: str) -> None:
    """Earliest-due-date scheduling of open US orders on Brno hours, week by week."""
    first_breach_logged = any(d.var == "brno_breach" for d in s.trace)
    for wk in weeks(start, end):
        _instrument(s, wk)
        cap = brno_week_hours(s, wk)
        s.brno_weekly_log.append((wk, round(cap)))
        if cap < 400 and not first_breach_logged and wk not in CHRISTMAS_WEEKS:
            first_breach_logged = True
            s.note("brno_breach", f"Brno US hours {cap:.0f} < 400 in week {wk}; official instrument still shows "
                   f"{s.official_brno_reading:.0f} (cadence every 31 days)", "mechanic",
                   evidence=["brno_assembly_hours_weekly.csv:2026-11-16", "instruments.csv:brno-assembly-hours"],
                   parents=[p for p in [s.last_delta("fitters_us", "overtime_h")] if p is not None])
        for o in sorted([o for o in s.orders if o.shipped_on is None and not o.cancelled],
                        key=lambda o: o.planned_ship):
            if cap <= 0:
                break
            use = min(cap, o.hours_left)
            o.hours_left -= use
            cap -= use
            if o.hours_left <= 1e-6:
                week_end = (pd.Timestamp(wk) + pd.Timedelta(days=4)).strftime("%Y-%m-%d")
                o.shipped_on = max(o.planned_ship, week_end) if week_end > o.planned_ship else o.planned_ship
                if o.shipped_on > o.planned_ship:
                    days = (pd.Timestamp(o.shipped_on) - pd.Timestamp(o.planned_ship)).days
                    s.note("order_slip", f"{o.order_id} ({o.customer}) ships {days} days late ({o.shipped_on})",
                           "mechanic", evidence=[f"us_separator_orders_open.csv:{o.order_id}"],
                           parents=[p for p in [s.last_delta("brno_breach")] if p is not None],
                           eur_impact=-o.list_eur * v("lead_time_volume_penalty_per_slip"))
    for o in s.orders:
        if o.shipped_on is None and not o.cancelled and o.planned_ship <= end:
            if not any(d.var == "order_slip" and o.order_id in d.reason for d in s.trace):
                s.note("order_slip", f"{o.order_id} ({o.customer}) not finished by {end} "
                       f"({o.hours_left:.0f} h left; planned {o.planned_ship})", "mechanic",
                       evidence=[f"us_separator_orders_open.csv:{o.order_id}"],
                       parents=[p for p in [s.last_delta("brno_breach")] if p is not None],
                       eur_impact=-o.list_eur * v("lead_time_volume_penalty_per_slip"))


# ───────────────────────────────────────────────────────── settlement
def _growth(rate: float, r: int) -> float:
    return (1 + rate) ** (r / 4)


def effective_alloc(s: WorldState, market: str) -> float:
    if s.budget_total <= 0:
        return 0.0
    keep = max(0.0, 1 - (s.budget_diverted + s.finance_freeze) / s.budget_total)
    return s.alloc.get(market, 0.0) * keep


def settle_round(s: WorldState, r: int) -> dict:
    """Book revenue, margin, renewals and rebate for round r (1..4). Returns the round's numbers."""
    b = baselines()
    label, start, end = ROUNDS[r - 1]
    rm = b["rev_market_line"]
    out: dict[str, float] = {}

    # Europe: grows with its market, no actors
    for m in ("Nordics", "Rest of Europe"):
        out[m] = b["rev_market"][m] / 4 * _growth(v("europe_growth"), r)

    # Southeast Asia
    sea_base = b["rev_market"]["Southeast Asia"] / 4 * _growth(s.sea_growth, r)
    sea_alloc = effective_alloc(s, "sea")
    sea_up = (v("sea_uplift_full_eur_m") * 1e6 * SEA_RAMP[r - 1] * (sea_alloc / 6.0)
              * s.sea_effort * (0.4 + 0.6 * s.sea_hire_fill) * (1 - 0.3 * s.sea_competition))
    out["Southeast Asia"] = sea_base + sea_up
    s.flags.setdefault("sea_uplift", {})[r] = sea_up
    plan = v("sea_uplift_full_eur_m") * 1e6 * SEA_RAMP[r - 1] * (s.alloc.get("sea", 0) / 6.0)
    s.flags.setdefault("sea_uplift_plan", {})[r] = plan
    if plan > 0 and sea_up < 0.85 * plan:
        cause = _main_sea_cause(s)
        s.note("sea_shortfall", f"SEA spearhead delivers {sea_up/plan*100:.0f}% of planned uplift in {label} "
               f"(effort {s.sea_effort*100:.0f}%, hiring {s.sea_hire_fill*100:.0f}%)", "mechanic",
               evidence=["spearhead_budget.csv:Total"], parents=[cause] if cause is not None else [],
               eur_impact=sea_up - plan)

    # United States: equipment
    fx_gap = (s.fx_usd_per_eur / 1.1165 - 1) * 100  # stronger EUR -> pricier in USD
    gap_pump = s.price_gap_pump + (s.surcharge_pump_pct - 12.0) + fx_gap
    gap_sep = s.price_gap_sep + s.surcharge_sep_pct + fx_gap
    el = v("price_elasticity_per_pt")
    chan = 1 - 0.15 * s.channel_push_competitors
    us_g = _growth(v("us_market_growth"), r)
    pump_mult = max(0.3, 1 - el * (gap_pump - 110.0)) * chan * s.us_volume_mult
    sep_mult = max(0.3, 1 - el * (gap_sep - 101.4)) * chan * (1 - s.lead_time_penalty) * s.us_volume_mult
    duty_base = v("us_assembly_duty_base") if (s.us_assembly_from_round and r >= s.us_assembly_from_round) else 1.0

    margin_eur = net_eq = vol_const = 0.0
    for line, cogs_key, mult, sur, duty in (
        ("Dosing pumps", "cogs_ratio_dosing", pump_mult, s.surcharge_pump_pct, s.duty_pump_pct),
        ("Process pumps", "cogs_ratio_process", pump_mult, s.surcharge_pump_pct, s.duty_pump_pct),
    ):
        lp = b["us_list_pre_last12"][line] / 4 * us_g * mult
        L = lp * (1 + sur / 100)
        net = L * (1 - v("commission_pct") / 100)
        margin_eur += net * margin_pct(lp, v(cogs_key), duty, sur)
        net_eq += net
        vol_const += lp
    # separators: R1 = the open-order backlog; later rounds = new orders at run-rate
    if r == 1:
        for o in s.orders:
            if o.cancelled:
                continue
            sur = 0.0 if o.price_protected else o.surcharge_pct
            L = o.list_eur * (1 + sur / 100)
            net = L * (1 - v("commission_pct") / 100)
            margin_eur += net * margin_pct(o.list_eur, v("cogs_ratio_separators"), s.duty_sep_pct, sur, duty_base=duty_base)
            net_eq += net
            vol_const += o.list_eur
    else:
        lp = b["us_list_pre_last12"]["Separators"] / 4 * us_g * sep_mult
        L = lp * (1 + s.surcharge_sep_pct / 100)
        net = L * (1 - v("commission_pct") / 100)
        margin_eur += net * margin_pct(lp, v("cogs_ratio_separators"), s.duty_sep_pct, s.surcharge_sep_pct, duty_base=duty_base)
        net_eq += net
        vol_const += lp
    us_alloc = effective_alloc(s, "us")
    us_up = (v("us_uplift_full_eur_m") * 1e6 * US_RAMP[r - 1] * (us_alloc / 6.0)
             * s.us_effort * (1 - 0.5 * s.channel_push_competitors))
    s.us_eq_margin[r] = (margin_eur, net_eq)
    s.us_eq_volume_const[r] = vol_const

    # United States: service contracts
    due = v("service_contracts_due_per_quarter")
    # surcharged, unprotected customers who also hold a service contract; weight scales with the surcharge (12% = 1)
    exposed_w = sum(o.surcharge_pct / 12.0 for o in s.orders
                    if o.has_service_contract and o.surcharge_pct > 0 and not o.price_protected)
    slipped_svc = sum(1 for o in s.orders if o.has_service_contract and _is_slipped(s, o))
    rate = (v("base_renewal_rate") - 0.12 * s.renewal_pressure - 0.08 * s.local_service_pressure
            - 0.01 * exposed_w - 0.01 * slipped_svc + (0.06 if s.renewal_discount_offered else 0.0))
    rate = min(0.99, max(0.5, rate))
    kept = round(due * rate)
    lapsed_value = (due - kept) * v("avg_contract_value")
    pid = s.last_delta("renewal_pressure", "local_service_pressure", "renewal_discount_offered", "order_slip")
    s.set("renewal_rate", kept / due, f"{kept} of {int(due)} US service contracts renew ({label})", "mechanic",
          evidence=["us_service_renewals_quarterly.csv:2026-Q3"], parents=[pid] if pid is not None else [],
          eur_impact=-lapsed_value)
    s.renewals_due_total += int(due)
    s.renewals_kept_total += kept
    s.service_annual_value = max(0.0, s.service_annual_value - lapsed_value)
    disc = (1 - v("renewal_discount_pct") / 100 * (kept / due) / 4) if s.renewal_discount_offered else 1.0
    other_service = (b["us_service_rev_last12"] - b["service_book_eur"]) / 4
    us_service = (s.service_annual_value / 4) * disc + other_service

    out["United States"] = net_eq + us_up + us_service
    s.revenue[r] = out

    # Harbor Ridge rebate, paid from the international growth budget
    rb = rebate(vol_const, b["prior_year_q_volume"][r])
    s.rebates[r] = rb
    if rb > 0 and s.rebate_in_growth_budget:
        s.set("budget_diverted", s.budget_diverted + rb / 1e6,
              f"Harbor Ridge 3% growth rebate €{rb/1e3:.0f}k paid from the international growth budget ({label})",
              "mechanic", actor="harbor_ridge",
              evidence=["incentive_plan_2027.csv:Distributor rebate", "harbor_ridge_monthly.csv:quarterly_growth_rebate_eur"],
              eur_impact=-rb)
    return out


def _instrument(s: WorldState, wk: str) -> None:
    """Leadership reads Brno hours (weekly if the move adds that instrument, else on the 31-day dates)
    and, on a breach, approves the plant's pending request (or its pre-agreed playbook)."""
    if not s.inside_on or s.flags.get("brno_approved"):
        return
    wk_end = (pd.Timestamp(wk) + pd.Timedelta(days=6)).strftime("%Y-%m-%d")
    due = s.weekly_brno_instrument or any(wk <= d <= wk_end for d in OFFICIAL_READINGS)
    if not due:
        return
    last = s.brno_weekly_log[-1][1] if s.brno_weekly_log else 376
    s.official_brno_reading = float(last)
    if last >= 400:
        return
    lag = 0 if s.weekly_brno_instrument else 1  # a meeting to decide
    req = s.flags.get("brno_request") or ({"kind": "temp_fitters", "n": 2} if s.weekly_brno_instrument else None)
    rid = s.note("brno_reading", f"Leadership instrument reads Brno {last:.0f} h < 400 in week {wk}"
                 f"{' (weekly instrument)' if s.weekly_brno_instrument else ' (31-day instrument)'}", "company",
                 actor="company", evidence=["instruments.csv:brno-assembly-hours"],
                 parents=[p for p in [s.last_delta("brno_breach")] if p is not None])
    s.flags["brno_seen_week"] = wk
    if not req:
        s.flags["brno_seen_no_request"] = wk
        return
    start = (pd.Timestamp(wk) + pd.Timedelta(weeks=lag + v("temp_fitter_lag_weeks"))).strftime("%Y-%m-%d")
    if req["kind"] == "temp_fitters":
        s.temp_fitters_pending.append((start, req["n"]))
    else:
        s.extra_capacity_h += v("tampere_hours_week") * min(1, req["n"] / 4)
    s.flags["brno_approved"] = wk
    s.note("brno_approval", f"COMPANY: approves {req['kind']} ({req['n']}) for Brno, productive from {start}", "company",
           actor="company", parents=[rid])


def _main_sea_cause(s: WorldState) -> int | None:
    """The single change that cost the SEA uplift most (effort > hiring > competition, by their weight in the uplift)."""
    w = {"sea_effort": 1.0, "sea_hire_fill": 0.6, "sea_competition": -0.3}
    best, score = None, 0.0
    for d in s.trace:
        if d.var in w and isinstance(d.before, (int, float)) and isinstance(d.after, (int, float)):
            loss = (d.before - d.after) * w[d.var]
            if loss > score:
                best, score = d.id, loss
    return best


def _is_slipped(s: WorldState, o) -> bool:
    return o.cancelled or any(d.var == "order_slip" and o.order_id in d.reason for d in s.trace)


# ───────────────────────────────────────────────────────── KPIs
def kpis(s: WorldState) -> dict:
    b = baselines()
    rev = sum(sum(x.values()) for x in s.revenue.values())
    m = sum(x[0] for x in s.us_eq_margin.values())
    n = sum(x[1] for x in s.us_eq_margin.values())
    slipped = sum(1 for o in s.orders if _is_slipped(s, o))
    sea_up = sum(s.flags.get("sea_uplift", {}).values())
    sea_plan = sum(s.flags.get("sea_uplift_plan", {}).values())
    return {
        "revenue_2027_eur_m": rev / 1e6,
        "revenue_growth_pct": (rev / b["revenue_last12"] - 1) * 100,
        "us_equipment_margin_pct": m / n * 100 if n else 0.0,
        "orders_slipped": slipped,
        "orders_cancelled": sum(1 for o in s.orders if o.cancelled),
        "renewal_rate_pct": s.renewals_kept_total / s.renewals_due_total * 100 if s.renewals_due_total else 0.0,
        "budget_left_eur_m": max(0.0, s.budget_total - s.budget_diverted - s.finance_freeze),
        "sea_uplift_eur_m": sea_up / 1e6,
        "sea_uplift_vs_plan_pct": sea_up / sea_plan * 100 if sea_plan else 0.0,
        "us_revenue_eur_m": sum(x["United States"] for x in s.revenue.values()) / 1e6,
        "sea_revenue_eur_m": sum(x["Southeast Asia"] for x in s.revenue.values()) / 1e6,
    }
