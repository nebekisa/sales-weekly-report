import pandas as pd

from src.ingest import detect_columns
from src.quality import analyze

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def _run(rows):
    df = pd.DataFrame(rows, columns=COLS, dtype=str)
    m = detect_columns(df).mapping
    return analyze(df, m)


def _row(inv="100001", code="10001", desc="A", qty="1", date="2010-02-01 09:00:00", price="2.0", cust="12345", ctry="UK"):
    return [inv, code, desc, qty, date, price, cust, ctry]


def _types(res):
    return list(res.df["row_type"])


def test_basic_classification():
    res = _run([
        _row(),                                   # sale
        _row(inv="C100002", qty="-1"),            # cancellation
        _row(code="POST"),                        # shipping
        _row(code="d"),                           # discount (case-insensitive)
        _row(code="AMAZONFEE"),                   # fee
        _row(code="M"),                           # manual
        _row(code="TEST002"),                     # test
        _row(inv="A500001", code="B", price="-5"),  # adjustment
        _row(qty="-5", price="0"),                # stock adjustment
        _row(price="0"),                          # zero price sale -> review
    ])
    assert _types(res) == ["sale", "cancellation", "shipping", "discount", "fee",
                           "manual", "test", "adjustment", "stock_adjustment", "needs_review"]


def test_gift_and_dcgs_codes_are_products():
    res = _run([_row(code="gift_0001_20"), _row(code="DCGS0076")])
    assert _types(res) == ["sale", "sale"]


def test_cancellation_with_positive_quantity_needs_review():
    res = _run([_row(inv="C100003", qty="5")])
    assert _types(res) == ["needs_review"]


def test_unparseable_values_are_flagged_not_dropped():
    res = _run([_row(qty="abc"), _row(price=None), _row(date="not a date")])
    assert len(res.df) == 3
    checks = {f.check for f in res.findings}
    assert {"unparseable_quantity", "unparseable_price", "invalid_date"} <= checks
    assert res.df["row_type"].iloc[0] == "needs_review"


def test_duplicates_flag_only_repeats():
    res = _run([_row(), _row(), _row(inv="100009")])
    assert list(res.df["is_duplicate"]) == [False, True, False]


def test_original_columns_are_unchanged():
    rows = [_row(qty=" 5 "), _row(code="00123")]
    df = pd.DataFrame(rows, columns=COLS, dtype=str)
    res = analyze(df, detect_columns(df).mapping)
    assert list(res.df["Quantity"]) == list(df["Quantity"])
    assert list(res.df["StockCode"]) == ["10001", "00123"]


def test_amount_is_quantity_times_price():
    res = _run([_row(qty="3", price="2.5")])
    assert res.df["amount"].iloc[0] == 7.5


def test_missing_customer_is_info_and_rows_kept():
    res = _run([_row(cust=None), _row(inv="100010")])
    f = {x.check: x for x in res.findings}
    assert f["missing_customer"].count == 1
    assert f["missing_customer"].severity == "info"


def test_suspicious_values_flagged_not_removed():
    rows = [_row(inv=str(100000 + i), qty="2") for i in range(200)]
    rows.append(_row(inv="100500", qty="5000"))
    res = _run(rows)
    assert len(res.df) == 201
    assert bool(res.df["is_suspicious"].iloc[-1]) is True
    assert res.df["is_suspicious"].sum() >= 1


def test_total_column_checked_not_trusted():
    df = pd.DataFrame([_row(qty="2", price="3.0") + ["99.0"]], columns=COLS + ["Total"], dtype=str)
    res = analyze(df, detect_columns(df).mapping)
    assert any(f.check == "total_mismatch" for f in res.findings)


def test_no_findings_on_clean_data():
    res = _run([_row(inv=str(100000 + i)) for i in range(5)])
    assert [f for f in res.findings if f.severity in ("warning", "error")] == []
