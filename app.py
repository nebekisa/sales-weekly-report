import io

import pandas as pd
import streamlit as st

from src.clean import clean
from src.ingest import IngestError, REQUIRED, detect_columns, read_upload
from src.metrics import kpis
from src.quality import analyze

st.set_page_config(page_title="Weekly Sales Report", page_icon="📊", layout="wide")

DEMO_PATH = "data/sample_sales.csv"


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
    return "n/a" if x is None else f"{x:,.{decimals}f}"


# ---------- Landing ----------
st.title("Weekly Sales Report, automated")
st.write(
    "Upload a sales CSV or Excel file. The app checks the data, shows every cleaning step, "
    "calculates sales figures with clear definitions, and builds a weekly report."
)
st.caption("No profit is shown because cost data is not part of a sales file. Nothing is deleted from your upload.")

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
    ccol = mapping.get("country")
    if ccol:
        countries = sorted(view[ccol].dropna().astype(str).unique())
        chosen = st.multiselect("Country", countries, placeholder="All countries")
        if chosen:
            view = view[view[ccol].astype(str).isin(chosen)]

# ---------- KPIs ----------
k = kpis(view, mapping)
st.subheader("Key figures")
c = st.columns(5)
c[0].metric("Gross sales", fmt(k["gross_sales"]))
c[1].metric("Net sales", fmt(k["net_sales"]), help="Gross sales minus refunds minus discounts")
c[2].metric("Orders", fmt(k["orders"], 0), help="Distinct invoices with at least one sale row")
c[3].metric("Avg order value", fmt(k["avg_order_value"]), help="Gross sales divided by orders")
c[4].metric("Units sold", fmt(k["units_sold"], 0))
c = st.columns(4)
c[0].metric("Refunds", fmt(k["refunds"]), help="Cancellation rows, counted on the cancellation date")
c[1].metric("Discounts", fmt(k["discounts"]))
c[2].metric("Known customers", fmt(k["customers_known"], 0))
c[3].metric("Sales rows without customer ID", f"{fmt(k['sale_rows_without_customer_pct'], 1)}%")
st.caption("No currency symbol: the file does not state its currency. Shipping, fees and manual entries are not included in sales.")

# ---------- Tabs ----------
tab_q, tab_c = st.tabs(["Data quality", "Cleaning"])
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
    st.dataframe(cleaned.before_after, width="stretch")
    st.markdown("**Exclusion rules**")
    st.dataframe(cleaned.audit.drop(columns=["sale_rows"]), hide_index=True, width="stretch")
    if not cleaned.changes.empty:
        st.markdown("**Tidy-ups on kept rows**")
        st.dataframe(cleaned.changes, hide_index=True, width="stretch")
