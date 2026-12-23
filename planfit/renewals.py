"""Three-year renewal economics for a book of accounts on one plan."""

from __future__ import annotations

from dataclasses import dataclass

from planfit.assumptions import Assumptions


@dataclass(frozen=True)
class RenewalYear:
    """State of a book of business at the end of one contract year."""

    year: int
    accounts: float
    arr: float


@dataclass(frozen=True)
class RenewalOutlook:
    """Retention metrics and cumulative revenue for a plan."""

    plan: str
    years: tuple[RenewalYear, ...]
    gross_revenue_retention: float
    net_revenue_retention: float
    cumulative_revenue: float

    @property
    def revenue_multiple(self) -> float:
        """Cumulative revenue over the horizon divided by year-one ARR."""
        return self.cumulative_revenue / self.years[0].arr


def project(
    a: Assumptions,
    plan: str,
    starting_arr: float,
    starting_accounts: float = 1.0,
    years: int = 3,
) -> RenewalOutlook:
    """Project ARR for a cohort of accounts that all start on ``plan``.

    Each year a share of logos renews; renewed accounts grow by the plan's
    expansion rate. Gross revenue retention ignores expansion; net revenue
    retention includes it.
    """
    if years < 1:
        raise ValueError("Horizon must be at least one year")
    if starting_arr <= 0:
        raise ValueError("Starting ARR must be positive")
    r = a.renewals[plan]
    rows = [RenewalYear(1, starting_accounts, starting_arr)]
    for year in range(2, years + 1):
        prev = rows[-1]
        rows.append(
            RenewalYear(
                year=year,
                accounts=prev.accounts * r.logo_retention,
                arr=prev.arr * r.logo_retention * (1 + r.expansion),
            )
        )
    return RenewalOutlook(
        plan=plan,
        years=tuple(rows),
        gross_revenue_retention=r.logo_retention,
        net_revenue_retention=r.logo_retention * (1 + r.expansion),
        cumulative_revenue=sum(row.arr for row in rows),
    )
