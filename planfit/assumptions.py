"""Typed planning assumptions loaded from ``data/assumptions.json``."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "data" / "assumptions.json"

PLAN_NAMES = ("Seat", "Cohort", "Annual")
BAND_NAMES = ("Small", "Mid", "Large")


@dataclass(frozen=True)
class Costs:
    """Unit and fixed delivery costs."""

    inference_per_active_learner_month: float
    hosting_per_active_learner_month: float
    platform_fixed_per_account_year: float
    support_hourly_rate: float
    csm_loaded_salary: float
    onboarding_amortization_years: int

    @property
    def variable_per_active_learner_month(self) -> float:
        """Inference plus hosting for one active learner for one month."""
        return self.inference_per_active_learner_month + self.hosting_per_active_learner_month


@dataclass(frozen=True)
class Tier:
    """Support level bundled with a band."""

    name: str
    support_hours_year: float
    csm_fte: float


@dataclass(frozen=True)
class Band:
    """A representative institution for one enrollment band."""

    name: str
    enrolled: int
    activation_rate: float
    active_months: int
    tier: str
    onboarding_cost: float
    cohorts: int


@dataclass(frozen=True)
class CohortTerms:
    """Commercial terms of the cohort plan."""

    price_per_cohort_term: float
    cohort_size: int
    terms_per_year: int
    cohort_activation_rate: float
    active_months_per_term: int


@dataclass(frozen=True)
class Renewal:
    """Annual logo retention and expansion of retained accounts for a plan."""

    logo_retention: float
    expansion: float


@dataclass(frozen=True)
class Assumptions:
    """Every input the model needs, in one immutable object."""

    costs: Costs
    tiers: dict[str, Tier]
    bands: dict[str, Band]
    seat_price: float
    cohort: CohortTerms
    annual_price: dict[str, float]
    renewals: dict[str, Renewal]
    margin_target: float
    source: str = field(default="default", compare=False)

    def with_prices(
        self,
        seat_price: float | None = None,
        cohort_price: float | None = None,
        annual_price: dict[str, float] | None = None,
    ) -> "Assumptions":
        """Return a copy with one or more list prices changed."""
        cohort = self.cohort
        if cohort_price is not None:
            cohort = replace(cohort, price_per_cohort_term=cohort_price)
        updated = replace(
            self,
            seat_price=self.seat_price if seat_price is None else seat_price,
            cohort=cohort,
            annual_price=dict(self.annual_price if annual_price is None else annual_price),
        )
        _validate(updated)
        return updated


def _validate(a: Assumptions) -> None:
    if a.seat_price <= 0 or a.cohort.price_per_cohort_term <= 0:
        raise ValueError("List prices must be positive")
    if any(v <= 0 for v in a.annual_price.values()):
        raise ValueError("Annual prices must be positive")
    c = a.costs
    if min(c.inference_per_active_learner_month, c.hosting_per_active_learner_month,
           c.platform_fixed_per_account_year, c.support_hourly_rate, c.csm_loaded_salary) < 0:
        raise ValueError("Costs cannot be negative")
    if c.onboarding_amortization_years < 1:
        raise ValueError("Onboarding amortization must be at least one year")
    co = a.cohort
    if not 0 < co.cohort_activation_rate <= 1:
        raise ValueError("Cohort activation rate must be in (0, 1]")
    if min(co.cohort_size, co.terms_per_year, co.active_months_per_term) < 1:
        raise ValueError("Cohort size, terms and active months must be at least one")
    for tier in a.tiers.values():
        if tier.support_hours_year < 0 or not 0 <= tier.csm_fte <= 1:
            raise ValueError(f"Invalid tier {tier.name}")
    for band in a.bands.values():
        if band.tier not in a.tiers:
            raise ValueError(f"Band {band.name} uses unknown tier {band.tier}")
        if not 0 < band.activation_rate <= 1:
            raise ValueError(f"Band {band.name} activation rate must be in (0, 1]")
        if band.enrolled < 1 or band.cohorts < 1 or not 1 <= band.active_months <= 12:
            raise ValueError(f"Band {band.name} has invalid size or active months")
        if band.onboarding_cost < 0:
            raise ValueError(f"Band {band.name} onboarding cost cannot be negative")
        if band.name not in a.annual_price:
            raise ValueError(f"No annual price for band {band.name}")
    if not 0 < a.margin_target < 1:
        raise ValueError("Margin target must be between 0 and 1")
    for name in PLAN_NAMES:
        if name not in a.renewals:
            raise ValueError(f"No renewal assumptions for plan {name}")
        r = a.renewals[name]
        if not 0 <= r.logo_retention <= 1 or r.expansion < 0:
            raise ValueError(f"Invalid renewal assumptions for plan {name}")


def load(path: Path | str = DEFAULT_PATH) -> Assumptions:
    """Load and validate assumptions from a JSON file."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    tiers = {name: Tier(name=name, **v) for name, v in raw["tiers"].items()}
    bands = {name: Band(name=name, **v) for name, v in raw["bands"].items()}
    plans = raw["plans"]
    a = Assumptions(
        costs=Costs(**raw["costs"]),
        tiers=tiers,
        bands=bands,
        seat_price=float(plans["Seat"]["price_per_active_learner_month"]),
        cohort=CohortTerms(**plans["Cohort"]),
        annual_price={k: float(v) for k, v in plans["Annual"]["price_by_band"].items()},
        renewals={name: Renewal(**v) for name, v in raw["renewals"].items()},
        margin_target=float(raw["margin_target"]),
        source=str(path),
    )
    _validate(a)
    return a
