import pandas as pd

from src.clean import clean
from src.ingest import detect_columns
from src.insights import quality_overview, weekly_summary
from src.metrics import daily, kpis, product_performance
from src.quality import analyze
from src.report import audit_log_df, csv_bytes
from src.ui import summary_card_html

COLS = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]


def _row(inv="100001", code="10001", desc="A", qty="1", date="2010-02-01 09:00:00", price="2.0", cust="12345", ctry="UK"):
    return [inv, code, desc, qty, date, price, cust, ctry]


def _full(rows, dup=False):
    df = pd.DataFrame(rows, columns=COLS, dtype=str)
    m = detect_columns(df).mapping
    q = analyze(df, m)
    return q, clean(q.df, m, exclude_duplicates=dup), m


def money(v):
    return "n/a" if v is None or pd.isna(v) else f"{v:,.2f}"


def test_weekly_summary_uses_calculated_results():
    q, c, m = _full([_row(inv="100001", code="10002", desc="BETA", qty="1", price="20.0", date="2010-02-03 09:00:00"),
                     _row(inv="100002", code="10001", desc="ALPHA", qty="2", price="5.0", date="2010-02-05 09:00:00")])
    d = c.clean_df
    prev = {"start": pd.Timestamp("2010-01-27"), "end": pd.Timestamp("2010-02-02")}
    s = weekly_summary(kpis(d, m), product_performance(d, m), daily(d, m), {"change": 10.0, "pct": 50.0}, prev, money)
    r = dict(s["rows"])
    assert r["Net sales"] == "30.00" and r["Orders"] == "2" and r["Average order value"] == "15.00"
    assert r["Best-selling product"] == "BETA (10002)"
    assert r["Strongest sales day"] == "Wednesday 03 Feb 2010"
    assert r["Change vs previous period"] == "+50.0%"
    t = s["text"]
    assert "30.00 from 2 orders" in t and "BETA (10002)" in t and "50.0% higher" in t and "Wednesday 03 Feb 2010" in t


def test_weekly_summary_without_sales_or_comparison():
    q, c, m = _full([_row(code="POST")])
    d = c.clean_df
    s = weekly_summary(kpis(d, m), product_performance(d, m), daily(d, m), None, None, money)
    r = dict(s["rows"])
    assert r["Best-selling product"] == "n/a" and r["Strongest sales day"] == "n/a"
    assert r["Change vs previous period"] == "No comparison available"
    assert "No sales" in s["text"]


def test_quality_overview_duplicates_kept():
    q, c, m = _full([_row(), _row(), _row(inv="100002")])
    o = quality_overview(q, c)
    assert (o["received"], o["used"], o["excluded"]) == (3, 3, 0)
    assert o["usable_pct"] == 100.0 and o["status"] == "Good, with notes" and o["duplicates"] == 1
    dup = o["reasons"].set_index("Reason").loc["Exact duplicate rows"]
    assert dup["Status"].startswith("Detected, kept") and dup["Rows"] == 1


def test_quality_overview_with_exclusions_and_clean_file():
    q, c, m = _full([_row(), _row(), _row(inv="100002", qty="abc"), _row(inv="100003")], dup=True)
    o = quality_overview(q, c)
    assert o["excluded"] == 2 and o["usable_pct"] == 50.0 and o["status"] == "Needs attention"
    assert "50.0% of uploaded rows" in o["message"] and "listed below" in o["message"]
    assert set(o["reasons"]["Status"]) == {"Excluded"}
    q2, c2, m2 = _full([_row(inv=str(100001 + i)) for i in range(5)])
    o2 = quality_overview(q2, c2)
    assert o2["status"] == "Good" and o2["message"].startswith("100.0%")


def test_audit_log_covers_summary_rules_and_findings():
    q, c, m = _full([_row(), _row(), _row(inv="100002", qty="abc"), _row(inv="100003")], dup=True)
    a = audit_log_df(q, c)
    assert {"Summary", "Exclusion rule", "Data quality finding"} <= set(a["section"])
    assert a[a["item"] == "Rows excluded"]["rows"].iloc[0] == 2
    assert csv_bytes(a).decode("utf-8-sig").startswith("section,item,rows,detail")


def test_summary_card_escapes_text():
    h = summary_card_html([("Best-selling product", "<script>x</script>")])
    assert "<script>" not in h and "&lt;script&gt;" in h and "WEEKLY SALES SUMMARY" in h