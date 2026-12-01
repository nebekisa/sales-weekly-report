import pandas as pd

df = pd.read_csv("data/private/online_retail_raw.csv",
                 dtype={"Invoice": str, "StockCode": str}, parse_dates=["InvoiceDate"])
df["is_cancel"] = df["Invoice"].str.startswith("C", na=False)
df["amount"] = df["Quantity"] * df["Price"]
df["month"] = df["InvoiceDate"].dt.to_period("M")

print("=== 1. Rows per month ===")
print(df.groupby("month").size().to_string())

dup = df.duplicated(keep="first")
print("\n=== 2. Duplicate rows per month (are they clustered?) ===")
print(df[dup].groupby("month").size().to_string())

print("\n=== 3. Non-C rows with Quantity <= 0 ===")
sub = df[~df["is_cancel"] & (df["Quantity"] <= 0)]
print("Count:", len(sub))
print("Price == 0:", int((sub["Price"] == 0).sum()), "| Missing Description:", int(sub["Description"].isna().sum()))
print(sub[["Invoice", "StockCode", "Description", "Quantity", "Price"]].head(8).to_string())

print("\n=== 4. C invoices with Quantity > 0 ===")
print(int((df["is_cancel"] & (df["Quantity"] > 0)).sum()))

print("\n=== 5. Negative price rows ===")
print(df[df["Price"] < 0][["Invoice", "StockCode", "Description", "Quantity", "Price"]].to_string())

print("\n=== 6. Largest absolute quantities ===")
big = df.reindex(df["Quantity"].abs().sort_values(ascending=False).index).head(6)
print(big[["Invoice", "StockCode", "Description", "Quantity", "Price", "InvoiceDate"]].to_string())

print("\n=== 7. Stock codes with more than one description ===")
nd = df.groupby("StockCode")["Description"].nunique()
print("Count:", int((nd > 1).sum()), "of", len(nd))

print("\n=== 8. Rough KPI preview (UNVERIFIED, draft rules) ===")
prod = df[df["StockCode"].str.match(r"^\d{5}[A-Za-z]*$", na=False)]
gross = prod[~prod["is_cancel"] & (prod["Quantity"] > 0) & (prod["Price"] > 0)]
refunds = prod[prod["is_cancel"]]
print("Gross sales:", round(gross["amount"].sum(), 2))
print("Refunds:", round(refunds["amount"].abs().sum(), 2))
print("Orders:", gross["Invoice"].nunique())
print("Fees/shipping/adjustments rows:", len(df) - len(prod))
