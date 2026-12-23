"""Buyer-proxy interviews: stated preferences, modeled fit and budget checks."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from planfit.assumptions import PLAN_NAMES, ROOT

DEFAULT_PATH = ROOT / "data" / "interviews.json"


@dataclass(frozen=True)
class Buyer:
    """One structured buyer-proxy interview."""

    id: str
    role: str
    band: str
    budget_style: str
    max_annual_budget: float
    stated_preference: str
    weights: dict[str, int]
    quote_summary: str


@dataclass(frozen=True)
class InterviewSet:
    """All interviews plus the attribute scores used to model fit."""

    criteria: tuple[str, ...]
    buyers: tuple[Buyer, ...]
    plan_attributes: dict[str, dict[str, int]]

    def in_band(self, band: str) -> list[Buyer]:
        return [b for b in self.buyers if b.band == band]


@dataclass(frozen=True)
class Fit:
    """Modeled fit of one plan for one buyer."""

    plan: str
    score: float
    top_reasons: tuple[str, ...]


def load(path: Path | str = DEFAULT_PATH) -> InterviewSet:
    """Load interviews and check that every buyer answered every criterion."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    criteria = tuple(raw["criteria"])
    buyers = tuple(Buyer(**b) for b in raw["buyers"])
    attrs = raw["plan_attributes"]
    for b in buyers:
        if set(b.weights) != set(criteria):
            raise ValueError(f"Buyer {b.id} is missing criteria")
        if b.stated_preference not in PLAN_NAMES:
            raise ValueError(f"Buyer {b.id} prefers unknown plan {b.stated_preference}")
    for plan in PLAN_NAMES:
        if set(attrs.get(plan, {})) != set(criteria):
            raise ValueError(f"Plan {plan} attribute scores are incomplete")
    return InterviewSet(criteria=criteria, buyers=buyers, plan_attributes=attrs)


def fit(interviews: InterviewSet, buyer: Buyer, plan: str) -> Fit:
    """Weighted fit on a 0-1 scale, with the criteria that drive it most."""
    attrs = interviews.plan_attributes[plan]
    contributions = {c: buyer.weights[c] * attrs[c] for c in interviews.criteria}
    max_total = sum(buyer.weights[c] * 5 for c in interviews.criteria)
    ranked = sorted(contributions, key=lambda c: (-contributions[c], c))
    return Fit(plan=plan, score=sum(contributions.values()) / max_total, top_reasons=tuple(ranked[:2]))


def modeled_preference(interviews: InterviewSet, buyer: Buyer) -> str:
    """Plan with the highest modeled fit; ties go to the earlier plan in PLAN_NAMES."""
    scores = {p: fit(interviews, buyer, p).score for p in PLAN_NAMES}
    return max(PLAN_NAMES, key=lambda p: (round(scores[p], 9), -PLAN_NAMES.index(p)))


def stated_counts(interviews: InterviewSet, band: str | None = None) -> Counter[str]:
    """How many buyers named each plan as their first choice."""
    pool = interviews.buyers if band is None else interviews.in_band(band)
    counts: Counter[str] = Counter({p: 0 for p in PLAN_NAMES})
    counts.update(b.stated_preference for b in pool)
    return counts


def agreement(interviews: InterviewSet) -> tuple[int, int]:
    """Buyers whose modeled preference matches what they said, and the total."""
    hits = sum(modeled_preference(interviews, b) == b.stated_preference for b in interviews.buyers)
    return hits, len(interviews.buyers)


def affordable(buyer: Buyer, annual_cost: float) -> bool:
    """Whether a quote fits inside the buyer's stated annual budget."""
    return annual_cost <= buyer.max_annual_budget
