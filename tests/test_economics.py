from dataclasses import replace

import pytest

from planfit import assumptions as ax
from planfit import economics as ex


@pytest.fixture
def a():
    return ax.load()


def test_load_validates_defaults(a):
    assert set(a.bands) == set(ax.BAND_NAMES)
    assert a.margin_target == pytest.approx(0.65)


def test_unknown_tier_rejected(tmp_path):
    import json

    raw = json.loads(ax.DEFAULT_PATH.read_text())
    raw["bands"]["Small"]["tier"] = "Gold"
    p = tmp_path / "a.json"
    p.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="unknown tier"):
        ax.load(p)


def test_bad_activation_rejected(tmp_path):
    import json

    raw = json.loads(ax.DEFAULT_PATH.read_text())
    raw["bands"]["Mid"]["activation_rate"] = 1.5
    p = tmp_path / "a.json"
    p.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="activation"):
        ax.load(p)


def test_missing_annual_price_rejected(tmp_path):
    import json

    raw = json.loads(ax.DEFAULT_PATH.read_text())
    del raw["plans"]["Annual"]["price_by_band"]["Large"]
    p = tmp_path / "a.json"
    p.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="annual price"):
        ax.load(p)


def test_seat_usage_is_enrolled_times_activation_times_months(a):
    band = a.bands["Mid"]
    u = ex.usage(a, "Seat", band)
    assert u.covered_learners == 12000
    assert u.active_learner_months == pytest.approx(12000 * 0.3 * 8)


def test_cohort_usage_uses_cohort_activation(a):
    u = ex.usage(a, "Cohort", a.bands["Small"])
    assert u.covered_learners == 10 * 100
    assert u.active_learner_months == pytest.approx(1000 * 0.6 * 4 * 2)


def test_annual_and_seat_share_usage(a):
    band = a.bands["Large"]
    assert ex.usage(a, "Annual", band) == ex.usage(a, "Seat", band)


def test_revenue_by_plan(a):
    assert ex.revenue(a, "Seat", a.bands["Small"]) == pytest.approx(6.5 * 4000 * 0.35 * 8)
    assert ex.revenue(a, "Cohort", a.bands["Mid"]) == pytest.approx(3000 * 25 * 2)
    assert ex.revenue(a, "Annual", a.bands["Large"]) == 380000


def test_unknown_plan_raises(a):
    with pytest.raises(ValueError):
        ex.revenue(a, "Freemium", a.bands["Small"])
    with pytest.raises(ValueError):
        ex.usage(a, "Freemium", a.bands["Small"])
    with pytest.raises(ValueError):
        ex.price_floor(a, "Freemium", "Small")


def test_cost_breakdown_components(a):
    c = ex.cost_to_serve(a, "Annual", a.bands["Small"])
    assert c.variable == pytest.approx(4000 * 0.35 * 8 * 1.05)
    assert c.platform == 6000
    assert c.support == pytest.approx(40 * 85)
    assert c.success == pytest.approx(0.05 * 130000)
    assert c.onboarding == pytest.approx(8000 / 3)
    assert c.total == pytest.approx(c.variable + c.fixed)


def test_margin_matches_hand_calculation(a):
    e = ex.evaluate(a, "Cohort", "Mid")
    cost = 25 * 100 * 0.6 * 4 * 2 * 1.05 + 6000 + 120 * 85 + 0.1 * 130000 + 15000 / 3
    assert e.cost.total == pytest.approx(cost)
    assert e.gross_margin == pytest.approx((150000 - cost) / 150000)


def test_grid_has_nine_cells_in_stable_order(a):
    g = ex.grid(a)
    assert len(g) == 9
    assert [(e.band, e.plan) for e in g[:3]] == [("Small", "Seat"), ("Small", "Cohort"), ("Small", "Annual")]


def test_base_case_pass_count(a):
    assert sum(e.meets_target for e in ex.grid(a)) == 6


