"""Revenue, cost to serve and gross margin for each plan and enrollment band."""

from __future__ import annotations

import math
from dataclasses import dataclass

from planfit.assumptions import PLAN_NAMES, Assumptions, Band

TOLERANCE = 1e-9
UNREACHABLE = float("nan")


@dataclass(frozen=True)
class Usage:
    """How many learners a plan covers and how many actually use it."""

    covered_learners: int
    active_learner_months: float


@dataclass(frozen=True)
class CostBreakdown:
    """Annual cost to serve one account, by driver."""

    variable: float
    platform: float
    support: float
    success: float
    onboarding: float

    @property
    def total(self) -> float:
        return self.variable + self.platform + self.support + self.success + self.onboarding

    @property
    def fixed(self) -> float:
        """Costs that do not move with learner activity."""
        return self.total - self.variable


@dataclass(frozen=True)
class PlanEconomics:
    """One plan priced for one band."""

    plan: str
    band: str
    revenue: float
    cost: CostBreakdown
    usage: Usage
    margin_target: float

    @property
    def gross_profit(self) -> float:
        return self.revenue - self.cost.total

    @property
    def gross_margin(self) -> float:
        return self.gross_profit / self.revenue if self.revenue else float("-inf")

    @property
    def meets_target(self) -> bool:
        # A tiny tolerance lets a price solved to hit the target exactly pass
        # without letting any lower price through.
        return self.gross_margin >= self.margin_target - TOLERANCE

    @property
    def revenue_per_covered_learner(self) -> float:
        return self.revenue / self.usage.covered_learners if self.usage.covered_learners else 0.0


def usage(a: Assumptions, plan: str, band: Band) -> Usage:
    """Covered learners and active learner-months for a plan in a band."""
    if plan == "Seat":
        active = band.enrolled * band.activation_rate
        return Usage(band.enrolled, active * band.active_months)
    if plan == "Cohort":
        c = a.cohort
        covered = band.cohorts * c.cohort_size
        months = covered * c.cohort_activation_rate * c.active_months_per_term * c.terms_per_year
        return Usage(covered, months)
    if plan == "Annual":
        active = band.enrolled * band.activation_rate
        return Usage(band.enrolled, active * band.active_months)
    raise ValueError(f"Unknown plan {plan!r}")


def revenue(a: Assumptions, plan: str, band: Band) -> float:
    """Annual list-price revenue for one account."""
    if plan == "Seat":
        return a.seat_price * usage(a, plan, band).active_learner_months
    if plan == "Cohort":
        return a.cohort.price_per_cohort_term * band.cohorts * a.cohort.terms_per_year
    if plan == "Annual":
        return a.annual_price[band.name]
    raise ValueError(f"Unknown plan {plan!r}")


def cost_to_serve(a: Assumptions, plan: str, band: Band) -> CostBreakdown:
    """Annual delivery cost for one account."""
    c = a.costs
    tier = a.tiers[band.tier]
    u = usage(a, plan, band)
    return CostBreakdown(
        variable=u.active_learner_months * c.variable_per_active_learner_month,
        platform=c.platform_fixed_per_account_year,
        support=tier.support_hours_year * c.support_hourly_rate,
        success=tier.csm_fte * c.csm_loaded_salary,
        onboarding=band.onboarding_cost / c.onboarding_amortization_years,
    )


def evaluate(a: Assumptions, plan: str, band_name: str) -> PlanEconomics:
    """Full economics of one plan in one band."""
    band = a.bands[band_name]
    return PlanEconomics(
        plan=plan,
        band=band_name,
        revenue=revenue(a, plan, band),
        cost=cost_to_serve(a, plan, band),
        usage=usage(a, plan, band),
        margin_target=a.margin_target,
    )


def grid(a: Assumptions) -> list[PlanEconomics]:
    """Economics for every plan and band, in a stable order."""
    return [evaluate(a, p, b) for b in a.bands for p in PLAN_NAMES]


def price_floor(a: Assumptions, plan: str, band_name: str, target: float | None = None) -> float:
    """Lowest list price that reaches the margin target, rounded up to a sensible unit.

    The unit is the plan's own price unit: per active learner-month for Seat,
    per cohort-term for Cohort and per account-year for Annual.
    """
    target = a.margin_target if target is None else target
    band = a.bands[band_name]
    needed_revenue = cost_to_serve(a, plan, band).total / (1 - target)
    if plan == "Seat":
        raw = needed_revenue / usage(a, plan, band).active_learner_months
        return math.ceil(raw * 100) / 100
    if plan == "Cohort":
        raw = needed_revenue / (band.cohorts * a.cohort.terms_per_year)
        return float(math.ceil(raw))
    if plan == "Annual":
        return float(math.ceil(needed_revenue / 100) * 100)
    raise ValueError(f"Unknown plan {plan!r}")


def activation_breakeven(a: Assumptions, plan: str, band_name: str) -> float | None:
    """Activation rate at which a fixed-fee plan drops to the margin target.

    Seat revenue scales with activation, so the question only applies to the
    Annual plan. Returns ``None`` when the target is met even at full activation
    and ``UNREACHABLE`` (NaN) when fixed costs alone already break the target.
    """
    if plan != "Annual":
        raise ValueError("Activation break-even applies to the Annual plan only")
    band = a.bands[band_name]
    cost = cost_to_serve(a, plan, band)
    allowed_cost = a.annual_price[band_name] * (1 - a.margin_target)
    per_point = band.enrolled * band.active_months * a.costs.variable_per_active_learner_month
    rate = (allowed_cost - cost.fixed) / per_point
    if rate >= 1:
        return None
    if rate < 0:
        return UNREACHABLE
    return rate
