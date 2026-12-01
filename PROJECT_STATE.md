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