@pytest.mark.parametrize("plan", ax.PLAN_NAMES)
@pytest.mark.parametrize("band", ax.BAND_NAMES)
def test_price_floor_reaches_target(a, plan, band):
    floor = ex.price_floor(a, plan, band)
    if plan == "Seat":
        priced = a.with_prices(seat_price=floor)
    elif plan == "Cohort":
        priced = a.with_prices(cohort_price=floor)
    else:
        priced = a.with_prices(annual_price={**a.annual_price, band: floor})
    assert ex.evaluate(priced, plan, band).meets_target


def test_price_floor_is_tight_for_seat(a):
    floor = ex.price_floor(a, "Seat", "Small")
    below = a.with_prices(seat_price=floor - 0.02)
    assert not ex.evaluate(below, "Seat", "Small").meets_target


def test_with_prices_does_not_mutate_original(a):
    b = a.with_prices(seat_price=9.0, annual_price={**a.annual_price, "Small": 1.0})
    assert a.seat_price == 6.5 and a.annual_price["Small"] == 90000
    assert b.seat_price == 9.0


def test_activation_breakeven_only_for_annual(a):
    with pytest.raises(ValueError):
        ex.activation_breakeven(a, "Seat", "Small")


def test_activation_breakeven_is_the_crossing_point(a):
    rate = ex.activation_breakeven(a, "Annual", "Mid")
    bands = {**a.bands, "Mid": replace(a.bands["Mid"], activation_rate=rate)}
    at = ex.evaluate(replace(a, bands=bands), "Annual", "Mid")
    assert at.gross_margin == pytest.approx(a.margin_target)


def test_activation_breakeven_none_when_always_profitable(a):
    rich = a.with_prices(annual_price={**a.annual_price, "Small": 10_000_000})
    assert ex.activation_breakeven(rich, "Annual", "Small") is None


def test_more_activation_lowers_annual_margin(a):
    hi = {**a.bands, "Large": replace(a.bands["Large"], activation_rate=0.5)}
    assert ex.evaluate(replace(a, bands=hi), "Annual", "Large").gross_margin < ex.evaluate(a, "Annual", "Large").gross_margin


def _write(tmp_path, mutate):
    import json

    raw = json.loads(ax.DEFAULT_PATH.read_text())
    mutate(raw)
    p = tmp_path / "a.json"
    p.write_text(json.dumps(raw))
    return p


@pytest.mark.parametrize(
    "mutate, match",
    [
        (lambda r: r["plans"]["Cohort"].update(price_per_cohort_term=-3000), "positive"),
        (lambda r: r["plans"]["Cohort"].update(price_per_cohort_term=0), "positive"),
        (lambda r: r["plans"]["Seat"].update(price_per_active_learner_month=0), "positive"),
        (lambda r: r["costs"].update(onboarding_amortization_years=0), "amortization"),
        (lambda r: r["plans"]["Cohort"].update(cohort_activation_rate=1.5), "Cohort activation"),
        (lambda r: r["costs"].update(support_hourly_rate=-1), "negative"),
        (lambda r: r["bands"]["Small"].update(active_months=13), "active months"),
    ],
)
def test_invalid_inputs_rejected(tmp_path, mutate, match):
    with pytest.raises(ValueError, match=match):
        ax.load(_write(tmp_path, mutate))


def test_with_prices_validates(a):
    with pytest.raises(ValueError):
        a.with_prices(cohort_price=-1)


@pytest.mark.parametrize("plan", ax.PLAN_NAMES)
@pytest.mark.parametrize("band", ax.BAND_NAMES)
def test_price_just_below_floor_fails(a, plan, band):
    floor = ex.price_floor(a, plan, band)
    step = {"Seat": 0.01, "Cohort": 1.0, "Annual": 100.0}[plan]
    below = floor - step
    if plan == "Seat":
        priced = a.with_prices(seat_price=below)
    elif plan == "Cohort":
        priced = a.with_prices(cohort_price=below)
    else:
        priced = a.with_prices(annual_price={**a.annual_price, band: below})
    assert not ex.evaluate(priced, plan, band).meets_target


def test_activation_breakeven_unreachable_when_fixed_costs_break_target(a):
    import math

    cheap = a.with_prices(annual_price={**a.annual_price, "Small": 20000})
    assert math.isnan(ex.activation_breakeven(cheap, "Annual", "Small"))
