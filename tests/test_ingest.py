import io

import pandas as pd
import pytest

from src.ingest import IngestError, detect_columns, read_upload


def _csv(text: str, name: str = "t.csv"):
    return read_upload(io.BytesIO(text.encode("utf-8")), name)


def test_reads_everything_as_text_and_keeps_leading_zeros():
    r = _csv("Invoice,StockCode\n489434,00123\n")
    assert r.df.loc[0, "StockCode"] == "00123"


def test_na_string_is_not_turned_into_missing():
    r = _csv("Invoice,Description\n1,NA\n2,\n")
    assert r.df.loc[0, "Description"] == "NA"
    assert pd.isna(r.df.loc[1, "Description"])


def test_semicolon_delimiter_detected():
    r = _csv("Invoice;Qty\n1;5\n2;6\n")
    assert list(r.df.columns) == ["Invoice", "Qty"]
    assert len(r.df) == 2


def test_blank_rows_are_counted_not_silent():
    r = _csv("Invoice,Qty\n1,2\n,\n3,4\n")
    assert len(r.df) == 2
    assert any("blank" in n for n in r.notes)


def test_empty_file_and_wrong_type_give_friendly_errors():
    with pytest.raises(IngestError):
        read_upload(io.BytesIO(b""), "x.csv")
    with pytest.raises(IngestError):
        read_upload(io.BytesIO(b"abc"), "x.txt")
    with pytest.raises(IngestError):
        read_upload(io.BytesIO(b"abc"), "x.xls")


def test_headers_only_file_is_rejected():
    with pytest.raises(IngestError):
        _csv("Invoice,Qty\n")


def test_excel_sheets_with_same_columns_are_combined():
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame({"Invoice": ["1", "2"], "Qty": ["5", "6"]}).to_excel(w, sheet_name="A", index=False)
        pd.DataFrame({"Invoice": ["3"], "Qty": ["7"]}).to_excel(w, sheet_name="B", index=False)
    buf.seek(0)
    r = read_upload(buf, "t.xlsx")
    assert len(r.df) == 3


def test_detects_column_name_variations():
    df = pd.DataFrame(columns=["Order ID", "SKU", "Qty", "Order Date", "Unit Price", "Customer ID"])
    m = detect_columns(df)
    assert m.ok
    assert m.mapping["invoice"] == "Order ID"
    assert m.mapping["price"] == "Unit Price"
    assert m.mapping["customer"] == "Customer ID"


def test_missing_required_column_is_reported():
    m = detect_columns(pd.DataFrame(columns=["Invoice", "StockCode", "Quantity", "Price"]))
    assert not m.ok
    assert m.missing_required == ["date"]


def test_ambiguous_columns_are_flagged_not_guessed():
    m = detect_columns(pd.DataFrame(columns=["Invoice", "StockCode", "Quantity", "Price", "InvoiceDate", "Date"]))
    assert "date" in m.ambiguous
    assert not m.ok
