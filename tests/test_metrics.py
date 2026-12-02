import pandas as pd
import pytest

from src.clean import clean
from src.ingest import detect_columns
from src.metrics import by_country, daily, kpis, top_products, week_comparison, weekly
from src.quality import analyze

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def _row(inv="100001", code="10001", desc="A", qty="1", date="2010-02-01 09:00:00", price="2.0", cust="12345", ctry="UK"):
    return [inv, code, desc, qty, date, price, cust, ctry]


def _prep(rows, drop=()):
    df = pd.DataFrame(rows, columns=COLS, dtype=str).drop(columns=list(drop))
    m = detect_columns(df).mapping
    return clean(analyze(df, m).df, m).clean_df, m


def test_kpis_follow_the_rules():
    d, m = _prep([
        _row(inv="100001", code="10001", qty="2", price="5.0"),                # sale 10
        _row(inv="100001", code="10002", qty="1", price="3.0"),                # sale 3
        _row(inv="100002", code="10001", qty="4", price="5.0", cust=None),     # sale 20, unknown customer
        _row(inv="C100003", code="10001", qty="-1", price="5.0"),              # refund 5
        _row(inv="100004", code="D", qty="-1", price="2.0"),                   # discount 2
        _row(inv="100005", code="POST", qty="1", price="7.0"),                 # shipping 7
        _row(inv="100006", code="AMAZONFEE", qty="-1", price="10.0"),          # fee -10
        _row(inv="100007", code="10003", qty="-3", price="0"),                 # stock adjustment
    ])
    k = kpis(d, m)
    assert k["gross_sales"] == pytest.approx(33.0)
    assert k["refunds"] == pytest.approx(5.0)
    assert k["discounts"] == pytest.approx(2.0)
    assert k["net_sales"] == pytest.approx(26.0)
    assert k["orders"] == 2
    assert k["avg_order_value"] == pytest.approx(16.5)
    assert k["units_sold"] == pytest.approx(7)
    assert k["units_returned"] == pytest.approx(1)
    assert k["customers_known"] == 1
    assert k["sale_rows_without_customer_pct"] == pytest.approx(33.33, abs=0.01)
    assert k["non_product_totals"]["shipping"] == pytest.approx(7.0)
    assert k["non_product_totals"]["fee"] == pytest.approx(-10.0)


def test_orders_are_distinct_invoices_with_a_sale():
    d, m = _prep([_row(inv="100001", code=str(10000 + i), qty="1", price="10.0") for i in range(3)]
                 + [_row(inv="C100002", qty="-1", price="10.0")])
    k = kpis(d, m)
    assert k["orders"] == 1
    assert k["avg_order_value"] == pytest.approx(30.0)


def test_no_sales_and_empty_input_are_handled():
    d, m = _prep([_row(code="POST")])
    k = kpis(d, m)
    assert k["gross_sales"] == 0 and k["orders"] == 0 and k["avg_order_value"] is None
    e = d.iloc[0:0]
    assert kpis(e, m)["orders"] == 0
    assert kpis(e, m)["date_min"] is None
    assert weekly(e, m).empty and daily(e, m).empty
    assert top_products(e, m).empty and by_country(e, m).empty


def test_weekly_uses_monday_to_sunday_and_fills_gaps():
    d, m = _prep([
        _row(inv="100001", date="2010-02-01 09:00:00", qty="1", price="10.0"),   # Monday
        _row(inv="100002", date="2010-02-07 23:00:00", qty="1", price="20.0"),   # Sunday night
        _row(inv="100003", date="2010-02-08 00:30:00", qty="1", price="40.0"),   # next Monday
        _row(inv="100004", date="2010-02-22 10:00:00", qty="1", price="5.0"),    # two weeks later
    ])
    w = weekly(d, m)
    assert w["week_start"].tolist() == [pd.Timestamp(x) for x in ("2010-02-01", "2010-02-08", "2010-02-15", "2010-02-22")]
    assert list(w["gross_sales"]) == pytest.approx([30.0, 40.0, 0.0, 5.0])
    assert list(w["orders"]) == [2, 1, 0, 1]


def test_refund_is_counted_in_the_cancellation_week():
    d, m = _prep([
        _row(inv="100001", date="2010-02-01 09:00:00", qty="2", price="10.0"),
        _row(inv="C100002", date="2010-02-09 09:00:00", qty="-1", price="10.0"),
    ])
    w = weekly(d, m)
    assert list(w["gross_sales"]) == pytest.approx([20.0, 0.0])
    assert list(w["refunds"]) == pytest.approx([0.0, 10.0])
    assert list(w["net_sales"]) == pytest.approx([20.0, -10.0])


