import io

import pandas as pd
import streamlit as st

from src.charts import countries_chart, daily_chart, products_chart, weekly_chart
from src.clean import clean
from src.ingest import IngestError, REQUIRED, detect_columns, read_upload
from src.insights import build_insights
from src.metrics import by_country, daily, kpis, top_products, week_comparison, weekly
from src.quality import analyze
from src.report import build_excel, csv_bytes, export_columns
from src.ui import header, inject_css, render_kpis, render_status, section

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
        st.info("Choose a file in the sidebar, or switch to Demo data.")
        st.stop()
    else:
        df, notes = load_upload(upload.getvalue(), upload.name)
except IngestError as e:
    st.error(str(e))
    st.stop()

for n in notes:
    st.caption(n)

# ---------- Column confirmation ----------
det = detect_columns(df)
mapping = dict(det.mapping)
if not det.ok:
    st.warning("Please confirm which columns to use. Nothing has been guessed.")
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
    st.error("No usable rows remain after cleaning. See the Cleaning tab for the reasons.")

# ---------- Filters ----------
with st.sidebar:
    st.header("3. Filters")
    dates = data["date_parsed"].dropna()
    view = data
    if not dates.empty:
        lo, hi = dates.min().date(), dates.max().date()
        picked = st.date_input("Date range", value=(lo, hi), min_value=lo, max_value=hi)
        if isinstance(picked, tuple) and len(picked) == 2:
            day = view["date_parsed"].dt.normalize()
            view = view[(day >= pd.Timestamp(picked[0])) & (day <= pd.Timestamp(picked[1]))]
        else:
            st.warning("Pick an end date to apply the date filter. Showing all dates for now.")
    ccol = mapping.get("country")
    if ccol:
        countries_available = sorted(view[ccol].dropna().astype(str).unique())
        chosen = st.multiselect("Country", countries_available, placeholder="All countries")
        if chosen:
            view = view[view[ccol].astype(str).isin(chosen)]

if view.empty:
    st.warning("No rows match the current filters. Widen the date range or clear the country filter.")
    st.stop()

# ---------- KPIs ----------
k = kpis(view, mapping)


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
render_kpis([
    ("Net sales", fmt(k["net_sales"]), f"Gross sales {fmt(k['gross_sales'])}",
     "Gross sales minus refunds minus discounts"),
    ("Orders", fmt(k["orders"], 0), "Invoices with at least one sale",
     "Distinct invoices with at least one sale row"),
    ("Units sold", fmt(k["units_sold"], 0), f"{fmt(k['units_returned'], 0)} units returned", ""),
    ("Average order value", fmt(k["avg_order_value"]), "Gross sales per order", "Gross sales divided by orders"),
])
st.caption("No currency symbol: the file does not state its currency. "
           "Shipping, fees and manual entries are not included in sales. "
           "Customer and refund figures are in the tabs below.")
# ---------- Metric tables (filters apply) ----------
wk = weekly(view, mapping)
dy = daily(view, mapping)
top = top_products(view, mapping, n=10)
ctry = by_country(view, mapping, n=10)

# ---------- Tabs ----------
tab_o, tab_p, tab_w, tab_q, tab_c, tab_d = st.tabs(
    ["Overview", "Products & countries", "Week comparison", "Data quality", "Cleaning", "Download report"])

with tab_o:
    st.markdown("**What the data shows**")
    lines = build_insights(k, top, ctry, week_comparison(wk), dy)
    if lines:
        for line in lines:
            st.markdown(f"- {line}")
    else:
        st.info("Not enough sales data for observations.")
    st.caption("Observations describe the numbers. They do not explain causes.")
    if not wk.empty:
        st.plotly_chart(weekly_chart(wk), width="stretch")
        st.plotly_chart(daily_chart(dy), width="stretch")

with tab_p:
    if top.empty:
        st.info("No product sales in the selected data.")
    else:
        st.plotly_chart(products_chart(top), width="stretch")
        st.dataframe(top.round(2), hide_index=True, width="stretch")
    if ctry is not None and not ctry.empty:
        st.plotly_chart(countries_chart(ctry), width="stretch")
    elif ctry is None:
        st.caption("No country column in this file.")

with tab_w:
    options = list(wk["week_start"].iloc[1:])
    if not options:
        st.info("Week comparison needs at least two weeks of data in the selected range.")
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
            f"Week of {comp['previous_week']:%d %b}": [fmt(v) for v in t["previous"]],
            f"Week of {comp['current_week']:%d %b}": [fmt(v) for v in t["current"]],
            "Change": [fmt(v) for v in t["change"]],
            "% change": ["n/a" if pd.isna(v) else f"{v:+.1f}%" for v in t["pct_change"]],
        })
        st.dataframe(show, hide_index=True, width="stretch")
        st.caption("% change is n/a when the earlier week was zero.")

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
             f"{'Excluded.' if s['duplicates_excluded'] else 'Kept (switch on in the sidebar to exclude).'}")
    st.markdown("**Before and after**")
    st.dataframe(fmt_before_after(cleaned.before_after), width="stretch")
    st.markdown("**Exclusion rules**")
    st.dataframe(cleaned.audit.drop(columns=["sale_rows"]), hide_index=True, width="stretch")
    if not cleaned.changes.empty:
        st.markdown("**Tidy-ups on kept rows**")
        st.dataframe(cleaned.changes, hide_index=True, width="stretch")

with tab_d:
    st.markdown("**Download the report**")
    source_label = ("Demo: real public dataset (UCI Online Retail II, 1-14 Feb 2010), not client data"
                    if source == "Demo data" else f"Uploaded file: {upload.name}")
    date_text = (f"{picked[0]} to {picked[1]}"
                 if (not dates.empty and isinstance(picked, tuple) and len(picked) == 2) else "all dates")
    country_text = ", ".join(chosen) if (ccol and chosen) else "all countries"
    filters_text = (f"Dates: {date_text}. Countries: {country_text}. "
                    f"Exact duplicates: {'excluded' if exclude_dups else 'kept'}.")
    sig = f"{source_label}|{filters_text}|{len(view)}|{k['gross_sales']}"

    st.caption("The Excel report and the weekly and product files follow your filters. "
               "The cleaned-data and excluded-rows CSVs cover the whole cleaned upload.")
    if st.button("Prepare report files"):
        with st.spinner("Building files..."):
            st.session_state["report"] = {
                "sig": sig,
                "xlsx": build_excel(view, mapping, quality, cleaned, source_label=source_label,
                                    filters_text=filters_text),
                "clean": csv_bytes(export_columns(cleaned.clean_df)),
                "excluded": csv_bytes(export_columns(cleaned.excluded_df)),
                "weekly": csv_bytes(wk),
                "products": csv_bytes(top),
            }
    rep = st.session_state.get("report")
    if rep and rep["sig"] == sig:
        st.download_button("Excel report (.xlsx)", rep["xlsx"], "weekly_sales_report.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.download_button("Cleaned data (.csv)", rep["clean"], "cleaned_data.csv", mime="text/csv")
        st.download_button("Excluded rows (.csv)", rep["excluded"], "excluded_rows.csv", mime="text/csv")
        st.download_button("Weekly table (.csv)", rep["weekly"], "weekly_sales.csv", mime="text/csv")
        st.download_button("Top products (.csv)", rep["products"], "top_products.csv", mime="text/csv")
    elif rep:
        st.info("The data or filters changed since the files were prepared. Press the button again.")