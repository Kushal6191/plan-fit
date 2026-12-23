import shutil
import subprocess

import pytest
from openpyxl import load_workbook

from evaluation import report
from planfit import assumptions as ax
from planfit import economics as ex
from planfit import workbook


def test_report_is_reproducible(tmp_path, monkeypatch):
    readme = tmp_path / "README.md"
    rep = tmp_path / "report.md"
    shutil.copy(report.README, readme)
    monkeypatch.setattr(report, "README", readme)
    monkeypatch.setattr(report, "REPORT", rep)
    report.write()
    first = (readme.read_text(), rep.read_text())
    report.write()
    assert (readme.read_text(), rep.read_text()) == first


def test_committed_report_matches_model():
    a = ax.load()
    from planfit import buyers

    assert report.REPORT.read_text() == report.full_report(a, buyers.load())
    assert report.results_block(a, buyers.load()) in report.README.read_text()


def test_readme_markers_required(tmp_path, monkeypatch):
    bad = tmp_path / "README.md"
    bad.write_text("no markers here")
    monkeypatch.setattr(report, "README", bad)
    monkeypatch.setattr(report, "REPORT", tmp_path / "r.md")
    with pytest.raises(RuntimeError):
        report.write()


def test_sensitivity_direction():
    lines = report.sensitivity_table(ax.load())
    counts = {row.split("|")[1].strip(): int(row.split("|")[2]) for row in lines[2:]}
    assert counts["Inference cost -50%"] >= counts["Base case"] >= counts["Inference cost +50%"]


def test_workbook_structure(tmp_path):
    path = workbook.build(ax.load(), tmp_path / "m.xlsx")
    wb = load_workbook(path)
    assert wb.sheetnames == ["Assumptions", "Plans"]
    plans = wb["Plans"]
    assert plans.max_row == 10
    assert all(str(plans.cell(row=r, column=11).value).startswith("=") for r in range(2, 11))


def test_workbook_cohort_row_uses_cohort_terms(tmp_path):
    wb = load_workbook(workbook.build(ax.load(), tmp_path / "m.xlsx"))
    row = next(r for r in wb["Plans"].iter_rows(min_row=2) if r[1].value == "Cohort")
    assert "Assumptions!" in row[3].value and "*" in row[3].value


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")
def test_workbook_recalculates_to_python_model(tmp_path):
    a = ax.load()
    src = workbook.build(a, tmp_path / "m.xlsx")
    out = tmp_path / "recalc"
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(out), str(src)],
        check=True, capture_output=True, timeout=120,
    )
    ws = load_workbook(out / "m.xlsx", data_only=True)["Plans"]
    for band, plan, *rest in ws.iter_rows(min_row=2, values_only=True):
        e = ex.evaluate(a, plan, band)
        assert rest[1] == pytest.approx(e.revenue)
        assert rest[7] == pytest.approx(e.cost.total)
        assert rest[8] == pytest.approx(e.gross_margin)
        assert (rest[9] == "Yes") == e.meets_target


def test_target_label_follows_configured_target():
    from dataclasses import replace

    a = replace(ax.load(), margin_target=0.70)
    header = report.margin_table(a)[0]
    assert "70% target" in header and "65%" not in header


def test_breakeven_text_for_unreachable_target():
    a = ax.load().with_prices(annual_price={"Small": 20000, "Mid": 190000, "Large": 380000})
    assert any("cannot reach the target at any activation level" in line for line in report.breakeven_lines(a))


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")
def test_workbook_matches_python_at_exact_target_boundary(tmp_path):
    """Set the target to one cell's exact margin; both sides must call it a pass."""
    from dataclasses import replace

    base = ax.load()
    exact = ex.evaluate(base, "Seat", "Large").gross_margin
    a = replace(base, margin_target=exact)
    src = workbook.build(a, tmp_path / "b.xlsx")
    subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(tmp_path / "r"), str(src)],
                   check=True, capture_output=True, timeout=120)
    ws = load_workbook(tmp_path / "r" / "b.xlsx", data_only=True)["Plans"]
    for band, plan, *rest in ws.iter_rows(min_row=2, values_only=True):
        assert (rest[9] == "Yes") == ex.evaluate(a, plan, band).meets_target
