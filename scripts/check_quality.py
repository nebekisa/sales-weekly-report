from src.ingest import read_upload, detect_columns
from src.quality import analyze

r = read_upload("data/sample_sales.csv", "sample_sales.csv")
d = analyze(r.df, detect_columns(r.df).mapping).df
is_c = d["Invoice"].str.startswith("C")

print("=== C-invoice rows by row_type (expect 232 total) ===")
print(d[is_c]["row_type"].value_counts().to_string())

print("\n=== needs_review rows ===")
nr = d[d["row_type"] == "needs_review"]
print("Price == 0:", int((nr["price_num"] == 0).sum()), "| C invoices:", int(nr["Invoice"].str.startswith("C").sum()))
print(nr["StockCode"].value_counts().head(10).to_string())
print(nr[["Invoice", "StockCode", "Description", "Quantity", "Price"]].head(8).to_string())

print("\n=== zero-price rows by row_type (expect 344 total) ===")
print(d[d["price_num"] == 0]["row_type"].value_counts().to_string())
