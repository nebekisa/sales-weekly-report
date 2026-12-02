import pandas as pd

from src.charts import countries_chart, daily_chart, products_chart, weekly_chart
from src.clean import clean
from src.ingest import detect_columns
from src.insights import build_insights
from src.metrics import by_country, daily, kpis, top_products, week_comparison, weekly
from src.quality import analyze

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def _row(inv="100001", code="10001", desc="A", qty="1", date="2010-02-01 09:00:00", price="2.0", cust="12345", ctry="UK"):
    return [inv, code, desc, qty, date, price, cust, ctry]


def _prep(rows):
    df = pd.DataFrame(rows, columns=COLS, dtype=str)
    m = detect_columns(df).mapping
    return clean(analyze(df, m).df, m).clean_df, m


def _all(d, m):
    w = weekly(d, m)
    return kpis(d, m), top_products(d, m), by_country(d, m), week_comparison(w), daily(d, m), w


def test_insights_report_shares_rates_and_week_change():
    d, m = _prep([
        _row(inv="100001", code="10001", desc="ALPHA", qty="3", price="10.0", ctry="UK"),
        _row(inv="100002", code="10002", desc="BETA", qty="1", price="10.0", ctry="FR", cust=None,
             date="2010-02-09 09:00:00"),
        _row(inv="C100003", code="10001", desc="ALPHA", qty="-1", price="10.0", ctry="UK",
             date="2010-02-09 09:00:00"),
    ])
    k, top, ctry, comp, dd, _ = _all(d, m)
    text = " | ".join(build_insights(k, top, ctry, comp, dd))
    assert "ALPHA" in text and "66.7% of net product sales" in text
    assert "Largest country by net sales: UK" in text
    assert "Refunds are 25.0% of gross sales" in text
    assert "50.0% of sales rows have no customer ID" in text
    assert "Highest-sales day: Mon 01 Feb 2010" in text
    assert "-66.7%" in text and "incomplete" in text


def test_insights_say_no_percentage_when_previous_week_had_no_sales():
    d, m = _prep([_row(inv="100001", code="POST", date="2010-02-02 09:00:00"),
                  _row(inv="100002", qty="1", price="50.0", date="2010-02-09 09:00:00")])
    k, top, ctry, comp, dd, _ = _all(d, m)
    text = " | ".join(build_insights(k, top, ctry, comp, dd))
    assert "no percentage" in text and "+50.00" in text


def test_insights_empty_input_gives_no_lines():
    d, m = _prep([_row()])
    e = d.iloc[0:0]
    k, top, ctry, comp, dd, _ = _all(e, m)
    assert build_insights(k, top, ctry, comp, dd) == []


def test_charts_return_figures():
    d, m = _prep([_row(inv="100001", price="5.0"), _row(inv="100002", price="7.0", date="2010-02-09 09:00:00")])
    k, top, ctry, comp, dd, w = _all(d, m)
    for fig in (weekly_chart(w), daily_chart(dd), products_chart(top), countries_chart(ctry)):
        assert len(fig.data) >= 1