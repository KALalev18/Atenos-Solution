"""Acceptance test: the six findings planted in the Vireon case, verified from the raw data.

The simulator must later rediscover these on its own; here we only prove that
the data supports them, with the exact numbers.
"""
import pandas as pd
import pytest

from counterplay.data import load


def _plan(component: str) -> str:
    ip = load("incentive_plan_2027")
    return ip.loc[ip.component == component, "terms"].item()


# 1 ── incentive plan works against the SEA proposal ─────────────────────────
def test_1_incentive_plan_points_to_us():
    assert "60% on US bookings growth through Harbor Ridge" in _plan("Sales leadership bonus")
    assert "opens its own US sales office in 2027" in _plan("US entry bonus")
    assert "1.5x commission applies only to bookings in North America" in _plan("New-market accelerator")
    assert "no new-market accelerator" in _plan("Southeast Asia quotas")
    assert "No commission in the first six months" in _plan("Southeast Asia new hires")
    lti = _plan("Executive long-term incentive")
    assert "Americas reach 25% of group revenue by end of 2028" in lti
    assert "Southeast Asia revenue does not count" in lti
    # the decision window
    assert "Reviewed each December; changed only at the start of a fiscal year" in _plan("Review")
    # the spearhead is SEA and the bulk of the budget is new SEA sales hires
    sb = load("spearhead_budget").set_index("use").eur_m
    assert sb["Total"] == 6.0
    assert sb["Sales team expansion in Singapore, Jakarta and Ho Chi Minh City"] == 2.5


def test_1b_americas_lti_is_out_of_reach_anyway():
    """Supporting number: Americas share of group revenue today vs the 25% LTI target."""
    rm = load("revenue_margin_monthly")
    last12 = rm[rm.month >= "2025-12"]
    share = last12.loc[last12.market == "United States", "net_revenue_eur"].sum() / last12.net_revenue_eur.sum()
    assert 0.13 < share < 0.16  # ~14.4%: the LTI pulls leaders to the US, SEA can never help it


# 2 ── Harbor Ridge rebate competes with the spearhead budget ────────────────
def test_2_rebate_paid_from_growth_budget():
    assert "paid from the international growth budget" in _plan("Distributor rebate")
    hr = load("harbor_ridge_monthly")
    q = hr.dropna(subset=["quarterly_growth_rebate_eur"])
    assert (q.quarterly_growth_rebate_eur == 0).mean() >= 0.5  # mostly zero since the tariffs


# 3 ── Brno tripwire already fired, unseen ───────────────────────────────────
def test_3_brno_tripwire_fired_silently():
    dec = load("decisions").set_index("decision_id")
    assert "Armed: last instrument reading 410" in dec.loc["brno-assembly", "tripwire_status_2026_11_23"]
    inst = load("instruments").set_index("instrument_id")
    assert inst.loc["brno-assembly-hours", "cadence"] == "every 31 days"
    w = load("brno_assembly_hours_weekly").set_index("week_start").assembly_hours_us_orders
    assert w["2026-11-09"] == 372
    assert w["2026-11-16"] == 368
    assert w["2026-11-23"] == 376  # plan
    # first breach of 400 is the week of 2026-11-09, after the last reading on 2026-10-19
    breach = w[(w.index > "2026-09-01") & (w < 400)]
    assert breach.index[0] == "2026-11-09"
    rd = load("instrument_readings")
    last = rd[rd.instrument_id == "brno-assembly-hours"].sort_values("read_at").iloc[-1]
    assert (last.read_at, last.value) == ("2026-10-19", 410)


def test_3b_brno_cannot_build_backlog_even_at_threshold():
    o = load("us_separator_orders_open")
    assert o.assembly_hours_planned.sum() == 8120
    weeks = (pd.Timestamp(o.planned_ship_date.max()) - pd.Timestamp("2026-11-23")).days / 7
    assert 376 * weeks < 400 * weeks < o.assembly_hours_planned.sum()


def test_3c_tallgrass_lead_time_threat():
    ev = load("events_log")
    row = ev[ev.event.str.contains("Tallgrass Pump Works opens a second US plant")]
    assert row.date.item() == "2026-05-14" and "8-week lead times" in row.event.item()
    p = load("us_pipeline_deals")
    lost = p[(p.outcome == "lost") & (p.closed_on >= "2025-11-24")]
    assert (lost.loss_reason == "Lead time").sum() >= 20


