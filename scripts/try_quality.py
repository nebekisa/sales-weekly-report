from src.ingest import read_upload, detect_columns
from src.quality import analyze

r = read_upload("data/sample_sales.csv", "sample_sales.csv")
res = analyze(r.df, detect_columns(r.df).mapping)
print("Row types:", res.summary["row_types"])
print("Thresholds: qty", res.summary["suspicious_qty_threshold"], "| amount", res.summary["suspicious_amount_threshold"])
print()
for f in res.findings:
    print(f"[{f.severity:7}] {f.check:26} {f.count:6}  {f.message}")
