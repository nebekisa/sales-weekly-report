# SESSION_HANDOVER (checkpoint after redesign Phase C)

## Goal
Streamlit app "Sales Weekly": upload sales CSV/Excel -> validate, clean (audit log) -> KPIs -> dashboard -> Excel/CSV report. Honest Upwork portfolio piece. Package prices (Starter $20 / Standard $40 / Advanced $75) are EXPERIMENTAL, not market rates. Never invent testimonials, client results, profit or currency.

## Architecture (pipeline; original data never modified)
read_upload -> detect_columns -> analyze (row_type, flags) -> clean (reason codes, duplicates OFF by default) -> metrics -> insights/charts/report -> app.py
Files: src/{ingest,quality,clean,metrics,insights,charts,report,ui}.py; app.py; tests/test_*.py; docs/ANALYTICAL_RULES.md; data/sample_sales.csv (UCI Online Retail II, 1-14 Feb 2010, 13,842 rows, real public data); data/private/ (gitignored, full dataset); scripts/.

## Status
- Verified by me with real output: Phases 0-4 (44 tests), demo numbers: gross 207,833.08; refunds 2,648.29; discounts 500.62; net 204,684.17; orders 564; AOV 368.50.
- User-reported working (no numbers sent): Phase 5 dashboard, Phase 6 Excel/CSV report, redesign Phase B (header, status strip, KPI cards), redesign Phase C (period comparison, trend chart, product performance). Expected test count after C: 74.
- In progress: redesign Phase D (weekly summary card, data-quality section, export bar, empty/error states).

## Decisions not to change
Net = Gross - Refunds - Discounts; refunds counted in cancellation week; orders = distinct invoices with a sale row; shipping/fees/manual excluded from sales; no profit; no currency symbol unless user sets label (Advanced options); previous period = equal-length range before selection, only if fully inside data; no % when earlier value <= 0; insights describe, never explain causes.

## Known issues / open
- UCI currency and license (CC BY 4.0?) unconfirmed: needed before README.
- If an upload has a column named like an analysis column (amount, row_type, product_name, customer_id...), it is overwritten: fix + test in Phase 7.
- Duplicate checkbox still in sidebar section 2 (not Advanced options).
- Performance on 15k / 1M rows untested. Category filter path untested (demo has no category).
- PowerShell: write files with UTF8Encoding($false) (BOM broke config.toml once).

## Next
Finish Phase D, then Phase 7 (edge cases, performance, column-collision fix), Phase 8 (README, screenshots, case study; label demo results as illustrative), Phase 9 (client-style review).

## Resume
cd C:\Users\hp\Desktop\sales-weekly-report; .\.venv\Scripts\Activate.ps1; pytest -q; git log --oneline; streamlit run app.py
Env: Windows, PowerShell, Python 3.13.1, streamlit 1.67.0, pandas 3.1.2, plotly 7.2.0, openpyxl 3.1.5, xlsxwriter 3.3.5, pytest 9.2.0.

## NEW CHAT PROMPT
I am building "Sales Weekly" (Streamlit, pandas, Plotly; Windows PowerShell, VS Code) as an honest Upwork portfolio project. I am a BSc Data Science student; use simple English. Read SESSION_HANDOVER.md, PROJECT_STATE.md and TASKS.md first (ask me to run Get-Content on them and list src and tests), inspect the existing source, continue from the recorded state, and do not restart or rebuild completed work. Work in small phases with complete files and exact PowerShell commands, wait for my pasted test output (including the final pytest line) before moving on, never claim untested features work, and update the tracking files after each phase.