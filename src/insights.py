"""Plain-language observations built only from numbers already calculated.
They describe what the data shows. They never explain why.
"""
from __future__ import annotations

import pandas as pd


def build_insights(k: dict, top: pd.DataFrame, countries, comp, daily_df: pd.DataFrame) -> list[str]:
    out: list[str] = []
    net_products = k["gross_sales"] - k["refunds"]

    if not top.empty and net_products > 0:
        r = top.iloc[0]
        out.append(f"Top product by net sales: {r['product_name']} ({r['product_code']}), "
                   f"{r['net_sales'] / net_products * 100:.1f}% of net product sales.")
    if countries is not None and not countries.empty and net_products > 0:
        r = countries.iloc[0]
        out.append(f"Largest country by net sales: {r['country']}, "
                   f"{r['net_sales'] / net_products * 100:.1f}% of net product sales.")
    if k["gross_sales"] > 0:
        out.append(f"Refunds are {k['refunds'] / k['gross_sales'] * 100:.1f}% of gross sales.")
    pct = k.get("sale_rows_without_customer_pct")
    if pct:
        out.append(f"{pct:.1f}% of sales rows have no customer ID, so customer figures cover known customers only.")
    if not daily_df.empty and daily_df["gross_sales"].max() > 0:
        r = daily_df.loc[daily_df["gross_sales"].idxmax()]
        out.append(f"Highest-sales day: {r['date']:%a %d %b %Y} ({r['gross_sales']:,.2f} gross sales).")
    if comp:
        g = comp["table"].set_index("metric").loc["gross_sales"]
        prev = f"{comp['previous_week']:%d %b %Y}"
        if pd.isna(g["pct_change"]):
            text = (f"Gross sales changed by {g['change']:+,.2f} versus the previous week (week of {prev}); "
                    "no percentage because the previous week had no sales.")
        else:
            text = f"Gross sales changed {g['pct_change']:+.1f}% versus the previous week (week of {prev})."
        if not (comp["current_complete"] and comp["previous_complete"]):
            text += " One of the two weeks is incomplete in the data, so compare with care."
        out.append(text)
    return out

def comparison_sentence(change: dict | None, prev: dict | None) -> str | None:
    """One plain sentence about net sales versus the previous period. None if there is no comparison."""
    if not change or not prev or change.get("change") is None:
        return None
    span = f"{prev['start']:%d %b} to {prev['end']:%d %b %Y}"
    if change["pct"] is None:
        return (f"Net sales changed by {change['change']:+,.2f} compared with the previous period ({span}); "
                "no percentage is given because that period's net sales were zero or negative.")
    if change["change"] == 0:
        return f"Net sales were unchanged compared with the previous period ({span})."
    word = "higher" if change["change"] > 0 else "lower"
    return f"Net sales were {abs(change['pct']):.1f}% {word} than in the previous period ({span})."

REASON_LABELS = {"unparseable_value": "Unreadable or missing key values", "exact_duplicate": "Exact duplicate rows"}


def strongest_day(daily_df: pd.DataFrame):
    """(date, gross sales) of the day with the highest gross sales, or None."""
    if daily_df.empty or daily_df["gross_sales"].max() <= 0:
        return None
    r = daily_df.loc[daily_df["gross_sales"].idxmax()]
    return r["date"], float(r["gross_sales"])


