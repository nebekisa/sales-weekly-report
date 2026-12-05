import io

import pandas as pd

from src.clean import clean
from src.ingest import RESERVED_COLUMNS, detect_columns, read_upload
from src.quality import analyze

CSV = (
    "Invoice,StockCode,product_name,customer_id,Quantity,InvoiceDate,Price,amount,row_type\n"
    "489434,85048,Original Name,12345,2,2010-02-01 10:00:00,3.00,999,keepme\n"
    "489435,85048,Original Name,12346,1,2010-02-01 11:00:00,3.00,3,keepme2\n"
)


def _run(text):
    r = read_upload(io.BytesIO(text.encode()), "t.csv")
    m = detect_columns(r.df)
    q = analyze(r.df, m.mapping)
    return r, m, q, clean(q.df, m.mapping)


def test_uploaded_columns_with_reserved_names_are_kept_and_renamed():
    r, m, q, c = _run(CSV)
    assert m.ok
    assert any("renamed" in n for n in r.notes)
    for col in ("product_name", "customer_id", "amount", "row_type"):
        assert f"{col} (uploaded)" in c.clean_df.columns
    assert list(c.clean_df["product_name (uploaded)"]) == ["Original Name", "Original Name"]
    assert list(c.clean_df["amount (uploaded)"]) == ["999", "3"]
    assert list(c.clean_df["row_type (uploaded)"]) == ["keepme", "keepme2"]


def test_analysis_columns_are_ours_and_total_mismatch_now_fires():
    r, m, q, c = _run(CSV)
    assert list(c.clean_df["amount"]) == [6.0, 3.0]
    assert set(c.clean_df["row_type"]) == {"sale"}
    mismatch = [f for f in q.findings if f.check == "total_mismatch"]
    assert mismatch and mismatch[0].count == 1


def test_pipeline_only_adds_reserved_column_names():
    text = ("Invoice,StockCode,Description,Quantity,InvoiceDate,Price\n"
            "489434,85048,A,2,2010-02-01 10:00:00,3.00\n"
            "489434,85048,A,2,2010-02-01 10:00:00,3.00\n"
            "489435,85049,B,x,2010-02-01 11:00:00,3.00\n")
    r = read_upload(io.BytesIO(text.encode()), "t.csv")
    m = detect_columns(r.df)
    c = clean(analyze(r.df, m.mapping).df, m.mapping, exclude_duplicates=True)
    original = set(r.df.columns)
    assert len(c.excluded_df) > 0
    assert set(c.clean_df.columns) - original <= RESERVED_COLUMNS
    assert set(c.excluded_df.columns) - original <= RESERVED_COLUMNS