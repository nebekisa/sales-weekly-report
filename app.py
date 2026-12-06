import io

import pandas as pd
import streamlit as st

from src.charts import countries_chart, product_bars, trend_chart
from src.clean import clean
from src.ingest import IngestError, REQUIRED, detect_columns, read_upload
from src.insights import build_insights, comparison_sentence, quality_overview, weekly_summary
from src.metrics import (auto_granularity, by_country, daily, kpi_changes, kpis, latest_full_week, lowest_sellers,
                         monthly, most_returned, previous_period, product_performance, rows_in_range,
                         top_products, week_comparison, weekly)
from src.quality import analyze
from src.report import audit_log_df, build_excel, csv_bytes, export_columns
from src.ui import delta_text, header, inject_css, md_escape, render_kpis, render_status, render_summary, section

st.set_page_config(page_title="Weekly Sales Report", page_icon="📊", layout="wide")

DEMO_PATH = "data/sample_sales.csv"
inject_css()


@st.cache_data(show_spinner="Reading file...")
def load_demo():
    r = read_upload(DEMO_PATH, "sample_sales.csv")
    return r.df, r.notes


@st.cache_data(show_spinner="Reading file...")
def load_upload(data: bytes, name: str):
    r = read_upload(io.BytesIO(data), name)
    return r.df, r.notes


@st.cache_data(show_spinner="Checking and cleaning data...")
def run_pipeline(df: pd.DataFrame, mapping: dict, exclude_duplicates: bool):
    q = analyze(df, mapping)
    c = clean(q.df, mapping, exclude_duplicates=exclude_duplicates)
    return q, c


def fmt(x, decimals=2):
    return "n/a" if x is None or pd.isna(x) else f"{x:,.{decimals}f}"


def fmt_before_after(ba: pd.DataFrame) -> pd.DataFrame:
    out = ba.copy().astype(object)
    for name in ba.index:
        dec = 2 if name == "Gross sales" else 0
        for c in ba.columns:
            v = float(ba.loc[name, c])
            out.loc[name, c] = f"{v:+,.{dec}f}" if c == "Change" and v != 0 else f"{v:,.{dec}f}"
    return out


# ---------- Landing ----------
header()
# ---------- Sidebar ----------
with st.sidebar:
    st.header("1. Data")
    source = st.radio("Source", ["Demo data", "Upload my file"], label_visibility="collapsed")
    upload = None
    if source == "Upload my file":
        upload = st.file_uploader("CSV or Excel (.xlsx)", type=["csv", "xlsx"])
        st.caption("Needs columns for invoice/order, product code, quantity, date and price.")
    st.header("2. Cleaning")
    with st.expander("Advanced cleaning options"):
        exclude_dups = st.checkbox(
            "Exclude exact duplicate rows", value=False,
            help="Off by default: repeated rows can be genuine. Turn on to see the effect.",
        )

# ---------- Load ----------
try:
    if source == "Demo data":
        df, notes = load_demo()
        st.info("Demo mode: real public dataset (UCI Online Retail II, 1-14 Feb 2010). Not client data.")
    elif upload is None:
        st.info("Upload your sales CSV or Excel file in the sidebar to generate your weekly report, or switch to Demo data to explore.")
        st.stop()
    else:
        df, notes = load_upload(upload.getvalue(), upload.name)
except IngestError as e:
    st.error(f"{md_escape(e)} Please check the file and upload it again.")
    st.stop()

for n in notes:
    st.caption(md_escape(n))

# ---------- Column confirmation ----------
det = detect_columns(df)
mapping = dict(det.mapping)
if not det.ok:
    st.warning("We could not recognise every required column. Choose the right column for each item below. Nothing has been guessed." + (" Missing: " + ", ".join(det.missing_required) + "." if det.missing_required else ""))
    labels = {"invoice": "Invoice / order number", "product_id": "Product code", "quantity": "Quantity",
              "date": "Date", "price": "Unit price"}
    for key in REQUIRED:
        if key in det.ambiguous:
            options = det.ambiguous[key]
        elif key in det.missing_required:
            options = list(df.columns)
        else:
            continue
        choice = st.selectbox(labels[key], options, index=None, placeholder="Choose a column", key=f"map_{key}")
        if choice:
            mapping[key] = choice
    if any(k not in mapping for k in REQUIRED):
        st.stop()

with st.expander("Columns recognised"):
    st.dataframe(pd.DataFrame({"role": list(mapping), "column in your file": list(mapping.values())}),
                 hide_index=True)