def weekly_summary(k: dict, pp, daily_df: pd.DataFrame, change, prev, money) -> dict:
    """Rows for the summary card plus copy-ready text. Built only from calculated results."""
    d0, d1 = k["date_min"], k["date_max"]
    best = pp.iloc[0] if (pp is not None and not pp.empty and pp.iloc[0]["net_sales"] > 0) else None
    sd = strongest_day(daily_df)
    if change and change.get("change") is not None:
        pct = change.get("pct")
        chg = f"{pct:+.1f}%" if pct is not None else f"{change['change']:+,.2f} (no % available)"
    else:
        chg = "No comparison available"
    rows = [
        ("Period", "n/a" if d0 is None else f"{d0:%d %b %Y} to {d1:%d %b %Y}"),
        ("Net sales", money(k["net_sales"])),
        ("Orders", f"{k['orders']:,}"),
        ("Average order value", money(k["avg_order_value"])),
        ("Best-selling product", "n/a" if best is None else f"{best['product_name']} ({best['product_code']})"),
        ("Strongest sales day", "n/a" if sd is None else f"{sd[0]:%A %d %b %Y}"),
        ("Change vs previous period", chg),
    ]
    if d0 is None or (k["orders"] == 0 and k["gross_sales"] == 0):
        return {"rows": rows, "text": "No sales were recorded in the selected data."}
    parts = [f"Between {d0:%d %b} and {d1:%d %b %Y}, net sales were {money(k['net_sales'])} from {k['orders']:,} orders"
             + (f", with an average order value of {money(k['avg_order_value'])}." if k["avg_order_value"] is not None else ".")]
    s = comparison_sentence(change, prev)
    if s:
        parts.append(s)
    if best is not None:
        share = f", {best['share_pct']:.1f}% of net product sales" if pd.notna(best["share_pct"]) else ""
        parts.append(f"The best-selling product by net sales was {best['product_name']} ({best['product_code']}){share}.")
    if sd is not None:
        parts.append(f"The strongest sales day by gross sales was {sd[0]:%A %d %b %Y}.")
    return {"rows": rows, "text": " ".join(parts)}


def quality_overview(quality, cleaned) -> dict:
    """Plain-language data-quality facts from the existing findings and cleaning summary."""
    s = cleaned.summary
    before, kept, excl = s["rows_before"], s["rows_kept"], s["rows_excluded"]
    usable = kept / before * 100 if before else 0.0
    found = {f.check: f.count for f in quality.findings}
    sev = {f.severity for f in quality.findings}
    flagged = found.get("needs_review", 0) + found.get("suspicious_values", 0)
    if usable < 95:
        status = "Needs attention"
    elif sev & {"warning", "error"}:
        status = "Good, with notes"
    else:
        status = "Good"
    di = s["duplicate_impact"]
    rows = []
    for _, r in cleaned.audit.iterrows():
        key, applied = r["reason"], bool(r["applied"])
        if key == "exact_duplicate" and not applied:
            n, imp = di["rows"], di["gross_sales_impact"]
            st_ = "Detected, kept (not excluded)" if n else "None found"
        else:
            n, imp = int(r["rows"]), float(r["gross_sales_impact"])
            st_ = "Excluded" if n else "None found"
        rows.append({"Reason": REASON_LABELS.get(key, key), "Status": st_, "Rows": n, "Gross sales impact": round(imp, 2)})
    msg = f"{usable:.1f}% of uploaded rows were used for reporting. " + (
        f"{excl:,} rows were set aside; every one is listed below." if excl else "No rows were set aside.")
    return {
        "received": before, "used": kept, "excluded": excl, "usable_pct": usable,
        "duplicates": di["rows"], "flagged": flagged, "status": status, "message": msg,
        "status_help": "Needs attention: under 95% of rows usable. Good, with notes: some warnings found (see below). "
                       "Good: no warnings.",
        "reasons": pd.DataFrame(rows),
    }

REASON_LABELS = {"unparseable_value": "Unreadable or missing key values", "exact_duplicate": "Exact duplicate rows"}


def strongest_day(daily_df: pd.DataFrame):
    """(date, gross sales) of the day with the highest gross sales, or None."""
    if daily_df.empty or daily_df["gross_sales"].max() <= 0:
        return None
    r = daily_df.loc[daily_df["gross_sales"].idxmax()]
    return r["date"], float(r["gross_sales"])


