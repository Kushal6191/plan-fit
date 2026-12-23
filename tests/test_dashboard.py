import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def test_dashboard_renders_without_errors():
    at = AppTest.from_file("app/dashboard.py", default_timeout=60).run()
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Plans at 65%+ margin"] == "6 of 9"
    assert metrics["Buyers with a viable plan"] == "0 of 8"
    assert metrics["Bands with a lead offer"] == "0 of 3"


def test_raising_seat_price_updates_margin_count():
    at = AppTest.from_file("app/dashboard.py", default_timeout=60).run()
    at.slider[0].set_value(9.0).run()
    assert not at.exception
    assert {m.label: m.value for m in at.metric}["Plans at 65%+ margin"] == "7 of 9"
