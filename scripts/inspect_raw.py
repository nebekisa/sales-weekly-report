from pathlib import Path
import pandas as pd

folder = Path("data/private")
files = list(folder.glob("*.xlsx")) + list(folder.glob("*.xls"))
if not files:
    raise SystemExit("No Excel file found in data/private")
path = files[0]
print("Reading:", path.name, "(can take several minutes, please wait)")

sheets = pd.read_excel(path, sheet_name=None, dtype={"Invoice": str, "StockCode": str})
print("\n=== SHEETS ===")
for name, d in sheets.items():
    print(name, d.shape)

df = pd.concat(sheets.values(), ignore_index=True)
print("\n=== COLUMNS AND TYPES ===")
print(df.dtypes)
print("\n=== MISSING VALUES ===")
print(df.isna().sum())
print("\n=== BASIC CHECKS ===")
print("Total rows:", len(df))
print("Exact duplicate rows:", int(df.duplicated().sum()))
print("Date range:", df["InvoiceDate"].min(), "to", df["InvoiceDate"].max())
print("Cancellation invoices (start with C):", int(df["Invoice"].str.startswith("C", na=False).sum()))
print("Quantity <= 0:", int((df["Quantity"] <= 0).sum()))
print("Price == 0:", int((df["Price"] == 0).sum()))
print("Price < 0:", int((df["Price"] < 0).sum()))
print("Max quantity:", df["Quantity"].max(), "| Min quantity:", df["Quantity"].min())
print("\n=== NON-STANDARD STOCK CODES (not starting with 5 digits) ===")
odd = df[~df["StockCode"].str.match(r"^\d{5}", na=False)]
print(odd["StockCode"].value_counts().head(15))
print("\n=== TOP 5 COUNTRIES ===")
print(df["Country"].value_counts().head(5))
print("\n=== SAMPLE ROWS ===")
print(df.head(5).to_string())

out = folder / "online_retail_raw.csv"
df.to_csv(out, index=False)
print("\nSaved CSV copy:", out)
