"""Actor LLM contract: card + visible slice of state + last round's events -> one lever.

Output is strict JSON validated with pydantic. Lever must be on the card's
menu and every evidence ref must exist in the data; otherwise retry once,
then fall back to do_nothing. Every rejection is logged.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator

from counterplay import llm
from counterplay.data import evidence_exists
from counterplay.engine.levers import LEVERS
from counterplay.world.economics import margin_pct
from counterplay.world.params import v
from counterplay.world.state import ROUNDS, WorldState

CARDS_DIR = Path(__file__).parent / "cards"


@lru_cache(maxsize=None)
def cards() -> dict[str, dict]:
    return {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(CARDS_DIR.glob("*.yaml"))}


class Decision(BaseModel):
    lever: str
    intensity: float = Field(ge=0, le=1)
    rationale: str
    evidence: list[str] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    would_change_if: str = ""

    @field_validator("rationale")
    @classmethod
    def short(cls, x: str) -> str:
        w = x.split()
        return " ".join(w[:45])


# ───────────────────────────────────────── what each actor can see
def _orders_text(s: WorldState, late_only=False) -> str:
    rows = []
    for o in s.orders:
        late = any(d.var == "order_slip" and o.order_id in d.reason for d in s.trace)
        if late_only and not late:
            continue
        st = "cancelled" if o.cancelled else (f"shipped {o.shipped_on}" if o.shipped_on else f"open, {o.hours_left:.0f} h left")
        rows.append(f"{o.order_id} {o.customer} €{o.list_eur/1e3:.0f}k planned {o.planned_ship} [{st}]"
                    f"{' LATE' if late else ''}{' PP-requested' if o.price_protection_requested else ''}"
                    f"{' price-protected' if o.price_protected else ''}{f' surcharge {o.surcharge_pct:.0f}%' if o.surcharge_pct else ''}")
    return "; ".join(rows) or "none"


def facts(s: WorldState, key: str) -> tuple[str, list[str]]:
    r = s.round
    if key == "us_tariff":
        return (f"US duty on EU separators {s.duty_sep_pct:.0f}%, on EU pumps {s.duty_pump_pct:.0f}%"
                f"{' (tariff deal reached)' if s.tariff_deal else ''}",
                ["tariff_schedule.csv:Carve-out ends", "us_duty_rate_eu_dosing_pumps_monthly.csv:2026-11"])
    if key == "us_prices":
        return (f"Vireon US surcharge: separators {s.surcharge_sep_pct:.0f}%, pumps {s.surcharge_pump_pct:.0f}%. "
                f"Price vs local competitors: separators {s.price_gap_sep + s.surcharge_sep_pct:.1f}, pumps "
                f"{s.price_gap_pump + s.surcharge_pump_pct - 12:.1f} (100 = par). Pricing response: {s.tariff_response}",
                ["price_position_monthly.csv:surcharge demo-env", "decisions.csv:hold-us-prices"])
    if key == "us_volume":
        last = s.us_eq_volume_const.get(r - 1)
        return (f"Harbor Ridge US volume trend: down YoY most of 2026 (Nov flash -27%)"
                + (f"; last quarter €{last/1e6:.1f}M at constant prices" if last else ""),
                ["harbor_ridge_monthly.csv:volume_growth_yoy_pct"])
    if key == "open_orders":
        return (_orders_text(s), ["us_separator_orders_open.csv:planned_ship_date"])
    if key == "late_orders":
        t = _orders_text(s, late_only=True)
        return (f"Late Vireon US orders: {t}", ["us_separator_orders_open.csv:planned_ship_date"])
    if key == "price_protection":
        granted = [o.customer for o in s.orders if o.price_protected]
        return (f"Price protection requested by 4 customers; granted to: {', '.join(granted) or 'nobody yet'}",
                ["us_separator_orders_open.csv:price_protection_requested"])
    if key == "spearhead_allocation":
        return (f"2027 spearhead budget €{s.budget_total:.1f}M: Southeast Asia €{s.alloc.get('sea',0):.1f}M, "
                f"US €{s.alloc.get('us',0):.1f}M; diverted so far €{s.budget_diverted:.2f}M, held back €{s.finance_freeze:.2f}M",
                ["spearhead_budget.csv:Total", "decisions.csv:spearhead-southeast-asia"])
    if key == "us_office_plan":
        return (("Vireon plans its own US sales office in 2027" if s.alloc.get("us", 0) >= 2 else
                 "No Vireon-owned US sales office planned"), ["incentive_plan_2027.csv:US entry bonus"])
    if key == "incentive_plan":
        if s.incentive_aligned:
            return ("2027 incentive plan REALIGNED at the December 2026 review: the 1.5x accelerator now covers "
                    "Southeast Asia, SEA new hires earn commission from month one, the sales director's bonus counts "
                    "group growth incl. SEA, and SEA revenue counts toward the executive LTI.",
                    ["incentive_plan_2027.csv:Review"])
        return ("2027 incentive plan as drafted: sales director bonus 60% US bookings via Harbor Ridge; one-time bonus for a "
                "US sales office; 1.5x accelerator only North America; SEA flat quotas, no accelerator; SEA new hires "
                "no commission for 6 months; exec LTI vests on Americas 25% of revenue, SEA does not count.",
                ["incentive_plan_2027.csv:Sales leadership bonus", "incentive_plan_2027.csv:New-market accelerator"])
    if key == "sea_market":
        return (f"SEA dosing-pump market growing {s.sea_growth*100:.1f}%/yr; regional rival response level "
                f"{s.sea_competition:.1f}; SEA hiring on plan {s.sea_hire_fill*100:.0f}%; SEA sales effort {s.sea_effort*100:.0f}% of plan",
                ["dosing_pump_market_annual.csv:Southeast Asia"])
    if key == "lost_reasons":
        return ("US lost deals last 12 months: price 43% (trailing), lead time ~18%, incumbent ~23%",
                ["us_lost_deals_price_share_monthly.csv:trailing_12m_price_share_pct", "us_pipeline_deals.csv:Lead time"])
    if key == "service_renewals":
        return (f"US service renewal rate last quarter {s.renewal_rate*100:.0f}% (tripwire 90%); "
                f"renewal discount offered: {'yes' if s.renewal_discount_offered else 'no'}; local-service competition "
                f"{s.local_service_pressure:.1f}",
                ["us_service_renewals_quarterly.csv:2026-Q3"])
    if key == "competitor_offers":
        return (f"Tallgrass offers 8-week lead times{'; competitors are targeting late Vireon orders' if s.flags.get('competitor_targets_late_orders') else ''}",
                ["events_log.csv:offers 8-week lead times"])
    if key == "tariff_market":
        return (f"Prediction market: {s.tariff_end_prob:.0f}% that US tariffs on EU goods end within 12 months",
                ["us_tariffs_end_probability_daily.csv:2026-11-23"])
    if key == "brno_hours":
        recent = ", ".join(f"{w}: {h}" for w, h in s.brno_weekly_log[-4:])
        return (f"Brno US assembly hours by week: {recent}; {s.fitters_us} fitters on US orders; overtime {s.overtime_h:.0f} h/wk; "
                f"official leadership reading {s.official_brno_reading:.0f}",
                ["brno_assembly_hours_weekly.csv:2026-11-23", "instruments.csv:brno-assembly-hours"])
    if key == "us_margin":
        m = margin_pct(1, v("cogs_ratio_separators"), s.duty_sep_pct, s.surcharge_sep_pct) * 100
        last = s.us_eq_margin.get(r - 1)
        lm = f"; last quarter US equipment margin {last[0]/last[1]*100:.1f}%" if last and last[1] else ""
        return (f"US separator margin at current duty/surcharge: {m:.1f}% (31% at 5% duty){lm}",
                ["us_separator_orders_open.csv:margin_pct_at_15pct"])
    if key == "budget":
        return (f"Growth budget diverted €{s.budget_diverted:.2f}M (rebate {'inside' if s.rebate_in_growth_budget else 'outside'} the growth budget)",
                ["incentive_plan_2027.csv:Distributor rebate"])
    return ("", [])


SEES_VARS = {  # which trace variables each visible fact covers (partial information)
    "us_tariff": {"duty_sep_pct", "duty_pump_pct", "tariff_end_prob"},
    "us_prices": {"surcharge_sep_pct", "surcharge_pump_pct", "price_gap_sep", "price_gap_pump", "fx_usd_per_eur"},
    "us_volume": {"us_volume_mult", "channel_push_competitors", "us_effort"},
    "open_orders": {"order_slip", "order_cancel", "price_protection", "pp_pressure"},
    "late_orders": {"order_slip", "order_cancel"},
    "price_protection": {"price_protection", "pp_pressure"},
    "spearhead_allocation": {"alloc", "budget_diverted", "finance_freeze"},
    "us_office_plan": {"alloc"},
    "incentive_plan": {"incentive_aligned", "incentive_lobby", "incentive_locked"},
    "sea_market": {"sea_growth", "sea_competition", "sea_hire_fill", "sea_effort"},
    "lost_reasons": {"lead_time_penalty"},
    "service_renewals": {"renewal_rate", "renewal_discount_offered", "local_service_pressure", "renewal_pressure"},
    "competitor_offers": {"lead_time_penalty", "local_service_pressure"},
    "tariff_market": {"tariff_end_prob"},
    "brno_hours": {"brno_breach", "fitters_us", "overtime_h", "extra_capacity_h", "temp_fitters", "order_slip"},
    "us_margin": {"duty_sep_pct", "surcharge_sep_pct"},
    "budget": {"budget_diverted", "rebate_in_growth_budget", "finance_freeze"},
}


def _events_for(s: WorldState, card: dict) -> str:
    vis = set().union(*(SEES_VARS.get(k, set()) for k in card["sees"]))
    prev = [d for d in s.trace if d.round == s.round - 1 or (s.round == 1 and d.round == 0) or
            (d.round == s.round and d.cause_type == "surprise")]
    lines = [f"- {d.reason}" for d in prev
             if d.actor != card["id"] and (d.cause_type in ("move", "company", "surprise") or d.var in vis)][-14:]
    return "\n".join(lines) or "- (nothing you could see)"


SYSTEM = """You are role-playing ONE actor in a strategy war-game about Vireon, a fictional EU industrial equipment maker.
Act in your OWN interest given your incentives, as a realistic organisation would. You only know what is shown.
Choose exactly ONE lever from your menu and an intensity 0-1 (0.2 light, 0.5 moderate, 1 all-in).
Cite evidence as "file.csv:key" using ONLY refs shown in your card or visible facts.
Reply with JSON only:
{"lever": "...", "intensity": 0.0, "rationale": "<=40 words", "evidence": ["file.csv:key"], "confidence": 0.0, "would_change_if": "..."}"""


def build_messages(s: WorldState, card: dict) -> tuple[list[dict], set[str]]:
    allowed = set()
    inc = []
    for x in card["incentives"]:
        inc.append(f"- {x['text']}  [{x['evidence']}]")
        allowed.add(x["evidence"])
    if s.incentive_aligned and card["side"] == "inside":
        inc.append("- UPDATE: the 2027 plan was realigned at the December review (see facts)  [incentive_plan_2027.csv:Review]")
        allowed.add("incentive_plan_2027.csv:Review")
    seen = []
    for k in card["sees"]:
        t, ev = facts(s, k)
        if t:
            seen.append(f"- {t}  [{', '.join(ev)}]")
            allowed.update(ev)
    menu = "\n".join(f"- {lid}: {LEVERS[lid].desc}" for lid in card["levers"])
    label = ROUNDS[s.round - 1][0] if s.round else "start"
    user = (f"YOU: {card['who']} ({card['side']} the company)\nGOALS: {', '.join(card['goals'])}\n"
            f"YOUR INCENTIVES (with evidence):\n" + "\n".join(inc) +
            f"\n\nROUND: {label}\nWHAT YOU CAN SEE NOW:\n" + "\n".join(seen) +
            f"\n\nWHAT HAPPENED LAST ROUND (public or visible to you):\n{_events_for(s, card)}\n\n"
            f"YOUR LEVER MENU:\n{menu}\n\nPick one lever. JSON only.")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], allowed


def _check(d: Decision, card: dict) -> str | None:
    if d.lever not in card["levers"]:
        return f"lever '{d.lever}' is not on your menu {card['levers']}"
    bad = [e for e in d.evidence if not evidence_exists(e)]
    if bad:
        return f"evidence refs not found in the data: {bad}"
    return None


async def decide(s: WorldState, actor_id: str, seed: int, rejections: list) -> Decision:
    card = cards()[actor_id]
    msgs, _ = build_messages(s, card)
    for attempt in range(2):
        try:
            d = await llm.acomplete_model(msgs, Decision, seed=seed * 1000 + s.round * 37 + attempt,
                                          max_tokens=500, temperature=0.8)
            err = _check(d, card)
        except Exception as e:  # noqa: BLE001 - any parse/validation failure counts as a rejection
            if isinstance(e, (llm.BudgetExceeded, llm.CacheMiss)):
                raise
            d, err = None, f"invalid output: {str(e)[:200]}"
        if err is None:
            return d
        rejections.append({"actor": actor_id, "round": s.round, "attempt": attempt, "error": err})
        msgs = msgs + [{"role": "assistant", "content": d.model_dump_json() if d else "(invalid)"},
                       {"role": "user", "content": f"Rejected: {err}. Choose again. JSON only."}]
    return Decision(lever="do_nothing", intensity=0, rationale="default after two rejected outputs",
                    evidence=["decisions.csv:spearhead-southeast-asia"], confidence=0, would_change_if="")


def actor_ids(inside_on: bool = True) -> list[str]:
    return [k for k, c in cards().items() if inside_on or c["side"] == "outside"]
