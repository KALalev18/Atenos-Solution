"""Mermaid diagrams for the most frequent cascade chains."""
from __future__ import annotations

import re

NICE = {
    "brno_breach": "Brno US hours < 400",
    "order_slip": "US order ships late",
    "order_cancel": "US order cancelled",
    "renewal_rate": "US service renewals fall",
    "budget_diverted": "Growth budget diverted",
    "sea_effort": "SEA sales effort drops",
    "sea_hire_fill": "SEA hiring falls short",
    "renewal_pressure": "Discount-or-lapse pressure",
    "local_service_pressure": "Local service rivals",
    "lead_time_penalty": "Lead-time losses",
    "fitters_us": "Fitters leave",
    "pp_pressure": "Price-protection pressure",
    "price_protection": "Price protection granted",
    "incentive_lobby": "Sales director lobbies plan change",
    "incentive_locked": "Plan locked for 2027",
    "brno_reading": "Leadership instrument sees breach",
    "brno_approval": "Temp fitters approved",
    "brno_request": "Brno asks for fitters",
    "sea_shortfall": "SEA uplift below plan",
    "alloc": "spearhead allocation",
}


def nice(label: str) -> str:
    if ":" in label:
        who, what = label.split(":", 1)
        if who == "surprise":
            return f"SURPRISE {what.replace('_', ' ')}"
        if who in ("company", "move"):
            return f"{who.upper()}: {NICE.get(what, what.replace('_', ' '))}"
        return f"{who.replace('_', ' ')}: {what.replace('_', ' ')}"
    return NICE.get(label, label.replace("_", " "))


def mermaid(chain: list[str], title: str = "") -> str:
    lines = ["flowchart LR"]
    for i, c in enumerate(chain):
        t = re.sub(r'["\[\]{}()]', "", nice(c))
        lines.append(f'  n{i}["{t}"]')
    for i in range(len(chain) - 1):
        lines.append(f"  n{i} --> n{i+1}")
    return "\n".join(lines)
