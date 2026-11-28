import pytest

from counterplay.data import load
from counterplay.world import economics as E
from counterplay.world.calibrate import baselines, initial_state


def test_31_to_18_on_open_orders():
    o = load("us_separator_orders_open")
    lst = o.order_value_eur_list.sum()
    cogs = o.cost_of_goods_ex_duty_eur.sum() / lst
    assert E.margin_pct(lst, cogs, 5) == pytest.approx(0.31, abs=0.001)
    assert E.margin_pct(lst, cogs, 15) == pytest.approx(0.18, abs=0.001)


def test_ten_points_of_tariff_cost_thirteen_points_of_margin():
    drop = E.margin_pct(1, 0.4813, 5) - E.margin_pct(1, 0.4813, 15)
    assert drop == pytest.approx(0.10 / 0.77, abs=1e-6)  # = 13.0 pts


def test_surcharge_is_taxed_by_duty_and_commission():
    s = E.surcharge_to_restore(0.31, 0.4813, 15)
    assert 25 < s < 27  # a ~26% surcharge, not 10%, restores 31%
    assert E.margin_pct(1, 0.4813, 15, s) == pytest.approx(0.31, abs=1e-6)
    assert E.margin_pct(1, 0.4813, 15, 12) == pytest.approx(0.247, abs=0.002)


def test_pump_margin_matches_october_2026():
    em = load("us_equipment_margin_monthly")
    r = em[(em.month == "2026-10") & (em.product_line == "Dosing pumps")].iloc[0]
    lp = r.list_value_eur / 1.12
    m = E.margin_pct(lp, r.cost_of_goods_ex_duty_eur / lp, 15, 12)
    assert m * 100 == pytest.approx(r.margin_pct, abs=0.1)


def test_rebate_formula_matches_2025q2():
    hr = load("harbor_ridge_monthly")
    q2 = hr[hr.month.isin(["2025-04", "2025-05", "2025-06"])]
    q2_24 = q2.prior_year_volume_at_constant_prices_eur.sum()
    got = E.rebate(q2.volume_at_constant_prices_eur.sum(), q2_24)
    assert got == pytest.approx(hr.loc[hr.month == "2025-06", "quarterly_growth_rebate_eur"].item(), rel=0.01)


def test_brno_hours_identity_and_breach():
    s = initial_state()
    assert E.brno_week_hours(s, "2026-11-23") == 376
    assert E.brno_week_hours(s, "2026-12-21") == pytest.approx(376 * 0.57)


def test_baseline_totals_match_readme():
    b = baselines()
    assert b["revenue_last12"] / 1e6 == pytest.approx(526.7, abs=0.05)


def test_backlog_slips_at_376_but_not_on_the_dashboard():
    s = initial_state()
    E.run_brno(s, "2026-11-23", "2027-03-31")
    assert any(d.var == "brno_breach" for d in s.trace)
    real = sum(1 for d in s.trace if d.var == "order_slip")
    a = initial_state(inside_on=False)  # believes the 410 reading
    E.run_brno(a, "2026-11-23", "2027-03-31")
    dash = sum(1 for d in a.trace if d.var == "order_slip")
    assert real >= 1 and dash < real


def test_full_settlement_runs():
    s = initial_state()
    E.run_brno(s, "2026-11-23", "2027-03-31")
    for r in (1, 2, 3, 4):
        E.settle_round(s, r)
    k = E.kpis(s)
    assert 500 < k["revenue_2027_eur_m"] < 600
    assert 10 < k["us_equipment_margin_pct"] < 35