# ---------- Pipeline ----------
quality, cleaned = run_pipeline(df, mapping, exclude_dups)
data = cleaned.clean_df
if data.empty:
    st.error("No usable rows remain after cleaning. Every row was excluded; the reasons are listed below.")
    st.dataframe(cleaned.audit[["reason", "applied", "rows", "rule"]], hide_index=True, width="stretch")
    st.stop()

# ---------- Filters ----------
with st.sidebar:
    st.header("3. Filters")
    dates = data["date_parsed"].dropna()
    base = data
    picked = None
    period_start = period_end = None
    ccol = mapping.get("country")
    chosen = []
    if not dates.empty:
        lo, hi = dates.min().date(), dates.max().date()
        picked = st.date_input("Date range", value=(lo, hi), min_value=lo, max_value=hi)
        if isinstance(picked, tuple) and len(picked) == 2:
            period_start, period_end = pd.Timestamp(picked[0]), pd.Timestamp(picked[1])
        else:
            period_start, period_end = pd.Timestamp(lo), pd.Timestamp(hi)
            picked = (lo, hi)
            st.warning("Pick an end date to apply the date filter. Showing all dates for now.")
        lfw = latest_full_week(lo, hi)
        weekly_default = int(lfw is not None and lfw[0] - pd.Timedelta(days=7) >= pd.Timestamp(lo))
        mode = st.radio("Reporting period", ["Selected date range", "Latest full week"], index=weekly_default,
                        help="'Latest full week' shows the last complete Monday-Sunday week inside the "
                             "selected dates and compares it with the week before.")
        if mode == "Latest full week":
            wkb = latest_full_week(period_start, period_end)
            if wkb is None:
                st.warning("No complete Monday-Sunday week inside the selected dates. Showing the selected range.")
            else:
                period_start, period_end = wkb
                picked = (period_start.date(), period_end.date())
                st.caption(f"Showing {period_start:%d %b} to {period_end:%d %b %Y}.")
    if ccol:
        available = sorted(data[ccol].dropna().astype(str).unique())
        chosen = st.multiselect("Country", available, placeholder="All countries")
        if chosen:
            base = base[base[ccol].astype(str).isin(chosen)]
    with st.expander("Display options"):
        currency = st.text_input("Currency label (optional)", value="£" if source == "Demo data" else "", placeholder="e.g. GBP or £",
                                 help="Shown on the money cards only. Leave blank if unknown.")
        detail = st.selectbox("Chart detail", ["Auto", "Daily", "Weekly", "Monthly"])

view = base if period_start is None else rows_in_range(base, period_start, period_end)
if view.empty:
    st.warning("No rows match the current filters. Widen the date range or clear the country filter.")
    st.stop()

# ---------- KPIs ----------
k = kpis(view, mapping)
prev = None if period_start is None else previous_period(base, mapping, period_start, period_end, dates.min())
changes = kpi_changes(k, prev["kpis"] if prev else None)
cur = currency.strip()
prefix = cur if len(cur) == 1 else (cur + " " if cur else "")


def money(v):
    return "n/a" if v is None or pd.isna(v) else f"{prefix}{v:,.2f}"


@st.cache_data
def processed_at(key: str):
    return pd.Timestamp.now()


src_label = "Demo (real public data)" if source == "Demo data" else upload.name
stamp = processed_at(f"{src_label}|{len(df)}|{exclude_dups}")
d0, d1 = k["date_min"], k["date_max"]
render_status(
    [("Data source", src_label),
     ("Date range", "n/a" if d0 is None else f"{d0:%d %b %Y} to {d1:%d %b %Y}"),
     ("Rows analysed", f"{len(view):,} of {cleaned.summary['rows_before']:,} uploaded"),
     ("Last processed", f"{stamp:%d %b %Y, %H:%M}")],
    ["File received", "Data validated", "Data cleaned", "Report ready"])

section("Executive snapshot")
cards = []
for label, key, value, sub, tip, dec in [
    ("Net sales", "net_sales", money(k["net_sales"]), f"Gross sales {money(k['gross_sales'])}",
     "Gross sales minus refunds minus discounts", 2),
    ("Orders", "orders", fmt(k["orders"], 0), "Invoices with at least one sale",
     "Distinct invoices with at least one sale row", 0),
    ("Units sold", "units_sold", fmt(k["units_sold"], 0), f"{fmt(k['units_returned'], 0)} units returned", "", 0),
    ("Average order value", "avg_order_value", money(k["avg_order_value"]), "Gross sales per order",
     "Gross sales divided by orders", 2),
]:
    dtxt, tone = delta_text(changes[key], dec) if changes[key] else ("", "")
    cards.append((label, value, sub, tip, dtxt, tone))
