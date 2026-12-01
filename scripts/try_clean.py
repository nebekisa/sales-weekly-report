from src.ingest import read_upload, detect_columns
from src.quality import analyze
from src.clean import clean

r = read_upload("data/sample_sales.csv", "sample_sales.csv")
m = detect_columns(r.df).mapping
q = analyze(r.df, m)

for flag in (False, True):
    res = clean(q.df, m, exclude_duplicates=flag)
    print("=" * 70)
    print("exclude_duplicates =", flag)
    print("Summary:", {k: v for k, v in res.summary.items() if k != "duplicate_impact"})
    print("Duplicate impact (reported either way):", res.summary["duplicate_impact"])
    print("\nAUDIT")
    print(res.audit.drop(columns=["rule"]).to_string(index=False))
    print("\nBEFORE / AFTER")
    print(res.before_after.to_string())
    if not flag:
        print("\nTIDY-UPS ON KEPT ROWS")
        print(res.changes.drop(columns=["note"]).to_string(index=False))
