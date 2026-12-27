"""Transparent rule-based baseline demand forecaster."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BaselineForecastItem:
    quantity: int
    low: int
    high: int
    priority_score: float


# Per-person-per-day or per-household relief standards
PER_CAPITA_STANDARDS = {
    "water": 0.15,          # 3L/person/day -> 0.15 x 20L jerrycans/person/day
    "food_kit": 0.05,       # 1 kit per 4-person household for 5 days -> ~0.05 kits/person/day
    "medicine": 0.08,       # essential medicine packs
    "medical_supply": 0.02, # emergency medical boxes
    "shelter": 0.25,        # 1 tent per 4 high-risk displaced people
}


def compute_baseline_demand(
    affected_population: int,
    high_risk_population: int,
    category: str,
    severity_multiplier: float,
    horizon_days: int = 3,
) -> BaselineForecastItem:
    rate = PER_CAPITA_STANDARDS.get(category, 0.05)
    if category == "shelter":
        raw_qty = high_risk_population * rate * severity_multiplier
    else:
        raw_qty = affected_population * rate * horizon_days * severity_multiplier

    qty = max(int(round(raw_qty)), 0)
    low = max(int(round(qty * 0.85)), 0)
    high = int(round(qty * 1.2))
    priority = min(round(0.4 + (high_risk_population / max(affected_population, 1)) * 0.5, 2), 1.0)
    return BaselineForecastItem(quantity=qty, low=low, high=high, priority_score=priority)
