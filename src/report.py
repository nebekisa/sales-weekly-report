"""Excel report and CSV exports. Reads its inputs, never modifies them."""
from __future__ import annotations

import io
import re
from datetime import datetime

import numpy as np
import pandas as pd
import xlsxwriter

from src.insights import build_insights
from src.metrics import by_country, daily, kpis, top_products, week_comparison, weekly

MAX_SHEET_ROWS = 200_000
NAVY, ORANGE = "#1F4E79", "#C55A11"

_HELPERS = {"qty_num", "price_num", "date_parsed"}
_ADDED = ["row_type", "amount", "is_duplicate", "is_suspicious", "product_name", "customer_id"]
_INT_COLS = {"orders", "customers", "units_sold", "units_returned"}
_NUMBER = re.compile(r"^[+-]?\d+(\.\d+)?([eE][+-]?\d+)?$")

NICE = {
    "week_start": "Week start (Mon)", "date": "Date", "gross_sales": "Gross sales", "refunds": "Refunds",
    "discounts": "Discounts", "net_sales": "Net sales", "orders": "Orders", "avg_order_value": "Avg order value",
    "units_sold": "Units sold", "units_returned": "Units returned", "customers": "Known customers",
    "complete_week": "Complete week", "product_code": "Product code", "product_name": "Product name",
    "country": "Country",
}

KPI_ROWS = [
    ("Gross sales", "gross_sales", "money", "Sum of Quantity x Price on sale rows (positive quantity and price, not cancelled)."),
    ("Refunds", "refunds", "money", "Absolute value of product cancellation rows, counted on the cancellation date."),
    ("Discounts", "discounts", "money", "Absolute value of discount rows."),
    ("Net sales", "net_sales", "money", "Gross sales - refunds - discounts."),
    ("Orders", "orders", "int", "Distinct invoices with at least one sale row."),
    ("Average order value", "avg_order_value", "money", "Gross sales / orders."),
    ("Units sold", "units_sold", "int", "Sum of quantities on sale rows."),
    ("Units returned", "units_returned", "int", "Sum of quantities on cancellation rows."),
    ("Known customers", "customers_known", "int", "Distinct customer IDs on sale rows. Rows without an ID are not counted."),
    ("Sale rows without customer ID (%)", "sale_rows_without_customer_pct", "pct", "Share of sale rows with no customer ID."),
]


def export_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Original columns first, then the columns added by the analysis. Internal helper columns dropped."""
    original = [c for c in df.columns if c not in _HELPERS and c not in _ADDED and c != "exclusion_reason"]
    extra = [c for c in _ADDED + ["exclusion_reason"] if c in df.columns]
    return df[original + extra]


def _csv_safe(v):
    if isinstance(v, str) and v:
        if v[0] in "=@\t\r" or (v[0] in "+-" and not _NUMBER.match(v)):
            return "'" + v
    return v


def csv_bytes(df: pd.DataFrame) -> bytes:
    """UTF-8 CSV that opens correctly in Excel. Text that could run as a formula is prefixed with '."""
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_object_dtype(out[c]) or pd.api.types.is_string_dtype(out[c]):
            out[c] = out[c].map(_csv_safe)
    return out.to_csv(index=False).encode("utf-8-sig")


def recommendations(k: dict, quality, cleaned, wk: pd.DataFrame) -> list[str]:
    """Data-handling follow-ups, each tied to a number in the data. Not business advice."""
    found = {f.check: f.count for f in quality.findings}
    out: list[str] = []
    di = cleaned.summary["duplicate_impact"]
    if di["rows"]:
        gross_all = float(cleaned.before_after.loc["Gross sales", "Before"])
        share = di["gross_sales_impact"] / gross_all * 100 if gross_all else 0.0
        state = "excluded from" if cleaned.summary["duplicates_excluded"] else "kept in"
        out.append(f"{di['rows']:,} exact duplicate rows (worth {di['gross_sales_impact']:,.2f}, {share:.1f}% of gross "
                   f"sales in the whole upload) are {state} this report. Ask the data owner whether repeated lines are genuine.")
    if found.get("needs_review"):
        out.append(f"{found['needs_review']:,} rows fit no rule clearly (for example, a positive quantity with a zero price). "
                   "They add no revenue here. Confirm whether they are free items, samples or missing prices.")
    if found.get("suspicious_values"):
        out.append(f"{found['suspicious_values']:,} sale rows have unusually large quantities or amounts. "
                   "They are included in the figures. Check them against the source system.")
    pct = k.get("sale_rows_without_customer_pct")
    if pct:
        out.append(f"{pct:.1f}% of sale rows have no customer ID, so the customer count is a lower bound. "
                   "Recording a customer ID on every order would make repeat-customer analysis possible.")
    if not wk.empty and not wk["complete_week"].all():
        n = int((~wk["complete_week"]).sum())
        out.append(f"{n} week(s) are not fully covered by the data or the date filter. "
                   "Do not compare them directly with full weeks.")
    return out