render_kpis(cards)

pct_nc = k["sale_rows_without_customer_pct"]
render_kpis([
    ("Refunds", money(k["refunds"]), "Counted on the cancellation date", ""),
    ("Discounts", money(k["discounts"]), "Discount lines, reported separately", ""),
    ("Known customers", fmt(k["customers_known"], 0), "Rows without a customer ID are not counted", ""),
    ("Sales rows without customer ID", "n/a" if pct_nc is None else f"{pct_nc:.1f}%", "Customer figures are a lower bound", ""),
])
if prev:
    st.caption(f"Changes compare with {prev['start']:%d %b} to {prev['end']:%d %b %Y}: "
               "the same number of days just before the selected period.")
else:
    st.caption("No comparison shown: the data has no equally long period just before the selected dates. "
               "Try 'Latest full week' in the sidebar.")
st.caption(("Money values are labelled " + md_escape(cur) + (" (sterling, as stated in the dataset documentation). " if source == "Demo data" and cur == "£" else ". ")) if cur else
           "No currency symbol: the file does not state its currency (set a label under Display options). ")
st.caption("Shipping, fees and manual entries are not included in sales.")

# ---------- Metric tables (filters apply) ----------
wk = weekly(view, mapping)
dy = daily(view, mapping)
top = top_products(view, mapping, n=10)
ctry = by_country(view, mapping, n=10)

# ---------- What happened ----------
section("What happened in this period")
span = 1 if d0 is None else (d1.normalize() - d0.normalize()).days + 1
gran = auto_granularity(span) if detail == "Auto" else detail
if gran == "Daily":
    trend_df, xcol = dy, "date"
elif gran == "Weekly":
    trend_df, xcol = wk, "week_start"
else:
    trend_df, xcol = monthly(view, mapping), "month_start"

lines = build_insights(k, top, ctry, week_comparison(wk), dy)
sentence = comparison_sentence(changes["net_sales"], prev)
if sentence:
    lines = [sentence] + lines
for line in lines[:6]:
    st.markdown(f"- {md_escape(line)}")
st.caption("Observations describe the numbers. They do not explain causes.")

metric_label = st.radio("Show", ["Net sales", "Orders", "Units sold"], horizontal=True, key="trend_metric")
metric_col = {"Net sales": "net_sales", "Orders": "orders", "Units sold": "units_sold"}[metric_label]
if trend_df.empty:
    st.info("No dated sales to chart in the selected data.")
else:
    st.plotly_chart(trend_chart(trend_df, xcol, metric_col, metric_label, gran), width="stretch")
    if gran == "Daily":
        zero_days = trend_df.loc[trend_df["gross_sales"] == 0, "date"]
        if len(zero_days):
            listed = ", ".join(f"{d:%a %d %b}" for d in zero_days.head(6))
            more = " and other days" if len(zero_days) > 6 else ""
            st.caption(f"No sales were recorded on {listed}{more}; the line shows these days as zero.")
    if gran == "Weekly" and not wk["complete_week"].all():
        st.caption("Some weeks are not fully covered by the data or the date filter, so their totals look lower.")

# ---------- Product performance ----------
section("Product performance")
pp = product_performance(view, mapping)
if pp.empty:
    st.info("No product sales in the selected data.")
