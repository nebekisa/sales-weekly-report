# PROJECT_STATE (updated 2026-12-04)

## Objective
Streamlit app: upload sales CSV/Excel -> validate, clean (audit log) -> KPIs -> interactive dashboard -> Excel/CSV weekly report. Honest portfolio project for Upwork. Package prices (Starter $20 / Standard $40 / Advanced $75) are experimental, not market rates.

## Environment
Windows, PowerShell, VS Code, Python 3.13.1 in .venv. streamlit, pandas, plotly, openpyxl, xlsxwriter, pytest.

## Architecture
read_upload -> detect_columns -> analyze (row_type, flags) -> clean (reason codes) -> metrics -> insights/charts/report -> app.py. Files: src/{ingest,quality,clean,metrics,insights,charts,report,ui}.py, app.py, tests/, docs/ANALYTICAL_RULES.md, data/sample_sales.csv, data/private (gitignored).

## Demo data
REAL public data: UCI Online Retail II, 1-14 Feb 2010, 13,842 rows (data/sample_sales.csv). Not synthetic. Currency and license wording unconfirmed.

## Decisions (locked)
Original data never modified. Net = Gross - Refunds - Discounts. Refunds counted in cancellation week. Orders = distinct invoices with a sale row. Shipping/fees/manual excluded from sales. No profit, no assumed currency. Duplicates detected, exclusion OFF by default. Previous period = equal-length range before the selection, only if fully inside the data. No % when earlier value <= 0. Insights describe, never explain causes. Product identity = StockCode. No database.
Column clash rule: uploaded columns named like analysis columns (qty_num, price_num, date_parsed, amount, row_type, is_duplicate, is_suspicious, customer_id, product_name, exclusion_reason) are renamed "<name> (uploaded)" at ingest, with a visible note. RESERVED_COLUMNS in src/ingest.py must list every column the pipeline adds (guarded by a test).

## Verified status
- pytest: 83 passed (2026-12-04, pasted output).
- git: clean after commit bfa64ae.
- Demo numbers verified earlier: gross 207,833.08; refunds 2,648.29; discounts 500.62; net 204,684.17; orders 564; AOV 368.50.
- NOT verified: browser behaviour of Phase D and of today's app.py changes; performance; escaping of product names.