# ---------- Excel helpers ----------
def _formats(wb):
    base = {"font_name": "Calibri", "font_size": 10}

    def f(**kw):
        return wb.add_format({**base, **kw})

    return {
        "title": f(bold=True, font_size=18, font_color=NAVY),
        "h2": f(bold=True, font_size=12, font_color=NAVY, bottom=1),
        "head": f(bold=True, font_color="white", bg_color=NAVY, border=1, text_wrap=True, valign="top"),
        "text": f(text_wrap=True, valign="top"),
        "bold": f(bold=True),
        "note": f(italic=True, font_color="#595959", text_wrap=True, valign="top"),
        "money": f(num_format="#,##0.00"),
        "int": f(num_format="#,##0"),
        "pct": f(num_format="0.0"),
        "date": f(num_format="yyyy-mm-dd"),
        "plain": f(),
    }


def _put(ws, r, c, v, fm, col_name=""):
    if v is None or pd.isna(v):
        ws.write_blank(r, c, None, fm["plain"])
    elif isinstance(v, datetime):
        ws.write_datetime(r, c, pd.Timestamp(v).to_pydatetime(), fm["date"])
    elif isinstance(v, (bool, np.bool_)):
        ws.write_boolean(r, c, bool(v))
    elif isinstance(v, (int, np.integer)):
        ws.write_number(r, c, int(v), fm["int"])
    elif isinstance(v, (float, np.floating)):
        ws.write_number(r, c, float(v), fm["int"] if col_name in _INT_COLS else fm["money"])
    else:
        ws.write_string(r, c, str(v), fm["plain"])  # always text, never a formula


def _num(ws, r, c, v, fmt, fm):
    if v is None or pd.isna(v):
        ws.write_blank(r, c, None, fm["plain"])
    else:
        ws.write_number(r, c, float(v), fmt)


def _write_df(ws, df, fm, row=0, *, cap=None, headers=None, table=True):
    """Write df with a header row at `row`. Returns (next free row, truncated)."""
    body = df if cap is None else df.head(cap)
    truncated = cap is not None and len(df) > cap
    cols = list(df.columns)
    heads = [(headers or {}).get(c, str(c)) for c in cols]
    for c, h in enumerate(heads):
        ws.write_string(row, c, h, fm["head"])
    for i, rec in enumerate(body.itertuples(index=False, name=None), start=row + 1):
        for c, v in enumerate(rec):
            _put(ws, i, c, v, fm, cols[c])
    if table:
        for c, h in enumerate(heads):
            sample = body.iloc[:200, c]
            w = max([len(h)] + [len(str(x)) for x in sample])
            ws.set_column(c, c, min(max(w + 2, 8), 45))
        if len(body):
            ws.autofilter(row, 0, row + len(body), len(cols) - 1)
        if row == 0:
            ws.freeze_panes(1, 0)
    return row + 1 + len(body), truncated


def _h2(ws, r, text, fm):
    ws.write_string(r, 0, text, fm["h2"])
    ws.write_blank(r, 1, None, fm["h2"])
    ws.write_blank(r, 2, None, fm["h2"])
    return r + 1


