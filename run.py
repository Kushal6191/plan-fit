"""One command: rebuild the report, README results and the Excel model."""

from __future__ import annotations

from evaluation import report
from planfit import assumptions, workbook


def main() -> None:
    a = assumptions.load()
    report.write(a)
    path = workbook.build(a, report.ROOT / "outputs" / "plan_fit_model.xlsx")
    print("Report: evaluation/report.md")
    print(f"Workbook: {path.relative_to(report.ROOT)}")
    print("Dashboard: python -m streamlit run app/dashboard.py")


if __name__ == "__main__":
    main()
