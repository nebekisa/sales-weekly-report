"""Read uploaded CSV/Excel files and recognise column names.

Everything is read as text so the original data is preserved exactly.
Type conversion happens later, in the cleaning step, where failures are counted.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

MAX_FILE_MB = 50
SUPPORTED_EXTENSIONS = (".csv", ".xlsx")

REQUIRED = ["invoice", "product_id", "quantity", "date", "price"]

ALIASES = {
    "invoice": ["invoice", "invoiceno", "orderid", "ordernumber"],
    "product_id": ["stockcode", "sku", "productid", "itemcode"],
    "description": ["description", "productname", "item", "title"],
    "quantity": ["quantity", "qty", "units"],
    "date": ["invoicedate", "date", "orderdate", "createdat"],
    "price": ["price", "unitprice", "itemprice"],
    "customer": ["customerid", "customer"],
    "country": ["country", "region", "shipcountry"],
    "category": ["category"],
    "discount": ["discount"],
    "refund": ["refund"],
    "total": ["total", "amount"],
}


UPLOADED_SUFFIX = " (uploaded)"

# Columns the pipeline creates. An uploaded column with one of these exact names is renamed.
RESERVED_COLUMNS = {
    "qty_num", "price_num", "date_parsed", "amount", "row_type", "is_duplicate",
    "is_suspicious", "customer_id", "product_name", "exclusion_reason",
}


class IngestError(Exception):
    """A problem with the uploaded file, written for end users."""


@dataclass
class IngestResult:
    df: pd.DataFrame
    notes: list[str] = field(default_factory=list)


@dataclass
class ColumnMapping:
    mapping: dict[str, str]  # canonical name -> column name in the file
    missing_required: list[str]
    ambiguous: dict[str, list[str]]  # canonical name -> candidate columns

    @property
    def ok(self) -> bool:
        return not self.missing_required and not self.ambiguous


def _norm(name: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _read_csv(raw: bytes) -> pd.DataFrame:
    text = _decode(raw)
    try:
        delimiter = csv.Sniffer().sniff(text[:5000], delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","
    try:
        return pd.read_csv(
            io.StringIO(text), sep=delimiter, dtype=str,
            keep_default_na=False, na_values=[""],
        )
    except pd.errors.EmptyDataError:
        raise IngestError("The file has no data.")
    except pd.errors.ParserError as exc:
        raise IngestError(f"The file could not be parsed as CSV: {exc}")


def _read_excel(raw: bytes) -> tuple[pd.DataFrame, list[str]]:
    try:
        sheets = pd.read_excel(
            io.BytesIO(raw), sheet_name=None, dtype=str,
            keep_default_na=False, na_values=[""],
        )
    except Exception:
        raise IngestError(
            "The Excel file could not be read. It may be corrupt, password-protected, "
            "or not a real .xlsx file."
        )
    sheets = {name: d for name, d in sheets.items() if len(d.columns) > 0}
    if not sheets:
        raise IngestError("The Excel file has no data.")

    names = list(sheets)
    first = sheets[names[0]]
    keep, notes = [], []
    for name in names:
        d = sheets[name]
        if set(d.columns) == set(first.columns):
            keep.append(d)
            notes.append(f"Sheet '{name}': {len(d):,} rows")
        else:
            notes.append(f"Sheet '{name}' skipped: its columns differ from the first sheet.")
    return pd.concat(keep, ignore_index=True), notes


def _protect_reserved(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Rename uploaded columns that clash with analysis column names. Data is untouched."""
    taken, new_cols, notes = set(df.columns), [], []
    for c in df.columns:
        if c in RESERVED_COLUMNS:
            new = f"{c}{UPLOADED_SUFFIX}"
            while new in taken:
                new += "_"
            taken.add(new)
            notes.append(f"Your column '{c}' shares a name with an internal analysis column. "
                         f"It was kept and renamed '{new}'.")
            new_cols.append(new)
        else:
            new_cols.append(c)
    out = df.copy()
    out.columns = new_cols
    return out, notes


def read_upload(file, filename: str) -> IngestResult:
    """Read an uploaded file (file-like object or path) into a text DataFrame."""
    ext = Path(filename).suffix.lower()
    if ext == ".xls":
        raise IngestError("Old .xls files are not supported. Please save the file as .xlsx or .csv.")
    if ext not in SUPPORTED_EXTENSIONS:
        raise IngestError("Unsupported file type. Please upload a .csv or .xlsx file.")

    raw = file.read() if hasattr(file, "read") else Path(file).read_bytes()
    if not raw:
        raise IngestError("The file is empty.")
    if len(raw) > MAX_FILE_MB * 1024 * 1024:
        raise IngestError(f"The file is larger than {MAX_FILE_MB} MB.")

    notes: list[str] = []
    if ext == ".csv":
        df = _read_csv(raw)
    else:
        df, notes = _read_excel(raw)

    df.columns = [str(c).strip() for c in df.columns]
    df, rename_notes = _protect_reserved(df)
    notes.extend(rename_notes)
    before = len(df)
    df = df.dropna(how="all").reset_index(drop=True)
    if before - len(df):
        notes.append(f"{before - len(df):,} completely blank rows were ignored (counted, not hidden).")
    if df.empty:
        raise IngestError("The file has column headers but no data rows.")
    return IngestResult(df=df, notes=notes)


def detect_columns(df: pd.DataFrame) -> ColumnMapping:
    """Match file columns to canonical names using the alias table."""
    mapping: dict[str, str] = {}
    ambiguous: dict[str, list[str]] = {}
    for canonical, aliases in ALIASES.items():
        candidates = [c for c in df.columns if _norm(str(c).removesuffix(UPLOADED_SUFFIX)) in aliases]
        if len(candidates) == 1:
            mapping[canonical] = candidates[0]
        elif len(candidates) > 1:
            ambiguous[canonical] = candidates
    missing = [c for c in REQUIRED if c not in mapping and c not in ambiguous]
    return ColumnMapping(mapping=mapping, missing_required=missing, ambiguous=ambiguous)
