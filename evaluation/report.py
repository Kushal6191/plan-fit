"""Regenerate evaluation/report.md and the README results block.

The output is deterministic: running this twice produces identical files, and
CI fails if the committed report drifts from the model.
"""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from planfit import assumptions as ax
from planfit import buyers as bx
from planfit import economics as ex
from planfit import recommend as rx
from planfit import renewals as rn

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "evaluation" / "report.md"
README = ROOT / "README.md"
START, END = "<!-- results:start -->", "<!-- results:end -->"


def money(x: float) -> str:
    return f"${x:,.0f}"


def margin_table(a: ax.Assumptions) -> list[str]:
    lines = [
        f"| Band | Plan | Revenue / yr | Cost to serve / yr | Gross margin | {a.margin_target:.0%} target | Price floor |",
        "| --- | --- | ---: | ---: | ---: | :---: | ---: |",
    ]
    for e in ex.grid(a):
        floor = ex.price_floor(a, e.plan, e.band)
        floor_txt = f"${floor:,.2f}/learner-mo" if e.plan == "Seat" else (
            f"${floor:,.0f}/cohort-term" if e.plan == "Cohort" else money(floor))
        lines.append(
            f"| {e.band} | {e.plan} | {money(e.revenue)} | {money(e.cost.total)} | "
            f"{e.gross_margin:.1%} | {'Pass' if e.meets_target else 'Miss'} | {floor_txt} |"
        )
    return lines


def preference_table(i: bx.InterviewSet, a: ax.Assumptions) -> list[str]:
    lines = ["| Band | Buyers | Seat | Cohort | Annual |", "| --- | ---: | ---: | ---: | ---: |"]
    for band in a.bands:
        c = bx.stated_counts(i, band)
        lines.append(f"| {band} | {len(i.in_band(band))} | {c['Seat']} | {c['Cohort']} | {c['Annual']} |")
    total = bx.stated_counts(i)
    lines.append(f"| **All** | **{len(i.buyers)}** | **{total['Seat']}** | **{total['Cohort']}** | **{total['Annual']}** |")
    return lines


def buyer_table(a: ax.Assumptions, i: bx.InterviewSet) -> list[str]:
    """Per-buyer view: first choice, what blocks it, and the cost cut it would need."""
    lines = [
        "| Buyer | Band | First choice | Quote | Budget | Margin | Blocked by | Cost cut needed | Fixed share of cost |",
        "| --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: |",
    ]
    for b in i.buyers:
        q = rx.quote(a, b, b.stated_preference)
        lines.append(
            f"| {b.id} | {b.band} | {b.stated_preference} | {money(q.annual_cost)} | {money(b.max_annual_budget)} | "
            f"{q.gross_margin:.1%} | {', '.join(q.blockers()) or 'Viable'} | {rx.cost_gap(a, b, b.stated_preference):.0%} | "
            f"{q.fixed_share:.0%} |"
        )
    return lines


def recommendation_table(a: ax.Assumptions, i: bx.InterviewSet) -> list[str]:
    lines = ["| Band | Lead offer | Why |", "| --- | --- | --- |"]
    for r in rx.recommend_all(a, i):
        lines.append(f"| {r.band} | {r.plan or 'None viable'} | {r.rationale} |")
    return lines


