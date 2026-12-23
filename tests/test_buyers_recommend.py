import json

import pytest

from planfit import assumptions as ax
from planfit import buyers as bx
from planfit import recommend as rx
from planfit import renewals as rn


@pytest.fixture
def a():
    return ax.load()


@pytest.fixture
def i():
    return bx.load()


def test_eight_buyers_across_bands(i):
    assert len(i.buyers) == 8
    assert {b.band for b in i.buyers} == set(ax.BAND_NAMES)


def test_incomplete_weights_rejected(tmp_path):
    raw = json.loads(bx.DEFAULT_PATH.read_text())
    del raw["buyers"][0]["weights"]["coverage"]
    p = tmp_path / "i.json"
    p.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="missing criteria"):
        bx.load(p)


def test_unknown_stated_plan_rejected(tmp_path):
    raw = json.loads(bx.DEFAULT_PATH.read_text())
    raw["buyers"][0]["stated_preference"] = "Freemium"
    p = tmp_path / "i.json"
    p.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="unknown plan"):
        bx.load(p)


def test_stated_counts_total(i):
    c = bx.stated_counts(i)
    assert sum(c.values()) == 8
    assert c == {"Seat": 1, "Cohort": 4, "Annual": 3}


def test_stated_counts_by_band_include_zeros(i):
    assert bx.stated_counts(i, "Large") == {"Seat": 0, "Cohort": 0, "Annual": 2}


def test_fit_score_bounded_and_reasons(i):
    b = i.buyers[0]
    for plan in ax.PLAN_NAMES:
        f = bx.fit(i, b, plan)
        assert 0 < f.score <= 1
        assert len(f.top_reasons) == 2


def test_cio_fits_annual_best(i):
    cio = next(b for b in i.buyers if b.id == "B1")
    assert bx.modeled_preference(i, cio) == "Annual"
    assert "predictability" in bx.fit(i, cio, "Annual").top_reasons


def test_usage_buyer_fits_seat(i):
    dean = next(b for b in i.buyers if b.id == "B7")
    assert bx.modeled_preference(i, dean) == "Seat"


def test_agreement_reports_the_disagreement(i):
    assert bx.agreement(i) == (7, 8)
    b3 = next(b for b in i.buyers if b.id == "B3")
    assert bx.modeled_preference(i, b3) != b3.stated_preference


def test_affordable_boundary(i):
    b = i.buyers[0]
    assert bx.affordable(b, b.max_annual_budget)
    assert not bx.affordable(b, b.max_annual_budget + 1)


def test_cohort_quote_shrinks_to_budget(a, i):
    b8 = next(b for b in i.buyers if b.id == "B8")
    q = rx.quote(a, b8, "Cohort")
    assert q.units == 5
    assert q.annual_cost == pytest.approx(30000)
    assert q.affordable


def test_cohort_quote_capped_at_band_size(a, i):
    b1 = next(b for b in i.buyers if b.id == "B1")
    q = rx.quote(a, b1, "Cohort")
    assert q.units == a.bands["Large"].cohorts


def test_cohort_quote_minimum_one(a, i):
    poor = bx.Buyer(**{**i.buyers[7].__dict__, "max_annual_budget": 10})
    q = rx.quote(a, poor, "Cohort")
    assert q.units == 1 and not q.affordable


def test_smaller_cohort_quote_has_lower_margin_within_band(a, i):
    """Same band, so fixed costs match; fewer cohorts means thinner margin."""
    b5 = next(b for b in i.buyers if b.id == "B5")
    b8 = next(b for b in i.buyers if b.id == "B8")
    q5, q8 = rx.quote(a, b5, "Cohort"), rx.quote(a, b8, "Cohort")
    assert q8.units < q5.units
    assert q8.gross_margin < q5.gross_margin


def test_quote_does_not_mutate_assumptions(a, i):
    before = a.bands["Small"].cohorts
    rx.quote(a, i.buyers[4], "Cohort")
    assert a.bands["Small"].cohorts == before


def test_viable_requires_margin_budget_and_requirements(a, i):
    for b in i.buyers:
        for p in ax.PLAN_NAMES:
            q = rx.quote(a, b, p)
            assert q.viable == (q.meets_target and q.affordable and q.meets_requirements)


def test_coverage_buyer_rejects_partial_cohort(a, i):
    b1 = next(b for b in i.buyers if b.id == "B1")
    q = rx.quote(a, b1, "Cohort")
    assert q.meets_target and q.affordable
    assert q.needs_campus and not q.covers_campus
    assert not q.viable
    assert "partial campus coverage" in q.blockers()