def _para(ws, r, text, fmt, width=125):
    ws.merge_range(r, 0, r, 2, text, fmt)
    ws.set_row(r, 15 * max(1, -(-len(text) // width)))
    return r + 1


def build_excel(view, mapping, quality, cleaned, *, source_label: str, filters_text: str) -> bytes:
    """`view` is the (filtered) cleaned data used for figures. Returns the .xlsx file as bytes."""
    k = kpis(view, mapping)
    wk, dy = weekly(view, mapping), daily(view, mapping)
    top = top_products(view, mapping, n=20)
    ctry = by_country(view, mapping, n=20)
    comp = week_comparison(wk)
    observations = build_insights(k, top, ctry, comp, dy)
    recs = recommendations(k, quality, cleaned, wk)

    notes = [
        "No profit is shown: a sales file contains no cost data.",
        "No currency symbol is used: the file does not state its currency.",
        "Figures describe what the data shows. The file cannot show why sales changed.",
        "Your original upload is not modified. Cleaned and excluded rows are on separate sheets.",
        "Refunds are counted in the week of the cancellation, not the week of the original sale.",
        "Cleaned data and Excluded rows cover the whole cleaned upload. Figures on other sheets follow the filters.",
    ]
    for label, d in (("Cleaned data", cleaned.clean_df), ("Excluded rows", cleaned.excluded_df)):
        if len(d) > MAX_SHEET_ROWS:
            notes.append(f"Sheet '{label}' shows only the first {MAX_SHEET_ROWS:,} of {len(d):,} rows. "
                         "Use the CSV download for all rows.")

    buf = io.BytesIO()
    wb = xlsxwriter.Workbook(buf, {"in_memory": True, "strings_to_formulas": False,
                                   "strings_to_urls": False, "nan_inf_to_errors": True})
    wb.set_properties({"title": "Weekly Sales Report", "comments": "Generated by the Weekly Sales Report app"})
    fm = _formats(wb)
    names = ["Summary", "Charts", "Weekly", "Daily", "Top products", "Countries",
             "Week comparison", "Data quality", "Cleaning log", "Cleaned data", "Excluded rows"]
    ws = {n: wb.add_worksheet(n) for n in names}

    # ---- Summary ----
    s = ws["Summary"]
    s.hide_gridlines(2)
    s.set_column(0, 0, 36)
    s.set_column(1, 1, 20)
    s.set_column(2, 2, 95)
    s.write_string(0, 0, "Weekly Sales Report", fm["title"])
    _para(s, 1, source_label, fm["note"])
    dmin, dmax = k["date_min"], k["date_max"]
    period = "n/a" if dmin is None else f"{dmin:%Y-%m-%d} to {dmax:%Y-%m-%d}"
    r = 3
    for label, value in (("Generated", f"{datetime.now():%Y-%m-%d %H:%M}"), ("Period in the data", period),
                         ("Filters applied", filters_text), ("Rows in analysed data", f"{len(view):,}")):
        s.write_string(r, 0, label, fm["bold"])
        s.write_string(r, 1, value, fm["plain"])
        r += 1

    r = _h2(s, r + 1, "Key figures", fm)
    for j, h in enumerate(("Metric", "Value", "How it is calculated")):
        s.write_string(r, j, h, fm["head"])
    r += 1
    for label, key, kind, text in KPI_ROWS:
        s.write_string(r, 0, label, fm["plain"])
        v = k[key]
        if v is None:
            s.write_string(r, 1, "n/a", fm["plain"])
        else:
            s.write_number(r, 1, v, fm[kind])
        s.write_string(r, 2, text, fm["plain"])
        r += 1

    r = _h2(s, r + 1, "Reported separately (not included in sales)", fm)
    npt = k["non_product_totals"]
    for label, v, kind, text in (
        ("Shipping charged", npt["shipping"], "money", "Postage and carriage lines."),
        ("Fees", npt["fee"], "money", "Marketplace, bank and commission lines."),
        ("Manual entries", npt["manual"], "money", "Manual and adjustment codes."),
        ("Adjustments", npt["adjustment"], "money", "Invoices with a non-standard number format."),
        ("Test rows", npt["test"], "money", "Rows with test product codes."),
        ("Rows needing review", k["rows_needing_review"], "int", "Rows that fit no rule clearly. Kept, zero revenue."),
    ):
        s.write_string(r, 0, label, fm["plain"])
        s.write_number(r, 1, v, fm[kind])
        s.write_string(r, 2, text, fm["plain"])
        r += 1

    r = _h2(s, r + 1, "What the data shows", fm)
    if observations:
        for line in observations:
            r = _para(s, r, "• " + line, fm["text"])
    else:
        r = _para(s, r, "Not enough sales data for observations.", fm["note"])

    r = _h2(s, r + 1, "Recommendations (data handling)", fm)
    r = _para(s, r, "Each item follows from a check on this file. They are not business advice.", fm["note"])
    if recs:
        for line in recs:
            r = _para(s, r, "• " + line, fm["text"])
    else:
        r = _para(s, r, "No data issues needing follow-up were found.", fm["text"])

    r = _h2(s, r + 1, "Notes and limits", fm)
    for line in notes:
        r = _para(s, r, "• " + line, fm["text"])

    # ---- Metric sheets ----
    _write_df(ws["Weekly"], wk, fm, headers=NICE)
    _write_df(ws["Daily"], dy, fm, headers=NICE)
    _write_df(ws["Top products"], top, fm, headers=NICE)
    if ctry is None:
        ws["Countries"].write_string(0, 0, "No country column in this file.", fm["note"])
    else:
        _write_df(ws["Countries"], ctry, fm, headers=NICE)

    # ---- Week comparison ----
    wc = ws["Week comparison"]
    if comp is None:
        wc.write_string(0, 0, "Week comparison needs at least two weeks of data in the selected range.", fm["note"])
    else:
        wc.set_column(0, 0, 26)
        wc.set_column(1, 4, 18)
        wc.write_string(0, 0, f"Week of {comp['current_week']:%d %b %Y} compared with week of "
                              f"{comp['previous_week']:%d %b %Y} (weeks run Monday to Sunday)", fm["bold"])
        if not (comp["current_complete"] and comp["previous_complete"]):
            wc.write_string(1, 0, "One of the two weeks is not fully covered by the data, so the comparison may be unfair.",
                            fm["note"])
        for j, h in enumerate(("Metric", "Previous week", "Current week", "Change", "% change")):
            wc.write_string(3, j, h, fm["head"])
        pretty = {"gross_sales": "Gross sales", "net_sales": "Net sales", "orders": "Orders",
                  "avg_order_value": "Avg order value", "units_sold": "Units sold"}
        for i, rec in enumerate(comp["table"].itertuples(index=False), start=4):
            kind = "int" if rec.metric in ("orders", "units_sold") else "money"
            wc.write_string(i, 0, pretty[rec.metric], fm["plain"])
            for j, v in enumerate((rec.previous, rec.current, rec.change)):
                _num(wc, i, 1 + j, v, fm[kind], fm)
            _num(wc, i, 4, rec.pct_change, fm["pct"], fm)

    # ---- Data quality ----
    dq = ws["Data quality"]
    dq.write_string(0, 0, "Findings describe the whole upload, before any filters.", fm["note"])
    if quality.findings:
        fdf = pd.DataFrame([vars(f) for f in quality.findings])
        _write_df(dq, fdf, fm, row=2, headers={"check": "Check", "severity": "Severity",
                                               "count": "Rows", "message": "What it means"})
    else:
        dq.write_string(2, 0, "No data-quality issues found.", fm["plain"])

    # ---- Cleaning log ----
    cl = ws["Cleaning log"]
    cl.set_column(0, 0, 40)
    cl.set_column(1, 3, 18)
    cl.set_column(4, 4, 80)
    sm, di = cleaned.summary, cleaned.summary["duplicate_impact"]
    cl.write_string(0, 0, "Cleaning log", fm["title"])
    cl.write_string(2, 0, f"Rows before: {sm['rows_before']:,} | kept: {sm['rows_kept']:,} | "
                          f"excluded: {sm['rows_excluded']:,}", fm["bold"])
    cl.write_string(3, 0, f"Exact duplicates: {di['rows']:,} rows worth {di['gross_sales_impact']:,.2f} gross sales. "
                          f"{'Excluded.' if sm['duplicates_excluded'] else 'Kept (not excluded).'}", fm["plain"])
    r = 5
    cl.write_string(r, 0, "Before and after cleaning", fm["h2"])
    r += 1
    for j, h in enumerate(("Metric", "Before", "After", "Change")):
        cl.write_string(r, j, h, fm["head"])
    r += 1
    for name, rec in cleaned.before_after.iterrows():
        fmt = fm["money"] if name == "Gross sales" else fm["int"]
        cl.write_string(r, 0, str(name), fm["plain"])
        for j, c in enumerate(("Before", "After", "Change")):
            _num(cl, r, 1 + j, float(rec[c]), fmt, fm)
        r += 1
    r += 1
    cl.write_string(r, 0, "Exclusion rules", fm["h2"])
    audit = cleaned.audit[["reason", "applied", "rows", "gross_sales_impact", "rule"]]
    r, _ = _write_df(cl, audit, fm, row=r + 1, table=False,
                     headers={"reason": "Reason", "applied": "Applied", "rows": "Rows",
                              "gross_sales_impact": "Gross sales impact", "rule": "Rule"})
    if not cleaned.changes.empty:
        r += 1
        cl.write_string(r, 0, "Tidy-ups on kept rows", fm["h2"])
        _write_df(cl, cleaned.changes, fm, row=r + 1, table=False,
                  headers={"change": "Change", "rows": "Rows", "note": "Note"})

    # ---- Data sheets ----
    _write_df(ws["Cleaned data"], export_columns(cleaned.clean_df), fm, cap=MAX_SHEET_ROWS)
    _write_df(ws["Excluded rows"], export_columns(cleaned.excluded_df), fm, cap=MAX_SHEET_ROWS)

    # ---- Charts ----
    chs = ws["Charts"]
    if len(wk):
        n = len(wk)
        col = wb.add_chart({"type": "column"})
        col.add_series({"name": "Gross sales", "categories": ["Weekly", 1, 0, n, 0],
                        "values": ["Weekly", 1, 1, n, 1], "fill": {"color": NAVY}})
        line = wb.add_chart({"type": "line"})
        line.add_series({"name": "Net sales", "categories": ["Weekly", 1, 0, n, 0],
                         "values": ["Weekly", 1, 4, n, 4], "line": {"color": ORANGE, "width": 2.5},
                         "marker": {"type": "circle", "size": 6}})
        col.combine(line)
        col.set_title({"name": "Weekly sales"})
        col.set_x_axis({"text_axis": True, "num_format": "dd mmm"})
        col.set_y_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": "#E6E6E6"}}})
        col.set_legend({"position": "bottom"})
        col.set_size({"width": 760, "height": 380})
        chs.write_string(0, 0, "Weeks with 'Complete week' = FALSE on the Weekly sheet are not fully covered by the data.",
                         fm["note"])
        chs.insert_chart("A3", col)
    else:
        chs.write_string(0, 0, "No weekly data to chart.", fm["note"])
    if len(top):
        bar = wb.add_chart({"type": "bar"})
        bar.add_series({"name": "Net sales", "categories": ["Top products", 1, 1, len(top), 1],
                        "values": ["Top products", 1, 4, len(top), 4], "fill": {"color": NAVY}})
        bar.set_title({"name": "Top products by net sales"})
        bar.set_y_axis({"reverse": True})
        bar.set_x_axis({"num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": "#E6E6E6"}}})
        bar.set_legend({"none": True})
        bar.set_size({"width": 760, "height": 460})
        chs.insert_chart("A24", bar)

    wb.close()
    return buf.getvalue()

def audit_log_df(quality, cleaned) -> pd.DataFrame:
    """One table with everything the cleaning step did and found. For the Audit Log download."""
    s, di = cleaned.summary, cleaned.summary["duplicate_impact"]
    rows = [
        ("Summary", "Rows received", s["rows_before"], ""),
        ("Summary", "Rows used for reporting", s["rows_kept"], ""),
        ("Summary", "Rows excluded", s["rows_excluded"], ""),
        ("Duplicate impact", "Exact duplicate rows detected", di["rows"],
         f"Gross sales effect {di['gross_sales_impact']:,.2f}. "
         + ("Excluded." if s["duplicates_excluded"] else "Kept (not excluded).")),
    ]
    for _, a in cleaned.audit.iterrows():
        rows.append(("Exclusion rule", a["reason"], int(a["rows"]),
                     f"{a['rule']} Applied: {bool(a['applied'])}. Gross sales impact {a['gross_sales_impact']:,.2f}."))
    for _, c in cleaned.changes.iterrows():
        rows.append(("Tidy-up on kept rows", c["change"], int(c["rows"]), c["note"]))
    for f in quality.findings:
        rows.append(("Data quality finding", f.check, int(f.count), f"[{f.severity}] {f.message}"))
    return pd.DataFrame(rows, columns=["section", "item", "rows", "detail"])

def audit_log_df(quality, cleaned) -> pd.DataFrame:
    """One table with everything the cleaning step did and found. For the Audit Log download."""
    s, di = cleaned.summary, cleaned.summary["duplicate_impact"]
    rows = [
        ("Summary", "Rows received", s["rows_before"], ""),
        ("Summary", "Rows used for reporting", s["rows_kept"], ""),
        ("Summary", "Rows excluded", s["rows_excluded"], ""),
        ("Duplicate impact", "Exact duplicate rows detected", di["rows"],
         f"Gross sales effect {di['gross_sales_impact']:,.2f}. "
         + ("Excluded." if s["duplicates_excluded"] else "Kept (not excluded).")),
    ]
    for _, a in cleaned.audit.iterrows():
        rows.append(("Exclusion rule", a["reason"], int(a["rows"]),
                     f"{a['rule']} Applied: {bool(a['applied'])}. Gross sales impact {a['gross_sales_impact']:,.2f}."))
    for _, c in cleaned.changes.iterrows():
        rows.append(("Tidy-up on kept rows", c["change"], int(c["rows"]), c["note"]))
    for f in quality.findings:
        rows.append(("Data quality finding", f.check, int(f.count), f"[{f.severity}] {f.message}"))
    return pd.DataFrame(rows, columns=["section", "item", "rows", "detail"])