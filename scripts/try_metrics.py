from src.ingest import read_upload, detect_columns
from src.quality import analyze
from src.clean import clean
from src.metrics import kpis, weekly, top_products, by_country, week_comparison

r = read_upload("data/sample_sales.csv", "sample_sales.csv")
m = detect_columns(r.df).mapping
res = clean(analyze(r.df, m).df, m)          # duplicates kept (default)
d = res.clean_df

k = kpis(d, m)
print("KPIs")
for key, val in k.items():
    print(f"  {key:32} {val}")

ba = res.before_after
print("\nCross-check with cleaning step (independent calculation):")
print("  gross matches:", abs(k["gross_sales"] - float(ba.loc["Gross sales", "After"])) < 0.01)
print("  orders match: ", k["orders"] == int(ba.loc["Orders (invoices with a sale row)", "After"]))

w = weekly(d, m)
print("\nWEEKLY")
print(w.round(2).to_string(index=False))
print("  weekly gross sums to KPI gross:", abs(w["gross_sales"].sum() - k["gross_sales"]) < 0.01)

c = week_comparison(w)
print("\nWEEK vs PREVIOUS WEEK", c["current_week"].date(), "vs", c["previous_week"].date(),
      "| complete:", c["current_complete"], c["previous_complete"])
print(c["table"].to_string(index=False))

print("\nTOP 10 PRODUCTS (net sales)")
print(top_products(d, m).round(2).to_string(index=False))
print("\nTOP 5 COUNTRIES")
print(by_country(d, m, n=5).round(2).to_string(index=False))