def weekly_summary(k: dict, pp, daily_df: pd.DataFrame, change, prev, money) -> dict:
    """Rows for the summary card plus copy-ready text. Built only from calculated results."""
    d0, d1 = k["date_min"], k["date_max"]
    best = pp.iloc[0] if (pp is not None and not pp.empty and pp.iloc[0]["net_sales"] > 0) else None
    sd = strongest_day(daily_df)
    if change and change.get("change") is not None:
        pct = change.get("pct")
        chg = f"{pct:+.1f}%" if pct is not None else f"{change['change']:+,.2f} (no % available)"
    else:
        chg = "No comparison available"
    rows = [
        ("Period", "n/a" if d0 is None else f"{d0:%d %b %Y} to {d1:%d %b %Y}"),
        ("Net sales", money(k["net_sales"])),
        ("Orders", f"{k['orders']:,}"),
        ("Average order value", money(k["avg_order_value"])),
        ("Best-selling product", "n/a" if best is None else f"{best['product_name']} ({best['product_code']})"),
        ("Strongest sales day", "n/a" if sd is None else f"{sd[0]:%A %d %b %Y}"),
        ("Change vs previous period", chg),
    ]
    if d0 is None or (k["orders"] == 0 and k["gross_sales"] == 0):
        return {"rows": rows, "text": "No sales were recorded in the selected data."}
    parts = [f"Between {d0:%d %b} and {d1:%d %b %Y}, net sales were {money(k['net_sales'])} from {k['orders']:,} orders"
             + (f", with an average order value of {money(k['avg_order_value'])}." if k["avg_order_value"] is not None else ".")]
    s = comparison_sentence(change, prev)
    if s:
        parts.append(s)
    if best is not None:
        share = f", {best['share_pct']:.1f}% of net product sales" if pd.notna(best["share_pct"]) else ""
        parts.append(f"The best-selling product by net sales was {best['product_name']} ({best['product_code']}){share}.")
    if sd is not None:
        parts.append(f"The strongest sales day by gross sales was {sd[0]:%A %d %b %Y}.")
    return {"rows": rows, "text": " ".join(parts)}


def quality_overview(quality, cleaned) -> dict:
    """Plain-language data-quality facts from the existing findings and cleaning summary."""
    s = cleaned.summary
    before, kept, excl = s["rows_before"], s["rows_kept"], s["rows_excluded"]
    usable = kept / before * 100 if before else 0.0
    found = {f.check: f.count for f in quality.findings}
    sev = {f.severity for f in quality.findings}
    flagged = found.get("needs_review", 0) + found.get("suspicious_values", 0)
    if usable < 95:
        status = "Needs attention"
    elif sev & {"warning", "error"}:
        status = "Good, with notes"
    else:
        status = "Good"
    di = s["duplicate_impact"]
    rows = []
    for _, r in cleaned.audit.iterrows():
        key, applied = r["reason"], bool(r["applied"])
        if key == "exact_duplicate" and not applied:
            n, imp = di["rows"], di["gross_sales_impact"]
            st_ = "Detected, kept (not excluded)" if n else "None found"
        else:
            n, imp = int(r["rows"]), float(r["gross_sales_impact"])
            st_ = "Excluded" if n else "None found"
        rows.append({"Reason": REASON_LABELS.get(key, key), "Status": st_, "Rows": n, "Gross sales impact": round(imp, 2)})
    msg = f"{usable:.1f}% of uploaded rows were used for reporting. " + (
        f"{excl:,} rows were set aside; every one is listed below." if excl else "No rows were set aside.")
    return {
        "received": before, "used": kept, "excluded": excl, "usable_pct": usable,
        "duplicates": di["rows"], "flagged": flagged, "status": status, "message": msg,
        "status_help": "Needs attention: under 95% of rows usable. Good, with notes: some warnings found (see below). "
                       "Good: no warnings.",
        "reasons": pd.DataFrame(rows),
    }