else:
    rank_label = st.radio("Rank products by", ["Net sales", "Units sold"], horizontal=True, key="prod_metric")
    rank_col = "net_sales" if rank_label == "Net sales" else "units_sold"
    top_n = pp.sort_values([rank_col, "product_code"], ascending=[False, True]).head(10)
    st.plotly_chart(product_bars(top_n, rank_col, rank_label), width="stretch")

    st.markdown("**All products** (click a column header to sort)")
    show = pp[["product_name", "product_code", "net_sales", "units_sold", "orders", "share_pct", "units_returned"]].rename(
        columns={"product_name": "Product", "product_code": "Code", "net_sales": "Net sales",
                 "units_sold": "Units sold", "orders": "Orders", "share_pct": "Share of net sales (%)",
                 "units_returned": "Units returned"})
    st.dataframe(show, hide_index=True, width="stretch", column_config={
        "Net sales": st.column_config.NumberColumn(format="%.2f"),
        "Units sold": st.column_config.NumberColumn(format="%.0f"),
        "Orders": st.column_config.NumberColumn(format="%.0f"),
        "Share of net sales (%)": st.column_config.NumberColumn(format="%.1f"),
        "Units returned": st.column_config.NumberColumn(format="%.0f"),
    })
    st.caption("Share = a product's net sales divided by net sales of all products in the selected data.")

    low, ret = lowest_sellers(pp), most_returned(pp)
    c1 = c2 = st.container()
    with c1:
        st.markdown("**Lowest net sales among products that sold**")
        st.dataframe(low[["product_name", "net_sales", "units_sold"]].rename(
            columns={"product_name": "Product", "net_sales": "Net sales", "units_sold": "Units sold"}),
            hide_index=True, width="stretch",
            column_config={"Net sales": st.column_config.NumberColumn(format="%.2f"),
                           "Units sold": st.column_config.NumberColumn(format="%.0f")})
    with c2:
        st.markdown("**Most units returned**")
        if ret.empty:
            st.caption("No returned units in the selected data.")
        else:
            st.dataframe(ret[["product_name", "units_returned", "units_sold", "return_rate_pct"]].rename(
                columns={"product_name": "Product", "units_returned": "Units returned",
                         "units_sold": "Units sold", "return_rate_pct": "Returned (%)"}),
                hide_index=True, width="stretch",
                column_config={"Units returned": st.column_config.NumberColumn(format="%.0f"),
                               "Units sold": st.column_config.NumberColumn(format="%.0f"),
                               "Returned (%)": st.column_config.NumberColumn(format="%.1f")})
    st.caption("These lists show which products are small or returned often. The file cannot show why. Negative net sales mean refunds in this period were larger than sales in it (the original sale may fall outside the selected dates).")

# ---------- Weekly summary ----------
section("Weekly business summary")
summ = weekly_summary(k, pp, dy, changes["net_sales"], prev, money)
render_summary(summ["rows"])
st.markdown("**Copy-ready text** (use the copy icon, then paste into an email)")
st.code(summ["text"], language=None, wrap_lines=True)

# ---------- Data quality ----------
section("Data quality")
qo = quality_overview(quality, cleaned)
render_kpis([
    ("Rows received", f"{qo['received']:,}", "Rows in your uploaded file", ""),
    ("Rows used for reporting", f"{qo['used']:,}", f"{len(view):,} match the current filters", ""),
    ("Rows excluded", f"{qo['excluded']:,}", "Every one is listed with a reason", ""),
    ("Data quality", qo["status"], f"{qo['usable_pct']:.1f}% of rows usable", qo["status_help"]),
])
st.markdown(qo["message"])
st.caption(f"{qo['duplicates']:,} exact duplicate rows detected "
           f"({'excluded' if exclude_dups else 'kept: switch on under Advanced cleaning options in the sidebar to exclude'}). "
           f"{qo['flagged']:,} rows flagged for review but kept in the figures.")
with st.expander("Why were rows set aside, and what was flagged?"):
    st.dataframe(qo["reasons"], hide_index=True, width="stretch")
    if len(cleaned.excluded_df):
        st.markdown("**Excluded rows (first 200)**")
        st.dataframe(export_columns(cleaned.excluded_df).head(200), hide_index=True, width="stretch")
    st.caption("Your original upload is never changed. Excluded rows are kept and downloadable.")

# ---------- Export ----------
section("Export")
source_label = ("Demo: real public dataset (UCI Online Retail II, 1-14 Feb 2010), not client data"
                if source == "Demo data" else f"Uploaded file: {upload.name}")
date_text = f"{picked[0]} to {picked[1]}" if picked else "all dates"
country_text = ", ".join(chosen) if (ccol and chosen) else "all countries"
filters_text = (f"Dates: {date_text}. Countries: {country_text}. "
                f"Exact duplicates: {'excluded' if exclude_dups else 'kept'}.")
sig = f"{source_label}|{filters_text}|{len(view)}|{k['gross_sales']}"
st.caption("The Excel report follows your filters. Cleaned data and the audit log cover the whole upload.")
if st.button("Prepare report files", type="primary"):
    with st.spinner("Building files..."):
        st.session_state["report_v2"] = {
            "sig": sig,
            "xlsx": build_excel(view, mapping, quality, cleaned, source_label=source_label, filters_text=filters_text),
            "clean": csv_bytes(export_columns(cleaned.clean_df)),
            "audit": csv_bytes(audit_log_df(quality, cleaned)),
        }
