"""Sales KPIs and trends (definitions: docs/ANALYTICAL_RULES.md).

Pure functions: they read a cleaned DataFrame (clean_df) and never modify it.
Whatever rows are passed in are what gets counted, so the duplicate setting
chosen in the cleaning step carries through automatically.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

_AGG = dict(
    gross_sales=("gross", "sum"),
    refunds=("refund", "sum"),
    discounts=("discount", "sum"),
    orders=("order_id", "nunique"),
    units_sold=("units_sold", "sum"),
    units_returned=("units_returned", "sum"),
    customers=("cust", "nunique"),
)
_COLS = ["gross_sales", "refunds", "discounts", "net_sales", "orders",
         "avg_order_value", "units_sold", "units_returned", "customers"]
_COMPARE = ["gross_sales", "net_sales", "orders", "avg_order_value", "units_sold"]
_PRODUCT_COLS = ["product_code", "product_name", "gross_sales", "refunds",
                 "net_sales", "units_sold", "units_returned"]


def _parts(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Copy of df with helper columns that isolate each metric by row_type."""
    p = df.copy()
    t = p["row_type"]
    p["gross"] = p["amount"].where(t == "sale", 0.0)
    p["refund"] = p["amount"].abs().where(t == "cancellation", 0.0)
    p["discount"] = p["amount"].abs().where(t == "discount", 0.0)
    p["units_sold"] = p["qty_num"].where(t == "sale", 0.0)
    p["units_returned"] = p["qty_num"].abs().where(t == "cancellation", 0.0)
    p["order_id"] = p[mapping["invoice"]].astype(str).str.strip().where(t == "sale")
    cust = p["customer_id"] if "customer_id" in p.columns else pd.Series(np.nan, index=p.index)
    p["cust"] = cust.where(t == "sale")
    if "product_name" not in p.columns:
        p["product_name"] = np.nan
    return p


def _finish(tbl: pd.DataFrame) -> pd.DataFrame:
    tbl["net_sales"] = tbl["gross_sales"] - tbl["refunds"] - tbl["discounts"]
    tbl["avg_order_value"] = tbl["gross_sales"] / tbl["orders"].where(tbl["orders"] > 0)
    return tbl[_COLS]


def _r2(x) -> float:
    return round(float(x), 2)


def kpis(df: pd.DataFrame, mapping: dict[str, str]) -> dict:
    p = _parts(df, mapping)
    t = p["row_type"]
    gross, refunds, discounts = p["gross"].sum(), p["refund"].sum(), p["discount"].sum()
    orders = int(p["order_id"].nunique())
    sale_cust = p.loc[t == "sale", "cust"]
    dmin, dmax = p["date_parsed"].min(), p["date_parsed"].max()
    return {
        "gross_sales": _r2(gross),
        "refunds": _r2(refunds),
        "discounts": _r2(discounts),
        "net_sales": _r2(gross - refunds - discounts),
        "orders": orders,
        "avg_order_value": _r2(gross / orders) if orders else None,
        "units_sold": _r2(p["units_sold"].sum()),
        "units_returned": _r2(p["units_returned"].sum()),
        "customers_known": int(sale_cust.nunique()),
        "sale_rows_without_customer_pct": _r2(sale_cust.isna().mean() * 100) if len(sale_cust) else None,
        "non_product_totals": {k: _r2(p.loc[t == k, "amount"].sum())
                               for k in ("shipping", "fee", "manual", "adjustment", "test")},
        "rows_needing_review": int((t == "needs_review").sum()),
        "date_min": None if pd.isna(dmin) else dmin,
        "date_max": None if pd.isna(dmax) else dmax,
    }


def _trend(df: pd.DataFrame, mapping: dict[str, str], freq: str) -> pd.DataFrame:
    name = "date" if freq == "D" else "week_start"
    d = df.dropna(subset=["date_parsed"])
    if d.empty:
        return pd.DataFrame(columns=[name] + _COLS)
    p = _parts(d, mapping)
    if freq == "D":
        key = p["date_parsed"].dt.normalize()
    else:  # weeks run Monday-Sunday
        key = p["date_parsed"].dt.to_period("W-SUN").dt.start_time
    tbl = p.groupby(key).agg(**_AGG)
    tbl = tbl.reindex(pd.date_range(tbl.index.min(), tbl.index.max(), freq="D" if freq == "D" else "7D"))
    for c in _AGG:
        tbl[c] = tbl[c].fillna(0)
    tbl["orders"] = tbl["orders"].astype(int)
    tbl["customers"] = tbl["customers"].astype(int)
    tbl = _finish(tbl)
    tbl.index.name = name
    return tbl.reset_index()


