import pandas as pd
import pytest

from src.charts import product_bars, trend_chart
from src.clean import clean
from src.ingest import detect_columns
from src.insights import comparison_sentence
from src.metrics import (auto_granularity, daily, kpi_changes, kpis, latest_full_week, lowest_sellers,
                         monthly, most_returned, previous_period, product_performance, rows_in_range)
from src.quality import analyze
from src.ui import card_html, delta_text

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def _row(inv="100001", code="10001", desc="A", qty="1", date="2010-02-01 09:00:00", price="2.0", cust="12345", ctry="UK"):
    return [inv, code, desc, qty, date, price, cust, ctry]


def _prep(rows):
    df = pd.DataFrame(rows, columns=COLS, dtype=str)
    m = detect_columns(df).mapping
    return clean(analyze(df, m).df, m).clean_df, m


PP_ROWS = [
    _row(inv="100001", code="10001", desc="ALPHA", qty="3", price="5.0"),
    _row(inv="100001", code="10002", desc="BETA", qty="1", price="20.0"),
    _row(inv="100002", code="10001", desc="ALPHA", qty="1", price="5.0"),
    _row(inv="C100003", code="10001", desc="ALPHA", qty="-1", price="5.0"),
    _row(inv="100004", code="POST", desc="POSTAGE", qty="1", price="7.0"),
]


def test_latest_full_week():
    assert latest_full_week("2010-02-01", "2010-02-14") == (pd.Timestamp("2010-02-08"), pd.Timestamp("2010-02-14"))
    assert latest_full_week("2010-02-01", "2010-02-17") == (pd.Timestamp("2010-02-08"), pd.Timestamp("2010-02-14"))
    assert latest_full_week("2010-02-03", "2010-02-09") is None


def test_rows_in_range_is_inclusive_of_the_whole_end_day():
    d, m = _prep([_row(inv="100001", date="2010-02-14 16:00:00"), _row(inv="100002", date="2010-02-15 00:00:00")])
    assert list(rows_in_range(d, "2010-02-14", "2010-02-14")["Invoice"]) == ["100001"]


def test_previous_period_same_length_and_coverage():
    d, m = _prep([_row(inv="100001", qty="1", price="10.0", date="2010-02-01 09:00:00"),
                  _row(inv="100002", qty="1", price="30.0", date="2010-02-09 09:00:00")])
    lo = d["date_parsed"].min()
    p = previous_period(d, m, "2010-02-08", "2010-02-14", lo)
    assert p["start"] == pd.Timestamp("2010-02-01") and p["end"] == pd.Timestamp("2010-02-07")
    assert p["kpis"]["gross_sales"] == pytest.approx(10.0)
    assert previous_period(d, m, "2010-02-01", "2010-02-07", lo) is None   # before the data starts
    assert previous_period(d, m, "2010-02-22", "2010-02-28", lo) is None   # previous range has no rows


def test_kpi_changes():
    cur = {"net_sales": 150.0, "orders": 3, "units_sold": 10.0, "avg_order_value": 50.0}
    prev = {"net_sales": 100.0, "orders": 0, "units_sold": -5.0, "avg_order_value": None}
    ch = kpi_changes(cur, prev)
    assert ch["net_sales"] == {"change": 50.0, "pct": 50.0}
    assert ch["orders"]["change"] == 3 and ch["orders"]["pct"] is None
    assert ch["units_sold"]["change"] == 15 and ch["units_sold"]["pct"] is None
    assert ch["avg_order_value"] == {"change": None, "pct": None}
    assert all(v is None for v in kpi_changes(cur, None).values())


def test_monthly_fills_gaps_and_reconciles():
    d, m = _prep([_row(inv="100001", qty="1", price="10.0", date="2010-01-15 09:00:00"),
                  _row(inv="100002", qty="2", price="10.0", date="2010-03-10 09:00:00")])
    mo = monthly(d, m)
    assert list(mo["month_start"]) == [pd.Timestamp(x) for x in ("2010-01-01", "2010-02-01", "2010-03-01")]
    assert list(mo["gross_sales"]) == pytest.approx([10.0, 0.0, 20.0])
    assert list(mo["orders"]) == [1, 0, 1]
    assert mo["gross_sales"].sum() == pytest.approx(kpis(d, m)["gross_sales"])
    assert monthly(d.iloc[0:0], m).empty