def test_blockers_name_cost_and_budget(a, i):
    b7 = next(b for b in i.buyers if b.id == "B7")
    assert rx.quote(a, b7, "Seat").blockers() == ["$187,200 cost vs $80,000 budget"]


def test_no_band_has_a_viable_offer_at_list_price(a, i):
    for r in rx.recommend_all(a, i):
        assert r.plan is None
        assert "No plan is viable" in r.rationale
        assert "fixed per account" in r.rationale


def test_no_buyer_gets_first_choice_at_list_price(a, i):
    assert not any(rx.buyer_outcome(a, i, b).first_choice_viable for b in i.buyers)


def _lower_fixed(a, f=0.5):
    from dataclasses import replace

    costs = replace(a.costs, platform_fixed_per_account_year=a.costs.platform_fixed_per_account_year * f,
                    support_hourly_rate=a.costs.support_hourly_rate * f,
                    csm_loaded_salary=a.costs.csm_loaded_salary * f)
    bands = {k: replace(b, onboarding_cost=b.onboarding_cost * f) for k, b in a.bands.items()}
    return replace(a, costs=costs, bands=bands)


def test_lead_offer_counts_the_same_buyers_who_can_buy_it(a, i):
    """The lead plan must be the best viable plan for the buyers it is credited to."""
    cheap = _lower_fixed(a)
    for r in rx.recommend_all(cheap, i):
        if r.plan is None:
            continue
        credited = [b for b in i.in_band(r.band) if rx.buyer_outcome(cheap, i, b).best_viable == r.plan]
        assert credited
        assert all(rx.quote(cheap, b, r.plan).viable for b in credited)


def test_halving_fixed_cost_unlocks_more_buyers_than_halving_inference(a, i):
    from dataclasses import replace

    def viable(x):
        return sum(rx.buyer_outcome(x, i, b).best_viable is not None for b in i.buyers)

    cheap_infer = replace(a, costs=replace(a.costs, inference_per_active_learner_month=0.45))
    assert viable(_lower_fixed(a)) > viable(cheap_infer)


def test_cost_gap_zero_when_already_viable(a, i):
    cheap = _lower_fixed(a, 0.1)
    for b in i.buyers:
        if rx.quote(cheap, b, b.stated_preference).viable:
            assert rx.cost_gap(cheap, b, b.stated_preference) == 0


def test_empty_band_does_not_crash(a, i):
    from dataclasses import replace

    only_small = replace(i, buyers=tuple(b for b in i.buyers if b.band == "Small"))
    r = rx.recommend_band(a, only_small, "Large")
    assert r.plan is None and r.rationale == "No interviews in this band."


def test_large_annual_cannot_meet_margin_and_budget_at_once(a, i):
    """At its margin floor the large Annual plan exceeds every large budget."""
    from planfit import economics as ex

    floor = ex.price_floor(a, "Annual", "Large")
    at_floor = a.with_prices(annual_price={**a.annual_price, "Large": floor})
    assert ex.evaluate(at_floor, "Annual", "Large").meets_target
    assert rx.recommend_band(at_floor, i, "Large").viable_buyers["Annual"] == 0
    assert floor > max(b.max_annual_budget for b in i.in_band("Large"))


def test_renewal_projection_math(a):
    o = rn.project(a, "Seat", starting_arr=100.0)
    assert [round(y.arr, 4) for y in o.years] == [100.0, 86.4, round(86.4 * 0.864, 4)]
    assert o.net_revenue_retention == pytest.approx(0.864)
    assert o.gross_revenue_retention == pytest.approx(0.8)
    assert o.cumulative_revenue == pytest.approx(sum(y.arr for y in o.years))


def test_renewal_accounts_decline(a):
    o = rn.project(a, "Annual", starting_arr=1.0, starting_accounts=10)
    assert o.years[-1].accounts == pytest.approx(10 * 0.9 * 0.9)


def test_renewal_input_validation(a):
    with pytest.raises(ValueError):
        rn.project(a, "Seat", starting_arr=0)
    with pytest.raises(ValueError):
        rn.project(a, "Seat", starting_arr=1, years=0)


def test_cohort_has_best_three_year_multiple(a):
    multiples = {p: rn.project(a, p, 1.0).revenue_multiple for p in ax.PLAN_NAMES}
    assert max(multiples, key=multiples.get) == "Cohort"