# 4 ── the customer cascade has started ──────────────────────────────────────
def test_4_cascade_started():
    o = load("us_separator_orders_open")
    assert len(o) == 11 and o.order_value_eur_list.sum() == 6_200_000
    pp = set(o.loc[o.price_protection_requested == "yes", "customer_name"])
    assert pp == {"Juniper Reach Poultry Processing", "Brindlemoor Regional Water Utility",
                  "Juniper Reach Wastewater Commission", "Rushholt Produce Packers"}
    q = load("us_service_renewals_quarterly").set_index("quarter")
    assert q.loc["2026-Q2", "renewal_rate_pct"] == pytest.approx(94.4, abs=0.1)
    assert q.loc["2026-Q3", "renewal_rate_pct"] == pytest.approx(84.2, abs=0.1)
    assert q.loc["2026-Q3", "lapsed_after_discount_request"] == 3
    r = load("us_service_contract_renewals")
    q3 = set(r[(r.quarter == "2026-Q3") & (r.discount_requested == "yes")].customer_name)
    assert q3 == {"Kettlewick Wastewater Commission", "Garnetholt Beverage Company", "Fenmoor Municipal Water District"}


def test_4b_price_protection_customers_renew_service_this_quarter():
    """Overlap: price-protection customers whose service contract is up in Q4 2026."""
    o = load("us_separator_orders_open")
    pp_ids = set(o.loc[o.price_protection_requested == "yes", "customer_id"])
    r = load("us_service_contract_renewals")
    due = r[(r.quarter == "2026-Q4") & r.customer_id.isin(pp_ids)]
    assert set(due.customer_name) == {"Brindlemoor Regional Water Utility", "Rushholt Produce Packers"}
    assert set(due.outcome) == {"not yet due"}
    # and the discount-then-lapse pattern continues in Q4
    q4 = r[(r.quarter == "2026-Q4") & (r.discount_requested == "yes")]
    assert len(q4) >= 2
    # segments: price protection hits both segments
    c = load("customers").set_index("customer_id")
    assert set(c.loc[list(pp_ids), "segment"]) == {"Water utility", "Food processor"}


# 5 ── October 30% lost-on-price is a one-month dip ──────────────────────────
def test_5_lost_on_price_dip():
    lp = load("us_lost_deals_price_share_monthly").set_index("month")
    assert lp.loc["2026-10", "price_share_pct"] == 30.0
    assert lp.loc["2026-10", "trailing_12m_price_share_pct"] == 43.0
    assert lp.loc["2026-11", "price_share_pct"] == pytest.approx(42.9)
    rd = load("instrument_readings")
    assert rd[(rd.instrument_id == "lost-on-price")].value.item() == 30  # the hand reading leaders saw
    # recompute from the raw pipeline to be sure
    p = load("us_pipeline_deals")
    lost = p[(p.outcome == "lost") & (p.closed_on.str[:7].between("2025-11", "2026-10"))]
    assert round((lost.loss_reason == "Price").mean() * 100) == 43


# 6 ── tariff-end probability low, but a deal is scripted ────────────────────
def test_6_tariff_end_probability_low():
    pr = load("us_tariffs_end_probability_daily").set_index("date").probability_pct
    nov = pr[pr.index >= "2026-11-01"]
    assert nov.min() == 27 and nov.max() == 32  # brief said 27-31; data peaks at 32
    assert pr["2026-11-23"] == 27
    inst = load("instruments").set_index("instrument_id")
    assert inst.loc["tariffs-end-probability", "revisit_when"] == "Above 70% (proposal)"


# README margin mechanics ────────────────────────────────────────────────────
def test_margin_31_to_18():
    o = load("us_separator_orders_open")
    net = o.net_revenue_eur.sum()
    cogs = o.cost_of_goods_ex_duty_eur.sum()
    assert (o.distributor_commission_eur / o.order_value_eur_list).round(4).eq(0.23).all()
    assert (net - cogs - o.duty_at_5pct_eur.sum()) / net == pytest.approx(0.31, abs=0.001)
    assert (net - cogs - o.duty_at_15pct_eur.sum()) / net == pytest.approx(0.18, abs=0.001)