def test_auto_granularity():
    assert [auto_granularity(n) for n in (14, 31, 32, 120, 121)] == ["Daily", "Daily", "Weekly", "Weekly", "Monthly"]


def test_product_performance():
    d, m = _prep(PP_ROWS)
    pp = product_performance(d, m)
    assert list(pp["product_code"]) == ["10002", "10001"]          # POST excluded, ranked by net sales
    b = pp.set_index("product_code")
    assert b.loc["10001", "gross_sales"] == pytest.approx(20.0)
    assert b.loc["10001", "net_sales"] == pytest.approx(15.0)
    assert b.loc["10001", "units_sold"] == 4 and b.loc["10001", "units_returned"] == 1
    assert b.loc["10001", "orders"] == 2 and b.loc["10002", "orders"] == 1
    assert b["share_pct"].sum() == pytest.approx(100.0)
    assert b.loc["10002", "share_pct"] == pytest.approx(57.14, abs=0.01)


def test_lowest_sellers_and_most_returned():
    d, m = _prep(PP_ROWS)
    pp = product_performance(d, m)
    assert list(lowest_sellers(pp, n=1)["product_code"]) == ["10001"]
    mr = most_returned(pp)
    assert list(mr["product_code"]) == ["10001"]
    assert mr.loc[0, "return_rate_pct"] == pytest.approx(25.0)


def test_product_performance_empty():
    d, m = _prep(PP_ROWS)
    pp = product_performance(d.iloc[0:0], m)
    assert pp.empty and "share_pct" in pp.columns
    assert lowest_sellers(pp).empty and most_returned(pp).empty


def test_delta_text():
    assert delta_text(None) == ("No earlier period in the data to compare", "flat")
    assert delta_text({"change": None, "pct": None})[1] == "flat"
    assert delta_text({"change": 50.0, "pct": 12.46}) == ("▲ 12.5% vs previous period", "up")
    assert delta_text({"change": -3.0, "pct": -4.2}) == ("▼ 4.2% vs previous period", "down")
    text, tone = delta_text({"change": 3.0, "pct": None})
    assert "no % available" in text and tone == "up"
    assert delta_text({"change": 0.0, "pct": 0.0})[1] == "flat"


def test_card_shows_delta_with_safe_tone():
    h = card_html("Net sales", "10", "sub", "", "▲ 5.0% vs previous period", "up")
    assert "sw-delta sw-up" in h and "▲ 5.0%" in h
    h2 = card_html("x", "1", "", "", "d", "<bad>")
    assert "<bad>" not in h2 and "sw-flat" in h2
    assert "sw-delta" not in card_html("x", "1")


def test_comparison_sentence():
    prev = {"start": pd.Timestamp("2010-02-01"), "end": pd.Timestamp("2010-02-07")}
    up = comparison_sentence({"change": 20.0, "pct": 25.0}, prev)
    assert "25.0% higher" in up and "01 Feb to 07 Feb 2010" in up
    assert "10.0% lower" in comparison_sentence({"change": -5.0, "pct": -10.0}, prev)
    assert "no percentage" in comparison_sentence({"change": 5.0, "pct": None}, prev)
    assert comparison_sentence(None, prev) is None
    assert comparison_sentence({"change": 1.0, "pct": 1.0}, None) is None


def test_new_charts_return_figures():
    d, m = _prep([_row(inv="100001", price="5.0"), _row(inv="100002", price="7.0", date="2010-02-09 09:00:00")])
    dd = daily(d, m)
    for metric in ("net_sales", "orders", "units_sold"):
        assert len(trend_chart(dd, "date", metric, metric, "Daily").data) >= 1
    assert len(product_bars(product_performance(d, m), "net_sales", "Net sales").data) == 1