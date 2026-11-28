"""Step 5 surprise deck. Seeded; the same seed gives the same uniform draws
across moves (common random numbers), so moves are compared on the same luck."""
from __future__ import annotations

import math
import random

from counterplay.world.params import v
from counterplay.world.state import WorldState

MONTHS = {1: 4.25, 2: 3, 3: 3, 4: 3}
CARDS = ["tariff_deal", "fitter_leaves", "competitor_move", "fx_shock", "customer_switch", "sea_demand_low"]


def probabilities(s: WorldState, r: int) -> dict[str, float]:
    m = MONTHS[r]
    p = {
        "tariff_deal": 0.0 if s.tariff_deal else 1 - (1 - s.tariff_end_prob / 100) ** (m / 12),
        "fitter_leaves": 1 - (1 - v("fitter_monthly_leave_rate")) ** (s.fitters_us * m),
        "competitor_move": v("competitor_move_rate_q") * m / 3,
        "fx_shock": 0.134,  # P(|z| > 1.5)
        "customer_switch": 1 - (1 - v("service_switch_rate")) ** v("service_contracts_due_per_quarter"),
        "sea_demand_low": v("sea_low_demand_prob") if r == 1 else 0.0,
    }
    return p


def draw(s: WorldState, r: int, seed: int, forced: list[str] | None = None) -> list[str]:
    rng = random.Random(seed * 7919 + r)
    us = {c: rng.random() for c in CARDS}  # always draw all, in order (CRN)
    sign = 1 if rng.random() < 0.5 else -1
    p = probabilities(s, r)
    hit = [c for c in CARDS if us[c] < p[c]]
    for f in forced or []:
        if f not in hit:
            hit.append(f)
    for c in hit:
        apply(s, c, sign)
    return hit


def apply(s: WorldState, card: str, sign: int = 1) -> None:
    ev = {
        "tariff_deal": ["us_tariffs_end_probability_daily.csv:2026-11-23"],
        "fitter_leaves": ["headcount_monthly.csv:Brno"],
        "competitor_move": ["events_log.csv:Tallgrass Pump Works opens a second US plant"],
        "fx_shock": ["fx_usd_eur_ecb.csv:OBS_VALUE"],
        "customer_switch": ["us_service_contract_renewals.csv:Switched to a local service provider"],
        "sea_demand_low": ["assumptions.csv:sea-demand"],
    }[card]
    s.surprise_log.append((s.round, card))
    kw = dict(cause_type="surprise", actor="surprise:" + card, evidence=ev)
    if card == "tariff_deal":
        s.tariff_deal = True
        s.set("tariff_end_prob", 100.0, "SURPRISE: US-EU tariff deal announced", **kw)
        s.set("duty_sep_pct", 2.0, "SURPRISE: tariff deal, separator duty back to 2%", **kw)
        s.set("duty_pump_pct", 1.7, "SURPRISE: tariff deal, pump duty back to 1.7%", **kw)
    elif card == "fitter_leaves":
        s.set("fitters_us", max(0, s.fitters_us - 1), "SURPRISE: another Brno fitter on US orders leaves", **kw)
    elif card == "competitor_move":
        s.set("price_gap_sep", s.price_gap_sep + 3, "SURPRISE: US competitor price cut / lead-time push", **kw)
        s.set("price_gap_pump", s.price_gap_pump + 3, "SURPRISE: US competitor price cut", **kw)
    elif card == "fx_shock":
        z = 1.5 * v("fx_sigma_month") * math.sqrt(3) * 1.3 * sign
        s.set("fx_usd_per_eur", s.fx_usd_per_eur * (1 + z),
              f"SURPRISE: EUR/USD moves {z*100:+.1f}% ({'Vireon dearer in USD' if z > 0 else 'Vireon cheaper in USD'})", **kw)
    elif card == "customer_switch":
        s.set("local_service_pressure", min(1, s.local_service_pressure + 0.2),
              "SURPRISE: a large US service customer switches to a local provider", **kw)
        s.set("renewal_pressure", min(1, s.renewal_pressure + 0.1), "SURPRISE: others ask the same", **kw)
    elif card == "sea_demand_low":
        s.set("sea_growth", v("sea_low_growth"), "SURPRISE: SEA demand grows only 6% in 2027 (below the 8% floor)", **kw)
