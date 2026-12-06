import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.clean import clean
from src.ingest import detect_columns, read_upload
from src.metrics import kpis
from src.quality import analyze


def stamp(label, t0):
    print(f"{label:<10}{time.perf_counter() - t0:7.1f}s", flush=True)


path = sys.argv[1]
t = time.perf_counter()
df = read_upload(path, Path(path).name).df
stamp("read", t)
print(f"rows: {len(df):,}")
m = detect_columns(df)
if not m.ok:
    sys.exit(f"Column mapping not ok. Missing: {m.missing_required}. Ambiguous: {list(m.ambiguous)}")
t = time.perf_counter(); q = analyze(df, m.mapping); stamp("analyze", t)
t = time.perf_counter(); c = clean(q.df, m.mapping); stamp("clean", t)
t = time.perf_counter(); k = kpis(c.clean_df, m.mapping); stamp("kpis", t)
print(f"net sales {k['net_sales']:,.2f}   orders {k['orders']:,}")