def daily(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    return _trend(df, mapping, "D")


def weekly(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Weekly table. complete_week is False when the data does not cover the whole Mon-Sun week."""
    w = _trend(df, mapping, "W")
    if w.empty:
        w["complete_week"] = pd.Series(dtype=bool)
        return w
    dates = df["date_parsed"].dropna()
    first, last = dates.min().normalize(), dates.max().normalize()
    w["complete_week"] = (w["week_start"] >= first) & (w["week_start"] + pd.Timedelta(days=6) <= last)
    return w


def top_products(df: pd.DataFrame, mapping: dict[str, str], n: int = 10) -> pd.DataFrame:
    """Products ranked by net product sales. Only sale and cancellation rows are used."""
    p = _parts(df[df["row_type"].isin(["sale", "cancellation"])], mapping)
    if p.empty:
        return pd.DataFrame(columns=_PRODUCT_COLS)
    code = p[mapping["product_id"]].astype(str).str.strip()
    g = p.groupby(code).agg(
        product_name=("product_name", "first"),
        gross_sales=("gross", "sum"), refunds=("refund", "sum"),
        units_sold=("units_sold", "sum"), units_returned=("units_returned", "sum"),
    )
    g["net_sales"] = g["gross_sales"] - g["refunds"]
    g["product_name"] = [nm if pd.notna(nm) else c for c, nm in zip(g.index, g["product_name"])]
    g.index.name = "product_code"
    g = g.reset_index().sort_values(["net_sales", "product_code"], ascending=[False, True]).head(n)
    return g[_PRODUCT_COLS].reset_index(drop=True)


def by_country(df: pd.DataFrame, mapping: dict[str, str], n: int = 10) -> pd.DataFrame | None:
    """Net product sales per country, or None if the file has no country column."""
    ccol = mapping.get("country")
    if not ccol or ccol not in df.columns:
        return None
    p = _parts(df[df["row_type"].isin(["sale", "cancellation"])], mapping)
    cols = ["country", "gross_sales", "refunds", "net_sales", "orders"]
    if p.empty:
        return pd.DataFrame(columns=cols)
    key = p[ccol].fillna("Unknown").astype(str).str.strip()
    g = p.groupby(key).agg(gross_sales=("gross", "sum"), refunds=("refund", "sum"),
                           orders=("order_id", "nunique"))
    g["net_sales"] = g["gross_sales"] - g["refunds"]
    g.index.name = "country"
    g = g.reset_index().sort_values(["net_sales", "country"], ascending=[False, True]).head(n)
    return g[cols].reset_index(drop=True)


def _num(x):
    return None if pd.isna(x) else _r2(x)


def _delta(cur, prev):
    if pd.isna(cur) or pd.isna(prev):
        return None, None
    change = float(cur) - float(prev)
    pct = change / float(prev) * 100 if float(prev) != 0 else None
    return _r2(change), None if pct is None else round(pct, 1)


def week_comparison(weekly_df: pd.DataFrame, current_week=None) -> dict | None:
    """Compare a week (default: the latest) with the week before it. None if there is no earlier week."""
    w = weekly_df.sort_values("week_start").reset_index(drop=True)
    if current_week is None:
        i = len(w) - 1
    else:
        hits = w.index[w["week_start"] == pd.Timestamp(current_week)]
        if len(hits) == 0:
            return None
        i = int(hits[0])
    if i < 1:
        return None
    cur, prev = w.loc[i], w.loc[i - 1]
    rows = []
    for m in _COMPARE:
        change, pct = _delta(cur[m], prev[m])
        rows.append({"metric": m, "current": _num(cur[m]), "previous": _num(prev[m]),
                     "change": change, "pct_change": pct})
    return {
        "current_week": cur["week_start"], "previous_week": prev["week_start"],
        "current_complete": bool(cur.get("complete_week", True)),
        "previous_complete": bool(prev.get("complete_week", True)),
        "table": pd.DataFrame(rows),
    }

# ===== Phase C additions =====
_CARD_KEYS = ["net_sales", "orders", "units_sold", "avg_order_value"]
_PP_COLS = ["product_code", "product_name", "net_sales", "units_sold", "orders", "share_pct",
            "gross_sales", "refunds", "units_returned"]


def latest_full_week(lo, hi):
    """(start, end) of the latest Monday-Sunday week fully inside [lo, hi], or None."""
    lo, hi = pd.Timestamp(lo).normalize(), pd.Timestamp(hi).normalize()
    end = hi if hi.weekday() == 6 else hi - pd.Timedelta(days=hi.weekday() + 1)
    start = end - pd.Timedelta(days=6)
    return (start, end) if start >= lo else None


def rows_in_range(df: pd.DataFrame, start, end) -> pd.DataFrame:
    """Rows dated from the start of `start` to the end of the day `end` (inclusive)."""
    day = df["date_parsed"].dt.normalize()
    return df[(day >= pd.Timestamp(start).normalize()) & (day <= pd.Timestamp(end).normalize())]


def previous_period(base: pd.DataFrame, mapping: dict[str, str], start, end, data_min):
    """KPIs for the equally long range just before [start, end].
    None unless that range lies fully inside the data and contains rows."""
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    n = (end - start).days + 1
    p_end = start - pd.Timedelta(days=1)
    p_start = p_end - pd.Timedelta(days=n - 1)
    if data_min is None or pd.isna(data_min) or p_start < pd.Timestamp(data_min).normalize():
        return None
    prev = rows_in_range(base, p_start, p_end)
    if prev.empty:
        return None
    return {"start": p_start, "end": p_end, "kpis": kpis(prev, mapping)}


def kpi_changes(cur: dict, prev: dict | None) -> dict:
    """Change and percentage per headline KPI. A percentage is None when the earlier value is zero or negative."""
    out: dict = {}
    for key in _CARD_KEYS:
        if prev is None:
            out[key] = None
            continue
        change, pct = _delta(cur[key], prev[key])
        if pct is not None and float(prev[key]) < 0:
            pct = None
        out[key] = {"change": change, "pct": pct}
    return out


def auto_granularity(span_days: int) -> str:
    return "Daily" if span_days <= 31 else "Weekly" if span_days <= 120 else "Monthly"


def monthly(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    d = df.dropna(subset=["date_parsed"])
    if d.empty:
        return pd.DataFrame(columns=["month_start"] + _COLS)
    p = _parts(d, mapping)
    key = p["date_parsed"].dt.to_period("M").dt.start_time
    tbl = p.groupby(key).agg(**_AGG)
    tbl = tbl.reindex(pd.date_range(tbl.index.min(), tbl.index.max(), freq="MS"))
    for c in _AGG:
        tbl[c] = tbl[c].fillna(0)
    tbl["orders"] = tbl["orders"].astype(int)
    tbl["customers"] = tbl["customers"].astype(int)
    tbl = _finish(tbl)
    tbl.index.name = "month_start"
    return tbl.reset_index()


def product_performance(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """All products with net sales, units, orders and share of net product sales (sale and cancellation rows only)."""
    p = _parts(df[df["row_type"].isin(["sale", "cancellation"])], mapping)
    if p.empty:
        return pd.DataFrame(columns=_PP_COLS)
    code = p[mapping["product_id"]].astype(str).str.strip()
    g = p.groupby(code).agg(
        product_name=("product_name", "first"), gross_sales=("gross", "sum"), refunds=("refund", "sum"),
        units_sold=("units_sold", "sum"), units_returned=("units_returned", "sum"),
        orders=("order_id", "nunique"))
    g["net_sales"] = g["gross_sales"] - g["refunds"]
    g["product_name"] = [nm if pd.notna(nm) else c for c, nm in zip(g.index, g["product_name"])]
    total = g["net_sales"].sum()
    g["share_pct"] = (g["net_sales"] / total * 100) if total > 0 else np.nan
    g.index.name = "product_code"
    g = g.reset_index().sort_values(["net_sales", "product_code"], ascending=[False, True])
    return g[_PP_COLS].reset_index(drop=True)


def lowest_sellers(pp: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    """Lowest net sales among products that sold at least once. Descriptive only."""
    if pp.empty:
        return pp.copy()
    s = pp[pp["gross_sales"] > 0]
    return s.sort_values(["net_sales", "product_code"]).head(n).reset_index(drop=True)


def most_returned(pp: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    if pp.empty:
        return pp.copy()
    r = pp[pp["units_returned"] > 0].copy()
    r["return_rate_pct"] = r["units_returned"] / r["units_sold"].where(r["units_sold"] > 0) * 100
    return r.sort_values(["units_returned", "product_code"], ascending=[False, True]).head(n).reset_index(drop=True)