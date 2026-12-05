# PROJECT_STATE

## Objective
Streamlit app: upload sales CSV/Excel -> validate, clean (with audit log), compute KPIs -> interactive dashboard -> downloadable Excel/CSV weekly report. Portfolio project for Upwork.

## Environment
- Windows, VS Code, PowerShell
- Python venv at .venv
- Libraries: streamlit, pandas, plotly, openpyxl, xlsxwriter, pytest

## Decisions
- No database (single-file pandas workflow).
- Demo data is synthetic and must be labeled "illustrative sample data".
- Package prices (Starter $20 / Standard $40 / Advanced $75) are experimental, not proven market rates.

## Current status
Phase 0 done: venv, folders, requirements.txt, git initialized (Python 3.13.1, project at Desktop\sales-weekly-report).

## Known issues
None yet.

## Phase 1 findings (UCI Online Retail II, 1,067,371 rows, 2 sheets)
- Columns: Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country. No category/discount/cost columns -> no profit, no category filter.
- 243,007 missing Customer ID (keep rows). 34,335 exact duplicates; 23,023 fall in Dec 2010 (suspected sheet overlap, being verified).
- 3,457 non-C rows with Quantity<=0: all Price 0 (stock adjustments, zero revenue).
- Giant order+cancellation pairs: 581483/C581484 (80,995 units), 541431/C541433 (74,215 units). Flag, never delete.
- 5 negative-price rows are "Adjust bad debt" (StockCode B, invoice prefix A).
- 1,232 of 5,305 stock codes have more than one description. Product identity = StockCode.
- Draft product regex ^\d{5}[A-Za-z]*$ may misclassify real products (DCGS..., gift_...). Verify before use.
- Full data stays in data/private (gitignored). Demo = small contiguous-week slice, not yet chosen.

## Phase 1 decisions (locked, see docs/ANALYTICAL_RULES.md)
- Duplicate overlap confirmed: 22,844 duplicates in 1-9 Dec 2010 (sheet overlap). Duplicates flagged, never auto-removed.
- Product rule = explicit non-product code list (not a regex). DCGS* and gift_* are products.
- Net sales = Gross - Refunds - Discounts. Refunds counted in cancellation week.
- Demo slice: 2010-02-01 to 2010-02-14 (data/sample_sales.csv), real public data, labeled as such.
- Remaining odd stock codes (rank 31-63) still to be reviewed.

## Phase 2 status
- src/ingest.py and src/quality.py implemented. 21 tests pass.
- Demo slice verified: 13,842 rows classified, 180 duplicates, 2,833 missing customers (20.5%), 338 missing descriptions.
- Open: 14-row gap between C-invoice rows (232) and cancellation rows (218); 44 needs_review rows being inspected.

## Phase 3 status
- src/clean.py implemented: clean_df, excluded_df (reason codes), audit, before_after, changes log.
- Decisions: duplicate exclusion OFF by default (user decision). unparseable rows always excluded. Duplicate impact reported even when off.
- Invariant rows_before = rows_kept + rows_excluded enforced in code and tests.
- Customer ID normalised to text in new column customer_id. product_name = most frequent description per code (display only).

## Phase 4 status
- src/metrics.py: kpis, weekly (Mon-Sun, complete_week flag), daily, top_products, by_country, week_comparison. Pure functions on clean_df.
- Refunds counted in cancellation week. Orders = distinct invoices with a sale row. No currency symbol (currency unconfirmed).
- Awaiting test results and demo output.

## Phase 5 status
- app.py skeleton: landing, demo/upload, column confirmation, filters, KPI cards, quality and cleaning tabs. Charts and week comparison pending (Step 2).

## Phase 5 Step 1 verified (user-tested)
- Demo, filters, duplicate toggle, upload and column confirmation verified by user.

## Phase 5 Step 2 status
- src/charts.py (Plotly), src/insights.py (descriptive only), app.py with 5 tabs, week picker, formatted tables. 48 tests expected.

## Phase 5 complete (user-verified)
- Dashboard with 5 tabs verified by user.

## Phase 6 status
- src/report.py: Excel workbook (11 sheets, native charts), CSV exports, data-handling recommendations. Text written as text (no formula injection); CSV prefixes dangerous text. Row cap 200,000 with note. Download tab in app.py. 57 tests expected.

## Known issue for Phase 7
- If an upload already has a column named like an analysis column (amount, row_type, product_name, customer_id, is_duplicate...), analysis overwrites it. Add a test and fix (prefix analysis columns or refuse). Not triggered by demo data.

## Phase 6 verified (user-reported)
- Excel/CSV report and download tab work.

## Redesign Phase B
- src/ui.py (CSS + escaped HTML builders), app.py header, status strip, 4 executive KPI cards (Net sales headline). Tabs unchanged. No currency symbol. Next: Phase C (previous-period comparison, single trend chart, product table with share, insights, currency label in Advanced options).

## Redesign Phase C verified (user-reported, no numbers sent)

## Redesign Phase D status
- insights: weekly_summary, quality_overview, strongest_day. report: audit_log_df. ui: summary card. app.py: summary card with copy text, data quality section with exclusion reasons, export bar (Excel, cleaned CSV, audit CSV), clearer empty/error states. Download tab removed. SESSION_HANDOVER.md refreshed.
- Pending: duplicate checkbox into Advanced options (Phase 7).
