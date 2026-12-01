from src.ingest import read_upload, detect_columns

r = read_upload("data/sample_sales.csv", "sample_sales.csv")
print("Rows:", len(r.df), "| Notes:", r.notes)
m = detect_columns(r.df)
print("OK:", m.ok)
print("Mapping:", m.mapping)
print("Missing:", m.missing_required, "| Ambiguous:", m.ambiguous)
