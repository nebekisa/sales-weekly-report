import os
import pandas as pd

df = pd.read_csv("data/private/online_retail_raw.csv",
                 dtype={"Invoice": str, "StockCode": str}, parse_dates=["InvoiceDate"])

demo = df[(df["InvoiceDate"] >= "2010-02-01") & (df["InvoiceDate"] < "2010-02-15")].copy()

multi = demo.groupby("Invoice")["InvoiceDate"].nunique()
print("Invoices split across timestamps (should be 0 or tiny):", int((multi > 1).sum()))

demo.to_csv("data/sample_sales.csv", index=False)
print("Saved data/sample_sales.csv | size KB:", round(os.path.getsize("data/sample_sales.csv") / 1024))

print("\n=== DEMO SLICE SUMMARY ===")
print("Rows:", len(demo), "| Invoices:", demo["Invoice"].nunique())
print("Date range:", demo["InvoiceDate"].min(), "to", demo["InvoiceDate"].max())
print("Cancellation rows:", int(demo["Invoice"].str.startswith("C").sum()))
print("Exact duplicate rows:", int(demo.duplicated().sum()))
print("Missing Customer ID %:", round(demo["Customer ID"].isna().mean() * 100, 1))
print("Missing Description:", int(demo["Description"].isna().sum()))
print("Max abs quantity:", int(demo["Quantity"].abs().max()))
std = demo["StockCode"].str.match(r"^\d{5}[A-Za-z]*$", na=False)
print("Non-standard codes in slice:", demo.loc[~std, "StockCode"].value_counts().to_dict())

print("\n=== REMAINING NON-STANDARD CODES IN FULL DATA (rank 31+) ===")
full_std = df["StockCode"].str.match(r"^\d{5}[A-Za-z]*$", na=False)
df["amount"] = df["Quantity"] * df["Price"]
g = df[~full_std].groupby("StockCode").agg(
    rows=("Invoice", "size"),
    amount=("amount", "sum"),
    example=("Description", lambda s: str(s.dropna().iloc[0])[:35] if s.notna().any() else ""))
g["amount"] = g["amount"].round(0)
g = g.reindex(g["amount"].abs().sort_values(ascending=False).index)
print(g.iloc[30:].to_string())
