"""Initial WorldState at 2026-11-23 and the baselines, straight from the CSVs."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from counterplay.data import load
from counterplay.world.params import v
from counterplay.world.state import Order, WorldState


@lru_cache(maxsize=1)
def baselines() -> dict:
    rm = load("revenue_margin_monthly")
    last12 = rm[rm.month >= "2025-12"]
    by = last12.groupby(["market", "product_line"]).net_revenue_eur.sum()
    hr = load("harbor_ridge_monthly")
    hr = hr.assign(q=pd.PeriodIndex(hr.month, freq="M").asfreq("Q").astype(str))
    qv = hr.groupby("q").volume_at_constant_prices_eur.sum().to_dict()
    # 2026Q4: Oct + Nov flash, December estimated as November again
    nov = hr.loc[hr.month == "2026-11", "volume_at_constant_prices_eur"].item()
    qv["2026Q4"] = qv["2026Q4"] + nov
    em = load("us_equipment_margin_monthly")
    em12 = em[em.month >= "2025-12"].groupby("product_line")
    list_pre = {}  # pre-surcharge list value per line, last 12 months
    for line, g in em12:
        list_pre[line] = (g.list_value_eur / (1 + g.surcharge_pct / 100)).sum()
    r = load("us_service_contract_renewals")
    latest = r.sort_values("anniversary_date").groupby("contract_id").tail(1)
    book = latest[latest.outcome.isin(["renewed at list price", "not yet due", "in negotiation"])]
    return {
        "revenue_last12": float(last12.net_revenue_eur.sum()),
        "rev_market_line": {f"{m}|{l}": float(x) for (m, l), x in by.items()},
        "rev_market": last12.groupby("market").net_revenue_eur.sum().to_dict(),
        "prior_year_q_volume": {  # for the Harbor Ridge rebate (2027 vs 2026)
            1: qv["2026Q1"], 2: qv["2026Q2"], 3: qv["2026Q3"], 4: qv["2026Q4"],
        },
        "us_list_pre_last12": list_pre,
        "service_book_eur": float(book.annual_value_eur.sum()),
        "service_contracts": int(len(book)),
        "us_service_rev_last12": float(by[("United States", "Lifecycle service")]),
    }


def initial_state(inside_on: bool = True) -> WorldState:
    s = WorldState(inside_on=inside_on)
    o = load("us_separator_orders_open")
    c = load("customers").set_index("customer_id")
    r = load("us_service_contract_renewals")
    due = r[(r.outcome.isin(["not yet due", "in negotiation"]))].set_index("customer_id").anniversary_date.to_dict()
    for _, x in o.iterrows():
        done = {"in final assembly": v("done_share_final_assembly"),
                "in assembly": v("done_share_in_assembly")}.get(x.status, 0.0)
        s.orders.append(Order(
            order_id=x.order_id, customer_id=x.customer_id, customer=x.customer_name, segment=x.segment,
            list_eur=float(x.order_value_eur_list), hours_planned=float(x.assembly_hours_planned),
            hours_left=float(x.assembly_hours_planned) * (1 - done), planned_ship=x.planned_ship_date,
            status=x.status, price_protection_requested=x.price_protection_requested == "yes",
            has_service_contract=c.loc[x.customer_id, "us_service_contract"] == "yes",
            service_due=due.get(x.customer_id),
        ))
    b = load("brno_assembly_hours_weekly").set_index("week_start").loc["2026-11-23"]
    s.fitters_us = int(b.fitters_on_us_orders)
    s.overtime_h = float(b.overtime_hours_us)
    s.absence_h = float(b.absence_and_training_hours_us)
    s.brno_weekly_log = [("2026-11-09", 372), ("2026-11-16", 368)]
    pr = load("us_tariffs_end_probability_daily").set_index("date").probability_pct
    s.tariff_end_prob = float(pr["2026-11-23"])
    s.fx_usd_per_eur = float(load("fx_usd_eur_ecb").usd_per_eur.iloc[-1])
    q = load("us_service_renewals_quarterly").set_index("quarter")
    s.renewal_rate = float(q.loc["2026-Q3", "renewal_rate_pct"]) / 100
    s.service_annual_value = baselines()["service_book_eur"]
    s.sea_growth = v("sea_market_growth")
    if not inside_on:
        # Ablation: the company's own side is taken from the official dashboard.
        s.official_brno_reading = 410.0
        s.rebate_in_growth_budget = False
    else:
        # The breach that already happened before "today": weekly data vs the 31-day instrument.
        f = s.set("fitters_us", s.fitters_us, "Two Brno separator fitters left (2026-11-06, 2026-11-20); "
                  "10 fitters on US orders", "mechanic",
                  evidence=["events_log.csv:Second Brno fitter leaves", "brno_assembly_hours_weekly.csv:2026-11-23"])
        s.note("brno_breach", "Brno US hours 372 (wk 2026-11-09), 368 (wk 2026-11-16), 376 planned (wk 2026-11-23) "
               "< 400 tripwire; official instrument still says 410 (read 2026-10-19, cadence every 31 days)",
               "mechanic", evidence=["brno_assembly_hours_weekly.csv:2026-11-09", "instrument_readings.csv:410",
                                     "decisions.csv:brno-assembly"], parents=[f])
    return s
