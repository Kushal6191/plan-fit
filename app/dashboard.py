"""Streamlit pricing desk: change list prices and see margin, budgets and renewals."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from planfit import assumptions as ax  # noqa: E402
from planfit import buyers as bx  # noqa: E402
from planfit import economics as ex  # noqa: E402
from planfit import recommend as rx  # noqa: E402
from planfit import renewals as rn  # noqa: E402

st.set_page_config(page_title="Plan Fit", layout="wide")

base = ax.load()
interviews = bx.load()

st.title("Plan Fit")
st.caption("Pricing and renewal model for an AI learning partner sold to universities. Modeled assumptions, proxy interviews.")

with st.sidebar:
    st.header("List prices")
    seat = st.slider("Seat: $ per active learner-month", 2.0, 12.0, float(base.seat_price), 0.25)
    cohort = st.slider("Cohort: $ per cohort-term", 1000, 6000, int(base.cohort.price_per_cohort_term), 100)
    annual = {
        band: st.number_input(f"Annual: {band} $ per year", 20000, 800000, int(base.annual_price[band]), 5000)
        for band in base.bands
    }
    band = st.selectbox("Band to inspect", list(base.bands))

a = base.with_prices(seat_price=seat, cohort_price=cohort, annual_price={k: float(v) for k, v in annual.items()})
grid = ex.grid(a)

passing = sum(e.meets_target for e in grid)
recs = rx.recommend_all(a, interviews)
outcomes = [rx.buyer_outcome(a, interviews, b) for b in interviews.buyers]
target = f"{a.margin_target:.0%}"
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"Plans at {target}+ margin", f"{passing} of 9")
c2.metric("Buyers with a viable plan", f"{sum(o.best_viable is not None for o in outcomes)} of {len(outcomes)}")
c3.metric("Buyers who get first choice", f"{sum(o.first_choice_viable for o in outcomes)} of {len(outcomes)}")
c4.metric("Bands with a lead offer", f"{sum(r.plan is not None for r in recs)} of {len(recs)}")

st.subheader("Gross margin by plan and band")
df = pd.DataFrame(
    [
        {
            "Band": e.band,
            "Plan": e.plan,
            "Revenue": round(e.revenue),
            "Cost to serve": round(e.cost.total),
            "Gross margin %": round(e.gross_margin * 100, 1),
            "Meets target": "Yes" if e.meets_target else "No",
        }
        for e in grid
    ]
)
st.dataframe(df, hide_index=True, width="stretch")

left, right = st.columns(2)
with left:
    st.subheader(f"{band}: cost to serve")
    rows = []
    for plan in ax.PLAN_NAMES:
        c = ex.evaluate(a, plan, band).cost
        rows.append({"Plan": plan, "Variable": c.variable, "Platform": c.platform, "Support": c.support,
                     "Customer success": c.success, "Onboarding": c.onboarding})
    st.bar_chart(pd.DataFrame(rows).set_index("Plan"))
with right:
    st.subheader(f"{band}: buyer quotes")
    quotes = [rx.quote(a, b, p) for b in interviews.in_band(band) for p in ax.PLAN_NAMES]
    st.dataframe(
        pd.DataFrame(
            [
                {"Buyer": q.buyer, "Plan": q.plan, "Units": q.units, "Annual cost": round(q.annual_cost),
                 "Margin %": round(q.gross_margin * 100, 1), "In budget": q.affordable,
                 "Meets requirements": q.meets_requirements, "Viable": q.viable}
                for q in quotes
            ]
        ),
        hide_index=True,
        width="stretch",
    )

st.subheader("Recommendation")
for r in recs:
    st.markdown(f"**{r.band}: {r.plan or 'no viable offer'}.** {r.rationale}")

st.subheader("Three-year renewal outlook per $100k of year-one ARR")
renew = pd.DataFrame(
    {plan: [row.arr for row in rn.project(a, plan, 100_000).years] for plan in ax.PLAN_NAMES},
    index=["Year 1", "Year 2", "Year 3"],
)
st.line_chart(renew)

with st.expander("Buyer-proxy interview notes"):
    for b in interviews.buyers:
        st.markdown(f"**{b.id} · {b.role} ({b.band})**: {b.quote_summary} First choice: {b.stated_preference}.")
