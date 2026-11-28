"""Every number the world model uses that is not read directly from a CSV row.

Each parameter carries its basis. `assumption=True` marks values the data does
not pin down; the pre-read lists them in its appendix.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class P:
    value: float
    basis: str
    assumption: bool = False


PARAMS: dict[str, P] = {
    # ── margin mechanics (README / company_profile) ─────────────────────────
    "commission_pct": P(23.0, "company_profile.csv: Harbor Ridge commercial model (23% on list value)"),
    "cogs_ratio_separators": P(0.4813, "us_separator_orders_open.csv: COGS / list (reproduces 31%->18%)"),
    "cogs_ratio_dosing": P(0.500, "us_equipment_margin_monthly.csv 2026-10: COGS / pre-surcharge list"),
    "cogs_ratio_process": P(0.523, "us_equipment_margin_monthly.csv 2026-10: COGS / pre-surcharge list"),
    # ── Brno ────────────────────────────────────────────────────────────────
    "hours_per_fitter_week": P(40, "brno_assembly_hours_weekly.csv: hours = fitters*40 + overtime - absence (exact on all 104 rows)"),
    "christmas_capacity_factor": P(0.57, "brno_assembly_hours_weekly.csv: weeks of 12-22/12-29 run at ~57% of normal (2024, 2025)"),
    "done_share_final_assembly": P(0.75, "status 'in final assembly' -> 75% of planned hours already worked", True),
    "done_share_in_assembly": P(0.35, "status 'in assembly' -> 35% of planned hours already worked", True),
    "overtime_max_hours_week": P(60, "max sustainable US overtime (Brno peak in data: 16 h/wk)", True),
    "tampere_hours_week": P(160, "Tampere can lend 4 fitters (160 h/wk) to US orders at the cost of EU orders", True),
    "temp_fitter_lag_weeks": P(4, "time to hire + train a temporary fitter", True),
    "fitter_monthly_leave_rate": P(0.0114, "headcount_monthly.csv Brno: 4.25 leavers / month / 373 headcount"),
    # ── US demand ───────────────────────────────────────────────────────────
    "price_elasticity_per_pt": P(0.016, "US dosing-pump share 2.0%->1.7% (-15%) while price gap went 101->110 (dosing_pump_market_annual, price_position_monthly)"),
    "slip_cancel_share": P(0.0, "orders only cancel through the customer actor's lever"),
    "lead_time_volume_penalty_per_slip": P(0.012, "each slipped order costs 1.2% of next-quarter US separator volume (lead time = 18% of US losses, us_pipeline_deals.csv)", True),
    "us_market_growth": P(0.055, "dosing_pump_market_annual.csv: US 5-6%/yr"),
    "europe_growth": P(0.031, "dosing_pump_market_annual.csv: Europe 2026E 3.1%"),
    "sea_market_growth": P(0.104, "dosing_pump_market_annual.csv: SEA 2026E 10.4%"),
    "sea_low_growth": P(0.06, "surprise: SEA demand below the proposal's 8% floor", True),
    # ── service ─────────────────────────────────────────────────────────────
    "base_renewal_rate": P(0.945, "us_service_renewals_quarterly.csv: 2024Q4-2026Q2 average ~94.5%"),
    "renewal_discount_pct": P(10.0, "size of a renewal discount if offered", True),
    "service_contracts_due_per_quarter": P(20, "us_service_renewals_quarterly.csv: 16-21 due per quarter"),
    "avg_contract_value": P(124_000, "us_service_contract_renewals.csv: mean annual value"),
    # ── spearhead response curves (the model's main judgment call) ──────────
    "sea_uplift_full_eur_m": P(5.8, "full €6M SEA plan executed as written adds ~€5.8M revenue in 2027 "
                                   "(15 hires x €0.8M/yr after 6-month ramp + partners/marketing; SEA revenue/head = €32.1M/27)", True),
    "sea_uplift_ramp": P(0.0, "quarterly ramp 7/17/31/45% of the 2027 uplift", True),
    "us_uplift_full_eur_m": P(5.2, "€6M US plan (own office + price response + early assembly) adds ~€5.2M in 2027 "
                                   "before channel conflict; US is 3.7x the SEA market but grows half as fast", True),
    "us_assembly_duty_base": P(0.55, "US final assembly: duty only on imported modules (~55% of list)", True),
    "us_assembly_cost_eur": P(1_500_000, "one-off cost to bring US final assembly forward", True),
    # ── surprises ───────────────────────────────────────────────────────────
    "tariff_end_annual_prob": P(0.27, "us_tariffs_end_probability_daily.csv 2026-11-23"),
    "fx_sigma_month": P(0.0202, "fx_usd_eur_ecb.csv: st.dev of monthly log changes (real ECB data)"),
    "service_switch_rate": P(2 / 168, "us_service_contract_renewals.csv: 2 'switched to a local service provider' in 168 renewals"),
    "competitor_move_rate_q": P(0.15, "events_log.csv: 1 aggressive US competitor move (Tallgrass 8-week lead time) in ~6.5 quarters"),
    "sea_low_demand_prob": P(0.10, "chance SEA growth falls below 8% in 2027", True),
}

SEA_RAMP = [0.07, 0.17, 0.31, 0.45]  # share of 2027 uplift per round
US_RAMP = [0.08, 0.20, 0.31, 0.41]


def v(name: str) -> float:
    return PARAMS[name].value


def assumptions() -> list[tuple[str, P]]:
    return [(k, p) for k, p in PARAMS.items() if p.assumption]
