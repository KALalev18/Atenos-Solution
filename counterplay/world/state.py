"""WorldState and the causal trace."""
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from typing import Any

ROUNDS = [
    # (label, start, end)  round 1 includes the rest of 2026 and the December incentive review
    ("R1 Dec26-Mar27", "2026-11-23", "2027-03-31"),
    ("R2 Q2-2027", "2027-04-01", "2027-06-30"),
    ("R3 Q3-2027", "2027-07-01", "2027-09-30"),
    ("R4 Q4-2027", "2027-10-01", "2027-12-31"),
]


@dataclass
class Order:
    order_id: str
    customer_id: str
    customer: str
    segment: str
    list_eur: float
    hours_planned: float
    hours_left: float
    planned_ship: str
    status: str
    price_protection_requested: bool
    has_service_contract: bool
    service_due: str | None = None  # anniversary date if due in the horizon
    surcharge_pct: float = 0.0
    price_protected: bool = False
    shipped_on: str | None = None
    cancelled: bool = False

    @property
    def slipped(self) -> bool:
        return self.cancelled or (self.shipped_on is not None and self.shipped_on > self.planned_ship) or (
            self.shipped_on is None and not self.cancelled
        )


@dataclass
class Delta:
    id: int
    round: int
    var: str
    before: Any
    after: Any
    reason: str
    cause_type: str  # move | lever | company | surprise | mechanic
    actor: str | None = None
    lever: str | None = None
    evidence: list[str] = field(default_factory=list)
    parents: list[int] = field(default_factory=list)
    eur_impact: float = 0.0


@dataclass
class WorldState:
    round: int = 0
    date: str = "2026-11-23"
    inside_on: bool = True  # False = ablation: inside taken from the official dashboard

    # tariffs & prices
    duty_sep_pct: float = 15.0
    duty_pump_pct: float = 15.0
    surcharge_sep_pct: float = 0.0
    surcharge_pump_pct: float = 12.0
    price_gap_sep: float = 101.4  # price vs local competitors, 100 = par
    price_gap_pump: float = 110.0
    tariff_end_prob: float = 27.0
    tariff_deal: bool = False
    fx_usd_per_eur: float = 1.1165
    competitor_lead_time_weeks: float = 8.0
    us_assembly_from_round: int | None = None

    # Brno
    fitters_us: int = 10
    overtime_h: float = 16.0
    absence_h: float = 40.0
    extra_capacity_h: float = 0.0  # Tampere / temps
    temp_fitters_pending: list = field(default_factory=list)  # [(week_start, n)]
    official_brno_reading: float = 410.0
    brno_weekly_log: list = field(default_factory=list)  # [(week, hours)]

    # orders
    orders: list[Order] = field(default_factory=list)

    # service
    service_annual_value: float = 0.0
    renewal_rate: float = 0.842
    renewal_discount_offered: bool = False
    renewal_pressure: float = 0.0  # 0-1, from customer actors
    local_service_pressure: float = 0.0
    renewals_due_total: int = 0
    renewals_kept_total: int = 0

    # demand modifiers (US)
    us_volume_mult: float = 1.0
    channel_push_competitors: float = 0.0  # Harbor Ridge diverting to rival lines (0-1)
    lead_time_penalty: float = 0.0
    pp_pressure: float = 0.0  # how hard price-protection customers push (0-1)

    # SEA
    sea_growth: float = 0.104
    sea_effort: float = 1.0  # share of planned sales effort actually spent on SEA
    sea_hire_fill: float = 1.0  # share of planned SEA hires on board and staying
    sea_competition: float = 0.0  # regional maker response (0-1)
    us_effort: float = 1.0

    # spearhead & incentives
    alloc: dict = field(default_factory=lambda: {"sea": 6.0, "us": 0.0})
    budget_total: float = 6.0
    budget_diverted: float = 0.0  # €M taken out of the growth budget (rebate, freezes)
    rebate_in_growth_budget: bool = True
    incentive_aligned: bool = False
    finance_freeze: float = 0.0
    weekly_brno_instrument: bool = False
    tariff_contingency: bool = False

    # pricing decision of this move
    tariff_response: str = "surcharge"

    # ledgers (per round)
    revenue: dict = field(default_factory=dict)  # round -> {market: eur}
    us_eq_margin: dict = field(default_factory=dict)  # round -> (margin_eur, net_rev)
    us_eq_volume_const: dict = field(default_factory=dict)  # round -> eur at constant prices
    rebates: dict = field(default_factory=dict)
    company_log: list = field(default_factory=list)
    actor_log: list = field(default_factory=list)
    surprise_log: list = field(default_factory=list)
    trace: list[Delta] = field(default_factory=list)
    flags: dict = field(default_factory=dict)  # finding detectors write here

    # ── trace helpers ─────────────────────────────────────────────────────
    def set(self, var: str, value, reason: str, cause_type: str, *, actor=None, lever=None,
            evidence=None, parents=None, eur_impact: float = 0.0) -> int:
        before = getattr(self, var) if hasattr(self, var) else None
        if hasattr(self, var):
            setattr(self, var, value)
        d = Delta(len(self.trace), self.round, var, _plain(before), _plain(value), reason, cause_type,
                  actor, lever, list(evidence or []), list(parents or []), eur_impact)
        self.trace.append(d)
        return d.id

    def note(self, var: str, reason: str, cause_type: str, **kw) -> int:
        """Record an event that is not a single attribute change (e.g. an order slips)."""
        d = Delta(len(self.trace), self.round, var, None, None, reason, cause_type,
                  kw.get("actor"), kw.get("lever"), list(kw.get("evidence") or []),
                  list(kw.get("parents") or []), kw.get("eur_impact", 0.0))
        self.trace.append(d)
        return d.id

    def last_delta(self, *vars_: str) -> int | None:
        for d in reversed(self.trace):
            if d.var in vars_:
                return d.id
        return None

    def copy(self) -> "WorldState":
        return copy.deepcopy(self)

    def to_dict(self) -> dict:
        return asdict(self)


def _plain(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, (int, str, bool)) or x is None:
        return x
    return str(x)[:80]