def test_complete_week_flag():
    d, m = _prep([_row(inv="100001", date="2010-02-03 09:00:00"), _row(inv="100002", date="2010-02-14 09:00:00")])
    assert list(weekly(d, m)["complete_week"]) == [False, True]
    d, m = _prep([_row(inv="100001", date="2010-02-01 09:00:00"), _row(inv="100002", date="2010-02-14 09:00:00")])
    assert list(weekly(d, m)["complete_week"]) == [True, True]


def test_weekly_and_daily_totals_reconcile_with_kpis():
    d, m = _prep([
        _row(inv="100001", date="2010-02-01 09:00:00", qty="3", price="4.0"),
        _row(inv="100002", date="2010-02-09 09:00:00", qty="2", price="7.5"),
        _row(inv="C100003", date="2010-02-10 09:00:00", qty="-1", price="7.5"),
        _row(inv="100004", date="2010-02-11 09:00:00", code="D", qty="-1", price="3.0"),
        _row(inv="100005", date="2010-02-12 09:00:00", qty="5", price="1.0"),
    ])
    k, w, dd = kpis(d, m), weekly(d, m), daily(d, m)
    for col in ("gross_sales", "refunds", "discounts", "net_sales", "units_sold"):
        assert w[col].sum() == pytest.approx(k[col] if col in k else 0)
        assert dd[col].sum() == pytest.approx(k[col] if col in k else 0)
    assert w["orders"].sum() == k["orders"]


def test_top_products_rank_by_net_and_exclude_non_products():
    d, m = _prep([
        _row(inv="100001", code="10001", desc="ALPHA", qty="3", price="5.0"),
        _row(inv="100002", code="10002", desc="BETA", qty="1", price="20.0"),
        _row(inv="C100003", code="10001", desc="ALPHA", qty="-1", price="5.0"),
        _row(inv="100004", code="POST", desc="POSTAGE", qty="1", price="7.0"),
    ])
    t = top_products(d, m)
    assert list(t["product_code"]) == ["10002", "10001"]
    assert list(t["product_name"]) == ["BETA", "ALPHA"]
    assert list(t["net_sales"]) == pytest.approx([20.0, 10.0])
    alpha = t.set_index("product_code").loc["10001"]
    assert alpha["units_sold"] == 3 and alpha["units_returned"] == 1
    assert len(top_products(d, m, n=1)) == 1


def test_by_country_and_missing_country_column():
    rows = [
        _row(inv="100001", qty="1", price="10.0", ctry="UK"),
        _row(inv="100002", qty="1", price="30.0", ctry="FR"),
        _row(inv="C100003", qty="-1", price="5.0", ctry="FR"),
    ]
    d, m = _prep(rows)
    c = by_country(d, m)
    assert list(c["country"]) == ["FR", "UK"]
    assert list(c["net_sales"]) == pytest.approx([25.0, 10.0])
    d2, m2 = _prep(rows, drop=["Country"])
    assert by_country(d2, m2) is None


def test_week_comparison_changes_and_percentages():
    d, m = _prep([
        _row(inv="100001", date="2010-02-02 09:00:00", qty="10", price="10.0"),
        _row(inv="100002", date="2010-02-09 09:00:00", qty="15", price="10.0"),
        _row(inv="100003", date="2010-02-10 09:00:00", qty="5", price="10.0"),
    ])
    c = week_comparison(weekly(d, m))
    assert c["current_week"] == pd.Timestamp("2010-02-08")
    t = c["table"].set_index("metric")
    assert t.loc["gross_sales", "change"] == pytest.approx(100.0)
    assert t.loc["gross_sales", "pct_change"] == pytest.approx(100.0)
    assert t.loc["orders", "change"] == pytest.approx(1.0)
    assert t.loc["avg_order_value", "change"] == pytest.approx(0.0)
    assert t.loc["units_sold", "pct_change"] == pytest.approx(100.0)


def test_week_comparison_edge_cases():
    d, m = _prep([_row(inv="100001", code="POST", date="2010-02-02 09:00:00"),
                  _row(inv="100002", date="2010-02-09 09:00:00", qty="1", price="50.0")])
    t = week_comparison(weekly(d, m))["table"].set_index("metric")
    assert t.loc["gross_sales", "change"] == pytest.approx(50.0)
    assert pd.isna(t.loc["gross_sales", "pct_change"])        # previous week was 0: no percentage
    assert pd.isna(t.loc["avg_order_value", "change"])        # previous week had no orders
    d1, m1 = _prep([_row()])
    assert week_comparison(weekly(d1, m1)) is None            # only one week


def test_metrics_do_not_modify_input():
    d, m = _prep([_row(inv="100001"), _row(inv="C100002", qty="-1"), _row(inv="100003", code="POST")])
    snap = d.copy()
    kpis(d, m); weekly(d, m); daily(d, m); top_products(d, m); by_country(d, m)
    pd.testing.assert_frame_equal(d, snap)
