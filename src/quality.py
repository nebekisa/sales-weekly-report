"""Classify rows and measure data quality. Never modifies or removes data."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

SHIPPING = {"POST", "DOT", "C2"}
DISCOUNT = {"D"}
FEE = {"AMAZONFEE", "BANK CHARGES", "CRUK"}
MANUAL = {"M", "B", "ADJUST", "ADJUST2", "S"}
VALID_INVOICE = re.compile(r"^C?\d{6}$")


@dataclass
class Finding:
    check: str
    severity: str  # "info", "warning", "error"
    count: int
    message: str


@dataclass
class QualityResult:
    df: pd.DataFrame  # original columns plus added analysis columns
    findings: list[Finding] = field(default_factory=list)
    summary: dict = field(default_factory=dict)


def _classify(inv: str, code: str, qty: float, price: float) -> str:
    if pd.isna(qty) or pd.isna(price) or inv == "" or code == "":
        return "needs_review"
    if not VALID_INVOICE.match(inv):
        return "adjustment"
    c = code.strip().upper()
    if c in SHIPPING:
        return "shipping"
    if c in DISCOUNT:
        return "discount"
    if c in FEE:
        return "fee"
    if c in MANUAL:
        return "manual"
    if c.startswith("TEST"):
        return "test"
    if inv.upper().startswith("C"):
        return "cancellation" if qty < 0 else "needs_review"
    if qty <= 0:
        return "stock_adjustment"
    if price > 0:
        return "sale"
    return "needs_review"


def analyze(df: pd.DataFrame, mapping: dict[str, str]) -> QualityResult:
    """Add analysis columns and return findings. `df` is the text DataFrame from ingest."""
    out = df.copy()
    col = lambda k: mapping.get(k)  # noqa: E731

    inv = out[col("invoice")].fillna("").astype(str).str.strip()
    code = out[col("product_id")].fillna("").astype(str).str.strip()
    qty = pd.to_numeric(out[col("quantity")], errors="coerce")
    price = pd.to_numeric(out[col("price")], errors="coerce")
    dates = pd.to_datetime(out[col("date")], errors="coerce")

    out["qty_num"] = qty
    out["price_num"] = price
    out["date_parsed"] = dates
    out["amount"] = qty * price
    out["row_type"] = [_classify(i, c, q, p) for i, c, q, p in zip(inv, code, qty, price)]
    out["is_duplicate"] = df.duplicated(keep="first")

    sale = out["row_type"] == "sale"
    out["is_suspicious"] = False
    threshold_qty = threshold_amt = None
    if sale.sum() >= 100:
        threshold_qty = out.loc[sale, "qty_num"].quantile(0.999)
        threshold_amt = out.loc[sale, "amount"].quantile(0.999)
        out["is_suspicious"] = sale & ((out["qty_num"] > threshold_qty) | (out["amount"] > threshold_amt))

    n = len(out)
    f: list[Finding] = []

    def add(check, severity, count, message):
        if count > 0:
            f.append(Finding(check, severity, int(count), message))

    add("unparseable_quantity", "error", qty.isna().sum(), "Quantity is missing or not a number.")
    add("unparseable_price", "error", price.isna().sum(), "Price is missing or not a number.")
    add("invalid_date", "error", dates.isna().sum(), "Date is missing or could not be read.")
    add("missing_invoice", "error", (inv == "").sum(), "Invoice number is missing.")
    add("missing_product_code", "error", (code == "").sum(), "Product code is missing.")
    add("duplicates", "warning", out["is_duplicate"].sum(),
        "Exact duplicate rows (first copy not counted). Kept: you choose whether to exclude them.")
    add("negative_price", "warning", (price < 0).sum(), "Negative prices (usually adjustments).")
    add("zero_price", "info", (price == 0).sum(), "Zero-price rows add no revenue.")
    add("stock_adjustments", "info", (out["row_type"] == "stock_adjustment").sum(),
        "Rows with zero or negative quantity that are not cancellations. Excluded from sales.")
    add("needs_review", "warning", (out["row_type"] == "needs_review").sum(),
        "Rows that fit no rule clearly. Kept, flagged, zero revenue.")
    add("suspicious_values", "warning", out["is_suspicious"].sum(),
        "Sale rows with very large quantity or amount (above the 99.9th percentile). Kept: please verify.")
    add("non_product_rows", "info", out["row_type"].isin(["shipping", "discount", "fee", "manual", "test", "adjustment"]).sum(),
        "Shipping, discounts, fees, manual or test rows. Reported separately, not product sales.")

    if col("customer"):
        missing_cust = out[col("customer")].isna() | (out[col("customer")].astype(str).str.strip() == "")
        add("missing_customer", "info", missing_cust.sum(),
            "Rows without a customer ID. Kept. Customer metrics use known customers only.")
    if col("description"):
        add("missing_description", "info", out[col("description")].isna().sum(), "Rows without a product description.")

    # Same product code with several descriptions (informational)
    if col("description"):
        nd = out.loc[sale].groupby(code[sale])[col("description")].nunique()
        add("inconsistent_descriptions", "info", (nd > 1).sum(),
            "Product codes with more than one description on sale rows. Most frequent name is used.")

    # Optional total column: compare with Quantity x Price instead of trusting it
    if col("total"):
        total = pd.to_numeric(out[col("total")], errors="coerce")
        mismatch = (total - out["amount"]).abs() > 0.01
        add("total_mismatch", "warning", (mismatch & total.notna() & out["amount"].notna()).sum(),
            "Supplied total differs from Quantity x Price. We use Quantity x Price.")

    summary = {
        "rows": n,
        "row_types": out["row_type"].value_counts().to_dict(),
        "date_min": dates.min(),
        "date_max": dates.max(),
        "suspicious_qty_threshold": threshold_qty,
        "suspicious_amount_threshold": threshold_amt,
    }
    return QualityResult(df=out, findings=f, summary=summary)
