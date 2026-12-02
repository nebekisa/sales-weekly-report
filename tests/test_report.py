import io

import openpyxl
import pandas as pd
import pytest

import src.report as report
from src.clean import clean
from src.ingest import detect_columns
from src.metrics import kpis, weekly
from src.quality import analyze
from src.report import build_excel, csv_bytes, recommendations

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def _row(inv="100001", code="10001", desc="A", qty="1", date="2010-02-01 09:00:00", price="2.0", cust="12345", ctry="UK"):
    return [inv, code, desc, qty, date, price, cust, ctry]


def _make(rows, dup=False):
    df = pd.DataFrame(rows, columns=COLS, dtype=str)
    m = detect_columns(df).mapping
    q = analyze(df, m)
    c = clean(q.df, m, exclude_duplicates=dup)
    return c.clean_df, m, q, c


def _xlsx(rows, dup=False, filters="Dates: all. Countries: all."):
    view, m, q, c = _make(rows, dup)
    data = build_excel(view, m, q, c, source_label="Test data", filters_text=filters)
    return openpyxl.load_workbook(io.BytesIO(data)), view, m, q, c


def _cells(ws):
    return [v for row in ws.iter_rows(values_only=True) for v in row if v is not None]


def test_workbook_has_expected_sheets():
    wb, *_ = _xlsx([_row(), _row(inv="100002", date="2010-02-09 09:00:00")])
    assert wb.sheetnames == ["Summary", "Charts", "Weekly", "Daily", "Top products", "Countries",
                             "Week comparison", "Data quality", "Cleaning log", "Cleaned data", "Excluded rows"]


def test_summary_matches_kpis_and_states_filters_and_source():
    rows = [_row(inv="100001", qty="2", price="5.0"), _row(inv="100002", qty="1", price="3.0"),
            _row(inv="C100003", qty="-1", price="5.0")]
    wb, view, m, *_ = _xlsx(rows, filters="Dates: 2010-02-01 to 2010-02-07. Countries: all.")
    ws = wb["Summary"]
    vals = {r[0]: r[1] for r in ws.iter_rows(values_only=True) if r[0]}
    k = kpis(view, m)
    assert vals["Gross sales"] == pytest.approx(k["gross_sales"])
    assert vals["Gross sales"] == pytest.approx(13.0)
    assert vals["Net sales"] == pytest.approx(8.0)
    assert vals["Orders"] == 2
    text = " ".join(str(v) for v in _cells(ws))
    assert "Test data" in text and "Dates: 2010-02-01 to 2010-02-07" in text


def test_cleaned_and_excluded_sheets_keep_every_row_and_original_text():
    rows = [_row(), _row(), _row(inv="100002", qty="abc"), _row(inv="100003", desc=" x ")]
    wb, view, m, q, c = _xlsx(rows, dup=True)
    clean_rows = list(wb["Cleaned data"].iter_rows(values_only=True))
    exc_rows = list(wb["Excluded rows"].iter_rows(values_only=True))
    assert len(clean_rows) - 1 == len(c.clean_df) == 2
    assert len(exc_rows) - 1 == len(c.excluded_df) == 2
    assert len(clean_rows) - 1 + len(exc_rows) - 1 == len(q.df)
    header = list(clean_rows[0])
    assert "Description" in header and "row_type" in header and "qty_num" not in header
    di = header.index("Description")
    assert [r[di] for r in clean_rows[1:]] == list(c.clean_df["Description"])
    assert "exclusion_reason" in list(exc_rows[0])


def test_text_starting_with_equals_is_stored_as_text_not_formula():
    wb, *_ = _xlsx([_row(desc="=1+1"), _row(inv="100002", desc="@SUM(A1)")])
    found = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith(("=", "@")):
                    assert cell.data_type != "f"
                    found += 1
    assert found >= 2


def test_report_builds_without_sales_and_without_chart_data():
    wb, *_ = _xlsx([_row(code="POST")])
    vals = {r[0]: r[1] for r in wb["Summary"].iter_rows(values_only=True) if r[0]}
    assert vals["Gross sales"] == 0
    assert vals["Average order value"] == "n/a"
    assert wb["Top products"].max_row == 1


def test_row_cap_is_applied_and_explained(monkeypatch):
    monkeypatch.setattr(report, "MAX_SHEET_ROWS", 3)
    wb, *_ = _xlsx([_row(inv=str(100001 + i)) for i in range(5)])
    assert wb["Cleaned data"].max_row == 4
    text = " ".join(str(v) for v in _cells(wb["Summary"]))
    assert "first 3 of 5" in text


def test_csv_bytes_neutralises_formulas_but_keeps_numbers():
    df = pd.DataFrame({"t": ["=cmd", "@x", "-5", "+1.5", "-abc", "normal"], "n": [1, 2, 3, 4, 5, 6]})
    lines = csv_bytes(df).decode("utf-8-sig").strip().splitlines()
    assert lines[1].startswith("'=cmd") and lines[2].startswith("'@x")
    assert lines[3].startswith("-5,") and lines[4].startswith("+1.5,")
    assert lines[5].startswith("'-abc") and lines[6].startswith("normal,")


def test_recommendations_are_tied_to_findings():
    rows = [_row(), _row(), _row(inv="100002", cust=None), _row(inv="100003", price="0")]
    view, m, q, c = _make(rows)
    recs = " | ".join(recommendations(kpis(view, m), q, c, weekly(view, m)))
    assert "exact duplicate" in recs
    assert "customer ID" in recs
    assert "fit no rule clearly" in recs
    clean_rows = [_row(inv=str(100001 + i), date=f"2010-02-0{i + 1} 09:00:00") for i in range(7)]
    cv, cm, cq, cc = _make(clean_rows)
    assert recommendations(kpis(cv, cm), cq, cc, weekly(cv, cm)) == []


def test_building_report_does_not_modify_inputs():
    view, m, q, c = _make([_row(), _row(inv="C100002", qty="-1"), _row(inv="100003", code="POST")])
    snap_view, snap_clean = view.copy(), c.clean_df.copy()
    build_excel(view, m, q, c, source_label="x", filters_text="y")
    pd.testing.assert_frame_equal(view, snap_view)
    pd.testing.assert_frame_equal(c.clean_df, snap_clean)