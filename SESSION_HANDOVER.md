# SESSION_HANDOVER (checkpoint after Phase 4)

## Objective
Portfolio app "Sales CSV/Excel to Automated Weekly Report" (Streamlit, pandas, Plotly) for Upwork. Honest, tested, no invented results. Packages Starter $20/Standard $40/Advanced $75 are EXPERIMENTAL prices, not market rates.

## Completed and verified (44 tests pass)
- Phase 0-1: setup, rules (docs/ANALYTICAL_RULES.md), demo slice data/sample_sales.csv (UCI Online Retail II, 1-14 Feb 2010, 13,842 rows).
- Phase 2: src/ingest.py (read as text, column aliases), src/quality.py (row_type classification, findings).
- Phase 3: src/clean.py (duplicates OFF by default, reason codes, audit, before_after, invariant rows_before = kept + excluded).
- Phase 4: src/metrics.py (kpis, weekly Mon-Sun, daily, top_products, by_country, week_comparison).
- Demo numbers: gross 207,833.08; refunds 2,648.29; discounts 500.62; net 204,684.17; orders 564; AOV 368.50.

## Files
src/{__init__,ingest,quality,clean,metrics}.py; tests/test_{ingest,quality,clean,metrics}.py; scripts/ (inspection and try_*.py helpers); docs/ANALYTICAL_RULES.md; data/sample_sales.csv; data/private/ (gitignored: full UCI data); pytest.ini; requirements.txt; PROJECT_STATE.md; TASKS.md.

## Environment
Windows, PowerShell, VS Code, Python 3.13.1, venv .venv. streamlit 1.67.0, pandas 3.1.2, plotly 7.2.0, openpyxl 3.1.5, xlsxwriter 3.3.5, pytest 9.2.0.

## Decisions not to change
- Pipeline: read_upload -> detect_columns -> analyze -> clean -> metrics. Original data never modified.
- Duplicates: flag, exclusion off by default, impact always reported.
- Net = Gross - Refunds - Discounts. Refunds count in cancellation week. Orders = distinct invoices with a sale row.
- Shipping/fees/manual/adjustment/test shown separately, never in product sales.
- No profit. No currency symbol until confirmed on the UCI page. Never invent testimonials or client results.

## Known issues / open
- Currency and license (CC BY 4.0?) unconfirmed on UCI page.
- No Streamlit UI tested yet. Performance on large files untested (Phase 7).
- try_metrics.py prints a harmless round() warning.

## Next tasks
1. Phase 5: app.py (landing, demo/upload, column confirmation, KPIs, quality and cleaning views), then charts, filters, week comparison, styling.
2. Phase 6: Excel/CSV report export. 3. Phase 7: edge cases, 15k/1M-row performance. 4. Phase 8-9: README, screenshots, case study, final review.

## Resume
cd C:\Users\hp\Desktop\sales-weekly-report; .\.venv\Scripts\Activate.ps1; pytest -q; git log --oneline
Inspect before editing: PROJECT_STATE.md, TASKS.md, docs/ANALYTICAL_RULES.md, src/*.py, app.py (if it exists).

## NEW CHAT PROMPT
I am building "Sales CSV/Excel to Automated Weekly Report" (Streamlit, pandas, Plotly, Windows PowerShell, VS Code) as an honest Upwork portfolio project. I am a BSc Data Science student; teach in simple English. Act as a demanding senior engineer and mentor. First ask me to run: Get-Content SESSION_HANDOVER.md, PROJECT_STATE.md, TASKS.md and list src and tests, then inspect the actual source before changing anything. Do not assume earlier chat context. Work in small phases, give complete files and exact PowerShell commands, wait for my test results, never claim untested features work, and update the three tracking files after each phase.
