"""Export the pricing model as an Excel workbook with live formulas.

Finance and sales teams work in spreadsheets, so the model ships as a
workbook whose margin cells are formulas over an Assumptions sheet. Changing
a price or cost in Excel recalculates every plan without running Python.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from planfit.assumptions import PLAN_NAMES, Assumptions

BOLD = Font(bold=True)
INPUT = PatternFill("solid", fgColor="FFF2CC")
HEADERS = [
    "Band", "Plan", "Active learner-months", "Revenue", "Variable cost", "Platform",
    "Support", "Customer success", "Onboarding", "Total cost", "Gross margin", "Meets target",
]


def _assumption_cells(ws, a: Assumptions) -> dict[str, str]:
    """Write scalar inputs and return a name -> absolute cell reference map."""
    rows: list[tuple[str, str, float]] = [
        ("inference", "Inference per active learner-month", a.costs.inference_per_active_learner_month),
        ("hosting", "Hosting per active learner-month", a.costs.hosting_per_active_learner_month),
        ("platform", "Platform fixed per account-year", a.costs.platform_fixed_per_account_year),
        ("support_rate", "Support hourly rate", a.costs.support_hourly_rate),
        ("csm_salary", "Customer success loaded salary", a.costs.csm_loaded_salary),
        ("amort_years", "Onboarding amortization years", a.costs.onboarding_amortization_years),
        ("seat_price", "Seat price per active learner-month", a.seat_price),
        ("cohort_price", "Cohort price per cohort-term", a.cohort.price_per_cohort_term),
        ("cohort_size", "Learners per cohort", a.cohort.cohort_size),
        ("terms", "Terms per year", a.cohort.terms_per_year),
        ("cohort_activation", "Cohort activation rate", a.cohort.cohort_activation_rate),
        ("months_per_term", "Active months per term", a.cohort.active_months_per_term),
        ("target", "Gross margin target", a.margin_target),
    ]
    ws.append(["Input", "Value"])
    ws["A1"].font = ws["B1"].font = BOLD
    refs: dict[str, str] = {}
    for key, label, value in rows:
        ws.append([label, value])
        cell = ws.cell(row=ws.max_row, column=2)
        cell.fill = INPUT
        refs[key] = f"Assumptions!$B${ws.max_row}"
    return refs


def _band_cells(ws, a: Assumptions) -> dict[str, dict[str, str]]:
    """Write per-band inputs below the scalars and return references by band."""
    start = ws.max_row + 2
    cols = ["Band", "Enrolled", "Activation", "Active months", "Cohorts", "Onboarding cost",
            "Support hours", "CSM FTE", "Annual price"]
    for j, name in enumerate(cols, start=1):
        ws.cell(row=start, column=j, value=name).font = BOLD
    refs: dict[str, dict[str, str]] = {}
    for i, band in enumerate(a.bands.values(), start=1):
        r = start + i
        tier = a.tiers[band.tier]
        values = [band.name, band.enrolled, band.activation_rate, band.active_months, band.cohorts,
                  band.onboarding_cost, tier.support_hours_year, tier.csm_fte, a.annual_price[band.name]]
        for j, v in enumerate(values, start=1):
            c = ws.cell(row=r, column=j, value=v)
            if j > 1:
                c.fill = INPUT
        keys = ["enrolled", "activation", "months", "cohorts", "onboarding", "hours", "fte", "annual"]
        refs[band.name] = {k: f"Assumptions!${get_column_letter(j)}${r}" for j, k in enumerate(keys, start=2)}
    return refs


def _row_formulas(plan: str, s: dict[str, str], b: dict[str, str], row: int) -> list[str]:
    """Formulas for one plan/band row; mirrors ``planfit.economics`` exactly."""
    if plan == "Cohort":
        months = f"={b['cohorts']}*{s['cohort_size']}*{s['cohort_activation']}*{s['months_per_term']}*{s['terms']}"
        rev = f"={s['cohort_price']}*{b['cohorts']}*{s['terms']}"
    else:
        months = f"={b['enrolled']}*{b['activation']}*{b['months']}"
        rev = f"={s['seat_price']}*C{row}" if plan == "Seat" else f"={b['annual']}"
    return [
        months,
        rev,
        f"=C{row}*({s['inference']}+{s['hosting']})",
        f"={s['platform']}",
        f"={b['hours']}*{s['support_rate']}",
        f"={b['fte']}*{s['csm_salary']}",
        f"={b['onboarding']}/{s['amort_years']}",
        f"=SUM(E{row}:I{row})",
        f"=(D{row}-J{row})/D{row}",
        f'=IF(K{row}>={s["target"]}-0.000000001,"Yes","No")',
    ]


def build(a: Assumptions, path: Path | str) -> Path:
    """Write the workbook and return its path."""
    wb = Workbook()
    inputs = wb.active
    inputs.title = "Assumptions"
    scalars = _assumption_cells(inputs, a)
    bands = _band_cells(inputs, a)
    inputs.column_dimensions["A"].width = 38

    model = wb.create_sheet("Plans")
    model.append(HEADERS)
    for cell in model[1]:
        cell.font = BOLD
    for band in a.bands:
        for plan in PLAN_NAMES:
            row = model.max_row + 1
            model.append([band, plan, *_row_formulas(plan, scalars, bands[band], row)])
            model.cell(row=row, column=11).number_format = "0.0%"
    for j in range(1, len(HEADERS) + 1):
        model.column_dimensions[get_column_letter(j)].width = 16

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out
