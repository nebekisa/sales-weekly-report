import numpy as np
import pandas as pd
import pytest

from src.clean import clean
from src.ingest import detect_columns
from src.quality import analyze

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def _row(inv="100001", code="10001", desc="A", qty="1", date="2010-02-01 09:00:00", price="2.0", cust="12345", ctry="UK"):
    return [inv, code, desc, qty, date, price, cust, ctry]


def _prep(rows):
    df = pd.DataFrame(rows, columns=COLS, dtype=str)
    m = detect_columns(df).mapping
    return analyze(df, m).df, m


def test_duplicates_are_kept_by_default_but_impact_is_reported():
    q, m = _prep([_row(), _row(), _row(inv="100009", qty="2", price="3.0")])
    r = clean(q, m)
    assert len(r.clean_df) == 3
    assert r.excluded_df.empty
    assert r.summary["duplicates_excluded"] is False
    assert r.summary["duplicate_impact"]["rows"] == 1
    assert r.summary["duplicate_impact"]["gross_sales_impact"] == pytest.approx(2.0)


def test_duplicate_exclusion_records_reason_rows_and_revenue_impact():
    q, m = _prep([_row(), _row(), _row(inv="100009", qty="2", price="3.0")])
    r = clean(q, m, exclude_duplicates=True)
    assert list(r.excluded_df.index) == [1]          # only the repeat; first copy kept
    assert list(r.clean_df.index) == [0, 2]
    assert set(r.excluded_df["exclusion_reason"]) == {"exact_duplicate"}
    a = r.audit.set_index("reason")
    assert bool(a.loc["exact_duplicate", "applied"]) is True
    assert a.loc["exact_duplicate", "rows"] == 1
    assert a.loc["exact_duplicate", "gross_sales_impact"] == pytest.approx(2.0)


@pytest.mark.parametrize("flag", [False, True])
def test_invariant_rows_before_equals_kept_plus_excluded(flag):
    q, m = _prep([_row(), _row(), _row(code="POST", inv="100002"),
                  _row(qty="abc", inv="100003"), _row(inv="100004")])
    r = clean(q, m, exclude_duplicates=flag)
    s = r.summary
    assert s["rows_before"] == s["rows_kept"] + s["rows_excluded"] == len(q)
    assert set(r.clean_df.index).isdisjoint(r.excluded_df.index)
    assert set(r.clean_df.index) | set(r.excluded_df.index) == set(q.index)


def test_unparseable_rows_are_excluded_with_reason_and_original_text_kept():
    q, m = _prep([_row(qty="abc"), _row(date="not a date", inv="100002"), _row(inv="100003")])
    r = clean(q, m)
    assert list(r.excluded_df.index) == [0, 1]
    assert set(r.excluded_df["exclusion_reason"]) == {"unparseable_value"}
    assert r.excluded_df.loc[0, "Quantity"] == "abc"
    assert len(r.clean_df) == 1


def test_input_and_original_columns_are_unchanged():
    q, m = _prep([_row(), _row(), _row(inv="100002", cust="13085.0", desc=" x  y ")])
    snapshot = q.copy()
    r = clean(q, m, exclude_duplicates=True)
    pd.testing.assert_frame_equal(q, snapshot)
    pd.testing.assert_frame_equal(r.clean_df[COLS], q.loc[r.clean_df.index, COLS])


def test_customer_id_is_tidied_and_missing_is_not_invented():
    q, m = _prep([_row(cust="13085.0"), _row(inv="100002", cust=None), _row(inv="100003", cust="  12345  ")])
    r = clean(q, m)
    ids = r.clean_df["customer_id"]
    assert ids.iloc[0] == "13085"
    assert pd.isna(ids.iloc[1])
    assert ids.iloc[2] == "12345"
    assert r.clean_df["Customer ID"].iloc[0] == "13085.0"   # original preserved
    assert r.changes.set_index("change")["rows"]["customer_id_suffix_removed"] == 1


def test_product_name_uses_most_frequent_description_and_keeps_original():
    q, m = _prep([
        _row(inv="100001", desc="BLUE MUG"),
        _row(inv="100002", desc="BLUE MUG"),
        _row(inv="100003", desc="blue  mug"),
        _row(inv="100004", desc=None),
        _row(inv="100005", code="20002", desc=None),
    ])
    r = clean(q, m)
    names = r.clean_df["product_name"]
    assert list(names.iloc[:4]) == ["BLUE MUG"] * 4
    assert pd.isna(names.iloc[4])                              # no description anywhere: not invented
    assert r.clean_df["Description"].iloc[2] == "blue  mug"    # original untouched
    assert pd.isna(r.clean_df["Description"].iloc[3])
    ch = r.changes.set_index("change")["rows"]
    assert ch["product_name_standardized"] == 1
    assert ch["product_name_filled_from_code"] == 1
    assert ch["description_whitespace_tidied"] == 1


def test_before_after_gross_sales_change_matches_duplicate_impact():
    q, m = _prep([_row(), _row(), _row(inv="100009", qty="2", price="3.0")])
    off = clean(q, m).before_after
    on = clean(q, m, exclude_duplicates=True).before_after
    assert off.loc["Gross sales", "Before"] == pytest.approx(10.0)
    assert off.loc["Gross sales", "Change"] == pytest.approx(0.0)
    assert on.loc["Gross sales", "After"] == pytest.approx(8.0)
    assert on.loc["Gross sales", "Change"] == pytest.approx(-2.0)


def test_non_product_rows_are_kept_and_labelled():
    q, m = _prep([_row(code="POST", inv="100001"), _row(code="D", inv="100002", qty="-1"), _row(inv="100003")])
    r = clean(q, m)
    assert list(r.clean_df["row_type"]) == ["shipping", "discount", "sale"]


def test_works_without_description_column():
    df = pd.DataFrame([_row()], columns=COLS, dtype=str).drop(columns=["Description"])
    m = detect_columns(df).mapping
    r = clean(analyze(df, m).df, m)
    assert len(r.clean_df) == 1
    assert r.clean_df["product_name"].isna().all()
