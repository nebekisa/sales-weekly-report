"""Build the analysis-ready dataset. Never modifies its input or the original upload.

Exclusions are visible rules with reason codes. Nothing is deleted:
every row ends up in either clean_df or excluded_df.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

REASON_UNPARSEABLE = "unparseable_value"
REASON_DUPLICATE = "exact_duplicate"

RULES = {
    REASON_UNPARSEABLE: "Quantity, price or date unreadable, or invoice/product code missing. Always excluded.",
    REASON_DUPLICATE: "Repeat of an identical earlier row (first copy kept). Only when switched on.",
}


@dataclass
class CleanResult:
    clean_df: pd.DataFrame      # analysis-ready rows
    excluded_df: pd.DataFrame   # every excluded row, with exclusion_reason
    audit: pd.DataFrame         # one line per exclusion rule: rows and gross sales impact
    before_after: pd.DataFrame  # key numbers before and after cleaning
    changes: pd.DataFrame       # text/ID tidy-ups applied to rows that were kept
    summary: dict


def _text(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def _impact(d: pd.DataFrame) -> dict:
    sales = d[d["row_type"] == "sale"]
    return {
        "rows": int(len(d)),
        "sale_rows": int(len(sales)),
        "gross_sales_impact": round(float(sales["amount"].sum()), 2),
    }


def _most_frequent(d: pd.DataFrame) -> pd.Series:
    counts = d.groupby(["code", "desc"]).size().reset_index(name="n")
    counts = counts.sort_values(["code", "n", "desc"], ascending=[True, False, True])
    return counts.drop_duplicates("code").set_index("code")["desc"]


def _metrics(d: pd.DataFrame, invoice_col: str) -> dict:
    sale = d[d["row_type"] == "sale"]
    return {
        "Rows": int(len(d)),
        "Sale rows": int(len(sale)),
        "Gross sales": round(float(sale["amount"].sum()), 2),
        "Orders (invoices with a sale row)": int(_text(sale[invoice_col]).nunique()),
        "Exact duplicate rows": int(d["is_duplicate"].sum()),
        "Rows without customer ID": int(d["customer_id"].isna().sum()),
        "Rows needing review": int((d["row_type"] == "needs_review").sum()),
    }


def clean(analyzed: pd.DataFrame, mapping: dict[str, str], exclude_duplicates: bool = False) -> CleanResult:
    """`analyzed` is QualityResult.df. Returns a CleanResult; the input is not modified."""
    out = analyzed.copy()
    icol, pcol = mapping["invoice"], mapping["product_id"]
    inv, code = _text(out[icol]), _text(out[pcol])
    changes: list[dict] = []

    # --- Customer ID: text, no ".0" suffix, blanks stay missing (never invented) ---
    ccol = mapping.get("customer")
    if ccol:
        raw = _text(out[ccol])
        new = raw.str.replace(r"\.0+$", "", regex=True)
        n = int(((raw != "") & (raw != new)).sum())
        out["customer_id"] = new.where(new != "", np.nan)
        if n:
            changes.append({"change": "customer_id_suffix_removed", "rows": n,
                            "note": "Customer IDs such as 13085.0 written as 13085. Original column unchanged."})
    else:
        out["customer_id"] = np.nan

    # --- Product display name: most frequent description per product code ---
    dcol = mapping.get("description")
    if dcol:
        raw_desc = out[dcol].fillna("").astype(str)
        desc = raw_desc.str.strip().str.replace(r"\s+", " ", regex=True)
        tidied = int(((raw_desc != "") & (raw_desc != desc)).sum())
        desc = desc.where(desc != "", np.nan)
        base = pd.DataFrame({"code": code, "desc": desc, "is_sale": out["row_type"] == "sale"}).dropna(subset=["desc"])
        name_map = _most_frequent(base[base["is_sale"]]).combine_first(_most_frequent(base))
        out["product_name"] = code.map(name_map)
        standardized = int((desc.notna() & out["product_name"].notna() & (desc != out["product_name"])).sum())
        filled = int((desc.isna() & out["product_name"].notna()).sum())
        if tidied:
            changes.append({"change": "description_whitespace_tidied", "rows": tidied,
                            "note": "Extra spaces trimmed when building product_name."})
        if standardized:
            changes.append({"change": "product_name_standardized", "rows": standardized,
                            "note": "Row's description differs from the most frequent name for its product code."})
        if filled:
            changes.append({"change": "product_name_filled_from_code", "rows": filled,
                            "note": "Row had no description; display name taken from other rows with the same code. Original Description left empty."})
    else:
        out["product_name"] = np.nan

    # --- Exclusion rules (one reason per row; unparseable wins over duplicate) ---
    unparseable = (out["qty_num"].isna() | out["price_num"].isna() | out["date_parsed"].isna()
                   | (inv == "") | (code == ""))
    dup_candidates = out["is_duplicate"] & ~unparseable

    reason = pd.Series(pd.NA, index=out.index, dtype="object")
    reason.loc[unparseable] = REASON_UNPARSEABLE
    if exclude_duplicates:
        reason.loc[dup_candidates] = REASON_DUPLICATE
    excluded_mask = reason.notna()

    clean_df = out[~excluded_mask].copy()
    excluded_df = out[excluded_mask].copy()
    excluded_df["exclusion_reason"] = reason[excluded_mask]

    if len(clean_df) + len(excluded_df) != len(out):
        raise ValueError("Internal error: rows_before != rows_kept + rows_excluded.")

    # --- Audit table ---
    audit_rows = []
    for key, applied in ((REASON_UNPARSEABLE, True), (REASON_DUPLICATE, exclude_duplicates)):
        imp = _impact(excluded_df[excluded_df["exclusion_reason"] == key])
        audit_rows.append({"reason": key, "applied": applied, "rule": RULES[key], **imp})
    audit = pd.DataFrame(audit_rows)

    # --- Before / after ---
    ba = pd.DataFrame({"Before": pd.Series(_metrics(out, icol), dtype=object),
                       "After": pd.Series(_metrics(clean_df, icol), dtype=object)})
    ba["Change"] = (ba["After"] - ba["Before"]).map(lambda v: round(v, 2))

    summary = {
        "rows_before": int(len(out)),
        "rows_kept": int(len(clean_df)),
        "rows_excluded": int(len(excluded_df)),
        "balanced": True,
        "duplicates_excluded": bool(exclude_duplicates),
        "duplicate_impact": _impact(out[dup_candidates]),  # reported even when exclusion is off
    }
    return CleanResult(
        clean_df=clean_df, excluded_df=excluded_df, audit=audit, before_after=ba,
        changes=pd.DataFrame(changes, columns=["change", "rows", "note"]), summary=summary,
    )
