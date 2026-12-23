"""Match plans to buyers on margin, budget and hard requirements, then pick one offer per band.

A plan is only counted for a buyer when all three hold for that same buyer:
it reaches the margin target at the quoted size, it fits the buyer's budget,
and it meets the buyer's hard requirements (campus-wide coverage for buyers
who rate coverage 4 or 5). Preference is then measured on those buyers only.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from planfit import buyers as bx
from planfit import economics as ex
from planfit.assumptions import PLAN_NAMES, Assumptions

COVERAGE_REQUIRED_AT = 4


@dataclass(frozen=True)
class Quote:
    """A plan sized to one buyer's budget."""

    buyer: str
    plan: str
    units: int
    annual_cost: float
    gross_margin: float
    meets_target: bool
    affordable: bool
    covers_campus: bool
    needs_campus: bool
    budget: float
    fixed_share: float

    @property
    def meets_requirements(self) -> bool:
        return self.covers_campus or not self.needs_campus

    @property
    def viable(self) -> bool:
        """Clears margin, budget and the buyer's hard requirements together."""
        return self.meets_target and self.affordable and self.meets_requirements

    def blockers(self) -> list[str]:
        """Plain-language reasons the quote is not viable."""
        out = []
        if not self.meets_target:
            out.append(f"{self.gross_margin:.1%} margin")
        if not self.affordable:
            out.append(f"${self.annual_cost:,.0f} cost vs ${self.budget:,.0f} budget")
        if not self.meets_requirements:
            out.append("partial campus coverage")
        return out


@dataclass(frozen=True)
class BuyerOutcome:
    """Best viable plan for one buyer, if any."""

    buyer: str
    first_choice: str
    first_choice_viable: bool
    best_viable: str | None


@dataclass(frozen=True)
class BandRecommendation:
    """The offer to lead with in one band, and why."""

    band: str
    plan: str | None
    stated_votes: dict[str, int]
    viable_buyers: dict[str, int]
    rationale: str


def quote(a: Assumptions, buyer: bx.Buyer, plan: str) -> Quote:
    """Size a plan to a buyer.

    Cohort quotes shrink to the most cohorts that fit the budget, which also
    spreads fixed costs over less revenue. Seat and Annual quotes cover the
    band's representative institution in full.
    """
    band = a.bands[buyer.band]
    units = 1
    if plan == "Cohort":
        per_cohort = a.cohort.price_per_cohort_term * a.cohort.terms_per_year
        units = int(min(band.cohorts, max(1, buyer.max_annual_budget // per_cohort)))
        band = replace(band, cohorts=units)
    sized = replace(a, bands={**a.bands, band.name: band})
    econ = ex.evaluate(sized, plan, band.name)
    return Quote(
        buyer=buyer.id,
        plan=plan,
        units=units,
        annual_cost=econ.revenue,
        gross_margin=econ.gross_margin,
        meets_target=econ.meets_target,
        affordable=bx.affordable(buyer, econ.revenue),
        covers_campus=econ.usage.covered_learners >= a.bands[buyer.band].enrolled,
        needs_campus=buyer.weights["coverage"] >= COVERAGE_REQUIRED_AT,
        budget=buyer.max_annual_budget,
        fixed_share=econ.cost.fixed / econ.cost.total,
    )


def buyer_outcome(a: Assumptions, interviews: bx.InterviewSet, buyer: bx.Buyer) -> BuyerOutcome:
    """The viable plan with the highest modeled fit for this buyer."""
    viable = [p for p in PLAN_NAMES if quote(a, buyer, p).viable]
    best = max(viable, key=lambda p: (bx.fit(interviews, buyer, p).score, -PLAN_NAMES.index(p)), default=None)
    return BuyerOutcome(
        buyer=buyer.id,
        first_choice=buyer.stated_preference,
        first_choice_viable=buyer.stated_preference in viable,
        best_viable=best,
    )


def cost_gap(a: Assumptions, buyer: bx.Buyer, plan: str) -> float:
    """Share of cost to serve that must go for ``plan`` to hit target at the buyer's budget.

    Pricing the plan at exactly the buyer's budget, this is how much the
    delivery cost would have to fall. Zero means no cost change is needed.
    """
    q = quote(a, buyer, plan)
    revenue = min(q.annual_cost, buyer.max_annual_budget)
    current_cost = q.annual_cost * (1 - q.gross_margin)
    allowed = revenue * (1 - a.margin_target)
    return max(0.0, 1 - allowed / current_cost) if current_cost > 0 else 0.0


def recommend_band(a: Assumptions, interviews: bx.InterviewSet, band: str) -> BandRecommendation:
    """Lead with the plan that is the best viable option for the most buyers."""
    pool = interviews.in_band(band)
    votes = dict(bx.stated_counts(interviews, band))
    if not pool:
        return BandRecommendation(band, None, votes, {p: 0 for p in PLAN_NAMES}, "No interviews in this band.")
    outcomes = [buyer_outcome(a, interviews, b) for b in pool]
    viable = {p: sum(quote(a, b, p).viable for b in pool) for p in PLAN_NAMES}
    best_for = {p: sum(o.best_viable == p for o in outcomes) for p in PLAN_NAMES}
    first_ok = sum(o.first_choice_viable for o in outcomes)

    if not any(best_for.values()):
        firsts = [quote(a, b, b.stated_preference) for b in pool]
        gaps = sorted(cost_gap(a, b, b.stated_preference) for b in pool)
        fixed = sorted(q.fixed_share for q in firsts)
        return BandRecommendation(
            band=band,
            plan=None,
            stated_votes=votes,
            viable_buyers=viable,
            rationale=(
                f"No plan is viable for any of the {len(pool)} buyers at list price. Their first choices "
                f"need a {_span(gaps)} cut in cost to serve at their budgets, and "
                f"{_span(fixed)} of that cost is fixed per account."
            ),
        )

    lead = max(PLAN_NAMES, key=lambda p: (best_for[p], votes[p], -PLAN_NAMES.index(p)))
    rationale = (
        f"{lead} is the best viable option for {best_for[lead]} of {len(pool)} buyers. "
        f"{first_ok} of {len(pool)} buyers can get their own first choice."
    )
    return BandRecommendation(band=band, plan=lead, stated_votes=votes, viable_buyers=viable, rationale=rationale)


def recommend_all(a: Assumptions, interviews: bx.InterviewSet) -> list[BandRecommendation]:
    """One recommendation per band, in band order."""
    return [recommend_band(a, interviews, band) for band in a.bands]


def _span(values: list[float]) -> str:
    """Format a sorted list of shares as a single value or a low-high range."""
    lo, hi = f"{values[0]:.0%}", f"{values[-1]:.0%}"
    return lo if lo == hi else f"{lo}-{hi}"
