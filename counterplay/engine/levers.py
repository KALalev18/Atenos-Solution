"""The fixed lever menu. Each lever has a description (shown to the actor LLM)
and a deterministic effect on WorldState. Intensity i is in [0, 1].

Effects only move state variables; economics.py turns them into money.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from counterplay.world.params import v
from counterplay.world.state import ROUNDS, WorldState


@dataclass
class Lever:
    id: str
    desc: str
    effect: Callable  # (s, ctx) -> None ; ctx has actor, i, evidence, parents, reason
    triggers: tuple = ()  # state vars whose last change this lever reacts to (for cascade links)


class Ctx:
    def __init__(self, actor: str, lever: str, i: float, evidence: list[str], rationale: str, parents: list[int]):
        self.actor, self.lever, self.i, self.evidence, self.rationale, self.parents = actor, lever, i, evidence, rationale, parents

    def kw(self, **extra):
        return dict(cause_type="lever", actor=self.actor, lever=self.lever, evidence=self.evidence,
                    parents=self.parents, **extra)


def _add(s: WorldState, var: str, delta: float, c: Ctx, lo=0.0, hi=1.0, eur=0.0):
    new = min(hi, max(lo, getattr(s, var) + delta))
    if abs(new - getattr(s, var)) < 1e-9:
        return None
    return s.set(var, new, f"{c.actor}: {c.lever} (intensity {c.i:.1f}): {c.rationale}", **c.kw(eur_impact=eur))


def _nothing(s, c):
    return None


# ── outside ──────────────────────────────────────────────────────────────
def push_competitor_lines(s, c):
    _add(s, "channel_push_competitors", 0.5 * c.i, c)


def pass_price_protection(s, c):
    _add(s, "pp_pressure", 0.5 * c.i, c)


def demand_rebate_on_backlog(s, c):
    if s.rebate_in_growth_budget:
        amt = 0.03 * 6.2 * c.i
        s.set("budget_diverted", s.budget_diverted + amt,
              f"{c.actor}: demands the 3% rebate also on the €6.2M backlog shipments; paid from the growth budget",
              **c.kw(eur_impact=-amt * 1e6))


def support_vireon_push(s, c):
    _add(s, "us_volume_mult", 0.03 * c.i, c, lo=0.5, hi=1.3)


def lead_time_campaign(s, c):
    _add(s, "lead_time_penalty", 0.04 * c.i * (2 if any(d.var == "order_slip" for d in s.trace) else 1), c, hi=0.3)
    s.flags["competitor_targets_late_orders"] = True


def price_cut_us(s, c):
    _add(s, "price_gap_sep", 2.0 * c.i, c, lo=80, hi=140)
    _add(s, "price_gap_pump", 2.0 * c.i, c, lo=80, hi=140)


def raise_prices_us(s, c):
    _add(s, "price_gap_sep", -1.5 * c.i, c, lo=80, hi=140)
    _add(s, "price_gap_pump", -1.5 * c.i, c, lo=80, hi=140)


def keelson_price_cut(s, c):
    _add(s, "price_gap_pump", 2.5 * c.i, c, lo=80, hi=140)


def offer_local_service(s, c):
    _add(s, "local_service_pressure", 0.3 * c.i, c)


def incumbent_lockin(s, c):
    _add(s, "local_service_pressure", 0.2 * c.i, c)
    _add(s, "us_volume_mult", -0.02 * c.i, c, lo=0.5, hi=1.3)


def sea_price_cut(s, c):
    _add(s, "sea_competition", 0.4 * c.i, c)


def sea_expand_service(s, c):
    _add(s, "sea_competition", 0.3 * c.i, c)


def poach_sea_staff(s, c):
    _add(s, "sea_hire_fill", -0.15 * c.i, c)


def demand_price_protection(s, c):
    _add(s, "pp_pressure", 0.4 * c.i, c)


def cancel_order(s, c):
    elig = [o for o in s.orders if o.shipped_on is None and not o.cancelled
            and ((o.surcharge_pct > 0 and not o.price_protected and o.price_protection_requested)
                 or any(d.var == "order_slip" and o.order_id in d.reason for d in s.trace))]
    n = min(len(elig), round(c.i * len(elig)))
    for o in elig[:n]:
        o.cancelled = True
        s.note("order_cancel", f"{o.customer} cancels {o.order_id} (€{o.list_eur/1e6:.2f}M): {c.rationale}",
               **c.kw(eur_impact=-o.list_eur * 0.77))


def switch_next_order(s, c):
    _add(s, "us_volume_mult", -0.03 * c.i, c, lo=0.5, hi=1.3)


def request_discount_or_lapse(s, c):
    _add(s, "renewal_pressure", 0.5 * c.i, c)


def switch_local_provider(s, c):
    _add(s, "local_service_pressure", 0.3 * c.i * (1.5 if s.local_service_pressure > 0 else 1.0), c)


def renew_quietly(s, c):
    _add(s, "renewal_pressure", -0.3 * c.i, c)


def signal_negotiations(s, c):
    _add(s, "tariff_end_prob", 15 * c.i, c, lo=0, hi=100)


def escalate_tariff(s, c):
    _add(s, "duty_sep_pct", 5 * c.i, c, lo=0, hi=30)
    _add(s, "duty_pump_pct", 5 * c.i, c, lo=0, hi=30)


def hold_tariff(s, c):
    _add(s, "tariff_end_prob", -5 * c.i, c, lo=0, hi=100)


def accelerate_tenders(s, c):
    _add(s, "sea_growth", 0.02 * c.i, c, lo=0, hi=0.2)


def demand_local_references(s, c):
    _add(s, "sea_competition", 0.15 * c.i, c)


def delay_capex(s, c):
    _add(s, "sea_growth", -0.03 * c.i, c, lo=0, hi=0.2)


# ── inside ───────────────────────────────────────────────────────────────
def focus_effort_us(s, c):
    _add(s, "sea_effort", -0.25 * c.i, c)
    _add(s, "us_effort", 0.2 * c.i, c, hi=1.5)


def push_us_sales_office(s, c):
    _add(s, "us_effort", 0.1 * c.i, c, hi=1.5)
    _add(s, "channel_push_competitors", 0.1 * c.i, c)  # Harbor Ridge sees a rival channel coming


def champion_sea(s, c):
    _add(s, "sea_effort", 0.1 * c.i, c)


def lobby_incentive_change(s, c):
    s.flags.setdefault("incentive_change_requested", []).append(s.round)
    s.note("incentive_lobby", f"{c.actor}: asks leadership to change the 2027 plan: {c.rationale}", **c.kw())


def chase_na_accelerator(s, c):
    _add(s, "sea_effort", -0.15 * c.i, c)
    _add(s, "us_effort", 0.15 * c.i, c, hi=1.5)


def support_sea_deals(s, c):
    _add(s, "sea_effort", 0.05 * c.i, c)


def hiring_stalls(s, c):
    _add(s, "sea_hire_fill", -0.3 * c.i, c)


def attrition_risk(s, c):
    _add(s, "sea_hire_fill", -0.15 * c.i, c)


def push_sea_pipeline(s, c):
    _add(s, "sea_effort", 0.1 * c.i, c)


def run_overtime(s, c):
    _add(s, "overtime_h", 40 * c.i, c, lo=0, hi=v("overtime_max_hours_week"))


def request_temp_fitters(s, c):
    """Brno can ask, but temporary fitters need leadership approval (company sees Brno only via its instrument)."""
    n = round(2 * c.i)
    if n and not s.flags.get("brno_request"):
        s.flags["brno_request"] = {"kind": "temp_fitters", "n": n, "round": s.round}
        s.note("brno_request", f"{c.actor}: requests {n} temporary fitters (needs leadership approval): {c.rationale}", **c.kw())


def ask_tampere_help(s, c):
    if not s.flags.get("brno_request"):
        s.flags["brno_request"] = {"kind": "tampere", "n": round(4 * c.i), "round": s.round}
        s.note("brno_request", f"{c.actor}: asks leadership to move US assembly hours to Tampere: {c.rationale}", **c.kw())


def block_discounts(s, c):
    if s.renewal_discount_offered:
        s.set("renewal_discount_offered", False, f"{c.actor}: blocks renewal discounts: {c.rationale}", **c.kw())


def freeze_growth_spend(s, c):
    s.set("finance_freeze", min(2.0, s.finance_freeze + 0.5 * c.i),
          f"{c.actor}: holds back {0.5*c.i:.2f} €M of growth spend: {c.rationale}", **c.kw(eur_impact=-0.5e6 * c.i))


def ring_fence_budget(s, c):
    if s.rebate_in_growth_budget:
        s.set("rebate_in_growth_budget", False, f"{c.actor}: moves the Harbor Ridge rebate out of the growth budget",
              **c.kw())


def release_budget(s, c):
    if s.finance_freeze > 0:
        s.set("finance_freeze", max(0.0, s.finance_freeze - 0.5 * c.i), f"{c.actor}: releases held growth spend", **c.kw())


LEVERS: dict[str, Lever] = {L.id: L for L in [
    Lever("do_nothing", "Take no action this quarter.", _nothing),
    # Harbor Ridge
    Lever("push_competitor_lines", "Steer US customers toward rival lines you also carry or that pay better (cuts Vireon US volume).", push_competitor_lines, ("surcharge_sep_pct", "us_effort")),
    Lever("pass_price_protection_requests", "Back the customers' price-protection requests and push Vireon to grant them.", pass_price_protection, ("surcharge_sep_pct",)),
    Lever("demand_rebate_on_backlog", "Demand that the 3% growth rebate also count the €6.2M backlog shipments.", demand_rebate_on_backlog),
    Lever("support_vireon_push", "Actively sell Vireon (more demos, priority in quotes).", support_vireon_push),
    # competitors
    Lever("lead_time_campaign", "Target Vireon customers with late or at-risk orders using your short lead times.", lead_time_campaign, ("order_slip", "brno_breach")),
    Lever("price_cut_us", "Cut your US prices to take share from Vireon.", price_cut_us, ("surcharge_sep_pct",)),
    Lever("raise_prices_us", "Raise your US prices under the tariff umbrella (as local makers did in 2025-2026).", raise_prices_us, ("duty_sep_pct",)),
    Lever("keelson_price_cut", "Cut dosing-pump prices in the US.", keelson_price_cut),
    Lever("offer_local_service", "Offer local service contracts to Vireon's US service customers.", offer_local_service, ("renewal_rate",)),
    Lever("incumbent_lockin", "Lock Vireon's wavering accounts into multi-year supply + service deals.", incumbent_lockin, ("renewal_rate",)),
    # SEA rival + buyers
    Lever("sea_price_cut", "Cut prices in Southeast Asia to defend share against Vireon's push.", sea_price_cut, ("alloc",)),
    Lever("sea_expand_service", "Expand your local service network (e.g. beyond the HCMC centre).", sea_expand_service),
    Lever("poach_sea_staff", "Hire away Vireon's Southeast Asia sales and service staff.", poach_sea_staff),
    Lever("accelerate_tenders", "Bring dosing-pump tenders forward.", accelerate_tenders),
    Lever("demand_local_references", "Require local references and local service before awarding to a new supplier.", demand_local_references),
    Lever("delay_capex", "Delay capex and tenders.", delay_capex),
    # customers
    Lever("demand_price_protection", "Insist on price protection against any tariff surcharge on your order.", demand_price_protection, ("surcharge_sep_pct",)),
    Lever("cancel_order", "Cancel an open order that is late or surcharged without protection.", cancel_order, ("order_slip", "surcharge_sep_pct")),
    Lever("switch_next_order", "Place your next order with a local supplier.", switch_next_order),
    Lever("request_discount_or_lapse", "Ask for a renewal discount and let the contract lapse if refused.", request_discount_or_lapse, ("renewal_discount_offered",)),
    Lever("switch_local_provider", "Move service to a local provider.", switch_local_provider, ("local_service_pressure",)),
    Lever("renew_quietly", "Renew at list price.", renew_quietly),
    # policy
    Lever("hold_tariff", "Keep the 15% tariff and signal no deal soon.", hold_tariff),
    Lever("signal_negotiations", "Signal US-EU negotiations toward a tariff deal.", signal_negotiations),
    Lever("escalate_tariff", "Raise tariffs on EU equipment further.", escalate_tariff),
    # inside: sales
    Lever("focus_effort_us", "Spend your time on US bookings via Harbor Ridge rather than the SEA build-out.", focus_effort_us, ("alloc",)),
    Lever("push_us_sales_office", "Push to open Vireon's own US sales office in 2027.", push_us_sales_office),
    Lever("champion_sea_plan", "Personally drive the SEA spearhead plan.", champion_sea),
    Lever("lobby_incentive_change", "Ask leadership to change the 2027 incentive plan at the December review.", lobby_incentive_change),
    Lever("chase_na_accelerator", "Prioritise North American deals that earn the 1.5x accelerator.", chase_na_accelerator),
    Lever("support_sea_deals", "Help the SEA team close deals.", support_sea_deals),
    # inside: SEA team
    Lever("hiring_stalls", "New SEA hires decline or delay offers (no commission for six months).", hiring_stalls, ("alloc",)),
    Lever("attrition_risk", "Experienced SEA sellers leave (flat quota, no accelerator).", attrition_risk),
    Lever("push_sea_pipeline", "Work the SEA pipeline hard.", push_sea_pipeline),
    # inside: Brno
    Lever("run_overtime", "Run overtime on US separator assembly (your own authority, max 60 h/wk).", run_overtime, ("brno_breach",)),
    Lever("request_temp_fitters", "Request temporary fitters from leadership (needs approval; ~4 weeks to productive after approval).", request_temp_fitters, ("brno_breach",)),
    Lever("ask_tampere_help", "Ask leadership to let Tampere lend fitters to US orders (needs approval).", ask_tampere_help, ("brno_breach",)),
    Lever("accept_slippage", "Accept that late US orders ship late.", _nothing),
    # inside: finance
    Lever("block_discounts", "Block renewal discounts to protect margin.", block_discounts, ("renewal_discount_offered",)),
    Lever("freeze_growth_spend", "Hold back part of the growth budget because margins are falling.", freeze_growth_spend, ("us_eq_margin",)),
    Lever("ring_fence_budget", "Move the Harbor Ridge rebate out of the growth budget.", ring_fence_budget),
    Lever("release_budget", "Release growth spend that was held back.", release_budget),
]}
