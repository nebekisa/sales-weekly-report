import pandas as pd

df = pd.read_csv("data/private/online_retail_raw.csv",
                 dtype={"Invoice": str, "StockCode": str}, parse_dates=["InvoiceDate"])
df["is_cancel"] = df["Invoice"].str.startswith("C", na=False)
df["amount"] = df["Quantity"] * df["Price"]
df["dup"] = df.duplicated(keep="first")
std = df["StockCode"].str.match(r"^\d{5}[A-Za-z]*$", na=False)

print("=== 1. Invoice number patterns (digits shown as 9) ===")
print(df["Invoice"].str.replace(r"\d", "9", regex=True).value_counts().to_string())

print("\n=== 2. Duplicates: overlap window vs elsewhere ===")
win = (df["InvoiceDate"] >= "2010-12-01") & (df["InvoiceDate"] < "2010-12-10")
print("Rows in 2010-12-01 to 2010-12-09:", int(win.sum()))
print("Duplicates inside that window:", int((df["dup"] & win).sum()))
print("Duplicates elsewhere:", int((df["dup"] & ~win).sum()))
print("Examples elsewhere:")
print(df[df["dup"] & ~win][["Invoice", "StockCode", "Quantity", "Price", "InvoiceDate"]].head(5).to_string())

print("\n=== 3. Gross sales effect of duplicates (draft product rule) ===")
sale = std & ~df["is_cancel"] & (df["Quantity"] > 0) & (df["Price"] > 0)
print("All rows:", round(df.loc[sale, "amount"].sum(), 2))
print("Exact duplicates removed:", round(df.loc[sale & ~df["dup"], "amount"].sum(), 2))

print("\n=== 4. Non-standard stock codes, ranked by absolute amount ===")
g = df[~std].groupby("StockCode").agg(
    rows=("Invoice", "size"),
    amount=("amount", "sum"),
    example=("Description", lambda s: str(s.dropna().iloc[0])[:30] if s.notna().any() else ""))
g["amount"] = g["amount"].round(0)
print("Distinct non-standard codes:", len(g))
print(g.reindex(g["amount"].abs().sort_values(ascending=False).index).head(30).to_string())

print("\n=== 5. Weekly profile (Monday-Sunday) ===")
df["week"] = df["InvoiceDate"].dt.to_period("W-SUN").dt.start_time
w = df.groupby("week").agg(
    rows=("Invoice", "size"),
    invoices=("Invoice", "nunique"),
    cancel_rows=("is_cancel", "sum"),
    dup_rows=("dup", "sum"),
    missing_cust_pct=("Customer ID", lambda s: round(s.isna().mean() * 100, 1)),
    max_abs_qty=("Quantity", lambda s: int(s.abs().max())))
w.index = w.index.strftime("%Y-%m-%d")
print(w.to_string())