def renewal_table(a: ax.Assumptions) -> list[str]:
    lines = [
        "| Plan | Logo retention | Expansion | GRR | NRR | 3-yr revenue per $1 of year-1 ARR |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for plan in ax.PLAN_NAMES:
        o = rn.project(a, plan, starting_arr=1.0)
        r = a.renewals[plan]
        lines.append(
            f"| {plan} | {r.logo_retention:.0%} | {r.expansion:.0%} | {o.gross_revenue_retention:.0%} | "
            f"{o.net_revenue_retention:.2%} | ${o.revenue_multiple:.2f} |"
        )
    return lines


def sensitivity_table(a: ax.Assumptions) -> list[str]:
    """Count passing plan-band cells when one driver moves."""
    interviews = bx.load()

    def passing(x: ax.Assumptions) -> int:
        return sum(e.meets_target for e in ex.grid(x))

    def viable_buyers(x: ax.Assumptions) -> int:
        return sum(rx.buyer_outcome(x, interviews, b).best_viable is not None for b in interviews.buyers)

    def scale_fixed(f: float) -> ax.Assumptions:
        """Scale every per-account fixed cost: platform, support, success and onboarding."""
        costs = replace(a.costs, platform_fixed_per_account_year=a.costs.platform_fixed_per_account_year * f,
                        support_hourly_rate=a.costs.support_hourly_rate * f,
                        csm_loaded_salary=a.costs.csm_loaded_salary * f)
        bands = {k: replace(b, onboarding_cost=b.onboarding_cost * f) for k, b in a.bands.items()}
        return replace(a, costs=costs, bands=bands)

    def scale_activation(f: float) -> ax.Assumptions:
        """Move institution and cohort activation together."""
        bands = {k: replace(b, activation_rate=min(1.0, b.activation_rate * f)) for k, b in a.bands.items()}
        cohort = replace(a.cohort, cohort_activation_rate=min(1.0, a.cohort.cohort_activation_rate * f))
        return replace(a, bands=bands, cohort=cohort)

    def scale_inference(f: float) -> ax.Assumptions:
        costs = replace(a.costs, inference_per_active_learner_month=a.costs.inference_per_active_learner_month * f)
        return replace(a, costs=costs)

    cases = [
        ("Base case", a),
        ("Activation -20%", scale_activation(0.8)),
        ("Activation +20%", scale_activation(1.2)),
        ("Inference cost -50%", scale_inference(0.5)),
        ("Inference cost +50%", scale_inference(1.5)),
        ("Fixed per-account cost -50%", scale_fixed(0.5)),
    ]
    lines = [
        f"| Scenario | Plans passing (of 9) | Buyers with a viable plan (of {len(interviews.buyers)}) |",
        "| --- | ---: | ---: |",
    ]
    lines += [f"| {name} | {passing(x)} | {viable_buyers(x)} |" for name, x in cases]
    return lines


def breakeven_lines(a: ax.Assumptions) -> list[str]:
    out = []
    for band in a.bands:
        rate = ex.activation_breakeven(a, "Annual", band)
        base = a.bands[band].activation_rate
        if rate is None:
            out.append(f"- {band}: the Annual plan holds the target even at full activation.")
        elif rate != rate:  # NaN: fixed costs alone break the target
            out.append(f"- {band}: the Annual plan cannot reach the target at any activation level.")
        else:
            out.append(f"- {band}: the Annual plan stays above target up to {rate:.1%} activation (base case {base:.0%}).")
    return out


def results_block(a: ax.Assumptions, i: bx.InterviewSet) -> str:
    passing = sum(e.meets_target for e in ex.grid(a))
    hits, total = bx.agreement(i)
    counts = bx.stated_counts(i)
    outcomes = [rx.buyer_outcome(a, i, b) for b in i.buyers]
    any_viable = sum(o.best_viable is not None for o in outcomes)
    first_ok = sum(o.first_choice_viable for o in outcomes)
    lines = [
        f"**{passing} of 9** plan-band combinations reach the {a.margin_target:.0%} gross margin target at list price, "
        f"but **{any_viable} of {total}** buyers have any plan that clears margin, budget and their own requirements "
        f"at once, and **{first_ok} of {total}** can get their first choice.",
        "",
        *margin_table(a),
        "",
        f"Buyer first choices across {total} proxy interviews: Cohort {counts['Cohort']}, "
        f"Annual {counts['Annual']}, Seat {counts['Seat']}. The weighted fit model matched "
        f"{hits} of {total} stated choices (in-sample, on the same profiles).",
        "",
        *buyer_table(a, i),
        "",
        *recommendation_table(a, i),
    ]
    return "\n".join(lines)


def full_report(a: ax.Assumptions, i: bx.InterviewSet) -> str:
    hits, total = bx.agreement(i)
    misses = [b for b in i.buyers if bx.modeled_preference(i, b) != b.stated_preference]
    miss_txt = "; ".join(
        f"{b.id} ({b.role}) said {b.stated_preference}, model picked {bx.modeled_preference(i, b)}" for b in misses
    ) or "none"
    sections = [
        "# Evaluation report",
        "",
        "Regenerate with `python -m evaluation.report`. All figures come from "
        "`data/assumptions.json` and `data/interviews.json`.",
        "",
        "## Gross margin by plan and band",
        "",
        *margin_table(a),
        "",
        "## Buyer preferences (counts)",
        "",
        *preference_table(i, a),
        "",
        f"Modeled fit agreed with stated preference for {hits} of {total} buyers. Disagreements: {miss_txt}.",
        "",
        "## Buyer outcomes",
        "",
        *buyer_table(a, i),
        "",
        "## Recommendation",
        "",
        *recommendation_table(a, i),
        "",
        "## Renewals",
        "",
        *renewal_table(a),
        "",
        "## Annual plan activation break-even",
        "",
        *breakeven_lines(a),
        "",
        "## Sensitivity",
        "",
        *sensitivity_table(a),
        "",
    ]
    return "\n".join(sections)


def write(a: ax.Assumptions | None = None, i: bx.InterviewSet | None = None) -> None:
    """Rewrite the report and the README results block."""
    a = a or ax.load()
    i = i or bx.load()
    REPORT.write_text(full_report(a, i), encoding="utf-8")
    readme = README.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pattern.search(readme):
        raise RuntimeError("README is missing the results markers")
    README.write_text(pattern.sub(f"{START}\n{results_block(a, i)}\n{END}", readme), encoding="utf-8")


if __name__ == "__main__":
    write()
    print(f"Wrote {REPORT.relative_to(ROOT)} and README results")