rep = st.session_state.get("report_v2")
if rep and rep["sig"] == sig:
    b1, b2, b3 = st.columns(3)
    b1.download_button("Download Weekly Report (Excel)", rep["xlsx"], "weekly_sales_report.xlsx", type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    b2.download_button("Download Cleaned Data (CSV)", rep["clean"], "cleaned_data.csv", mime="text/csv")
    b3.download_button("Download Audit Log (CSV)", rep["audit"], "audit_log.csv", mime="text/csv")
elif rep:
    st.info("Your filters or data changed since the files were prepared. Press the button again.")

st.markdown("---")
st.caption("More detail")
# ---------- Tabs ----------
tab_ctry, tab_w, tab_q, tab_c = st.tabs(
    ["Countries", "Week comparison", "Data quality details", "Cleaning details"])

with tab_ctry:
    if ctry is None:
        st.caption("No country column in this file.")
    elif ctry.empty:
        st.info("No country sales in the selected data.")
    else:
        st.plotly_chart(countries_chart(ctry), width="stretch")
        st.dataframe(ctry.round(2), hide_index=True, width="stretch")
with tab_w:
    options = list(wk["week_start"].iloc[1:])
    if not options:
        st.info("Week comparison needs at least two weeks of data in the selected range. Choose 'Selected date range' under Reporting period in the sidebar to compare weeks.")
    else:
        pick = st.selectbox("Week to compare with the week before it", options, index=len(options) - 1,
                            format_func=lambda x: f"Week of {x:%d %b %Y} (Mon-Sun)")
        comp = week_comparison(wk, pick)
        if not (comp["current_complete"] and comp["previous_complete"]):
            st.warning("One of these weeks is not fully covered by the data (or the date filter), "
                       "so the comparison may be unfair.")
        t = comp["table"].set_index("metric")
        names = {"gross_sales": "Gross sales", "net_sales": "Net sales", "orders": "Orders",
                 "avg_order_value": "Avg order value", "units_sold": "Units sold"}
        cols = st.columns(4)
        for col, key in zip(cols, ["gross_sales", "net_sales", "orders", "avg_order_value"]):
            r = t.loc[key]
            dec = 0 if key == "orders" else 2
            delta = None if pd.isna(r["change"]) else (
                f"{r['change']:+,.{dec}f}" + ("" if pd.isna(r["pct_change"]) else f" ({r['pct_change']:+.1f}%)"))
            col.metric(names[key], fmt(r["current"], dec), delta)
        show = pd.DataFrame({
            "Metric": [names[m] for m in t.index],
            f"Week of {comp['previous_week']:%d %b}": [fmt(v, 0 if m in ("orders", "units_sold") else 2) for m, v in zip(t.index, t["previous"])],
            f"Week of {comp['current_week']:%d %b}": [fmt(v, 0 if m in ("orders", "units_sold") else 2) for m, v in zip(t.index, t["current"])],
            "Change": [fmt(v, 0 if m in ("orders", "units_sold") else 2) for m, v in zip(t.index, t["change"])],
            "% change": ["n/a" if pd.isna(v) else f"{v:+.1f}%" for v in t["pct_change"]],
        })
        st.dataframe(show, hide_index=True, width="stretch")
        st.caption("% change is n/a when the earlier week was zero or negative.")

with tab_q:
    if quality.findings:
        st.dataframe(pd.DataFrame([vars(f) for f in quality.findings]), hide_index=True, width="stretch")
    else:
        st.success("No data-quality issues found.")
    st.caption("Findings describe the whole upload, before any filters.")

with tab_c:
    s = cleaned.summary
    st.write(f"Rows before: **{s['rows_before']:,}**, kept: **{s['rows_kept']:,}**, excluded: **{s['rows_excluded']:,}**")
    di = s["duplicate_impact"]
    st.write(f"Exact duplicates: **{di['rows']:,}** rows, worth **{fmt(di['gross_sales_impact'])}** of gross sales. "
             f"{'Excluded.' if s['duplicates_excluded'] else 'Kept (switch on under Advanced cleaning options in the sidebar to exclude).'}")
    st.markdown("**Before and after**")
    st.dataframe(fmt_before_after(cleaned.before_after), width="stretch")
    st.markdown("**Exclusion rules**")
    st.dataframe(cleaned.audit.drop(columns=["sale_rows"]), hide_index=True, width="stretch")
    if not cleaned.changes.empty:
        st.markdown("**Tidy-ups on kept rows**")
        st.dataframe(cleaned.changes, hide_index=True, width="stretch")
