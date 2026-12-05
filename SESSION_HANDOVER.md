# SESSION_HANDOVER (checkpoint 2026-12-04)

## Goal
Finish Sales Weekly as a trustworthy Upwork portfolio piece. Never invent testimonials, client results, profit or currency.

## Done this session
- Phase E baseline: 80 tests at start, git clean.
- Column-collision fix + 3 tests (src/ingest.py, tests/test_collision.py). 83 pass.
- app.py: duplicate option in "Advanced cleaning options" (default OFF), week table decimals. Commit bfa64ae.
- Tracking documents corrected (demo data is real, known issues listed).

## Open
See TASKS.md "Current" (browser checks, still unreported) and "Pending".

## Next
1. User reports the browser checks.
2. Send insights.py, ui.py, metrics.py: check escaping of product names and rows_in_range end-of-day handling.
3. Performance check (uploads are capped at 50 MB), ingest edge-case tests.
4. Phase F, then Phase 8 (README), Phase 9.

## Resume
cd C:\Users\hp\Desktop\sales-weekly-report; .\.venv\Scripts\Activate.ps1; pytest -q; git log --oneline -5; streamlit run app.py
PowerShell: write files with UTF8Encoding($false).

## NEW CHAT PROMPT
I am building "Sales Weekly" (Streamlit, pandas, Plotly; Windows PowerShell, VS Code) as an honest Upwork portfolio project. I am a BSc Data Science student; use simple English. Read SESSION_HANDOVER.md, PROJECT_STATE.md and TASKS.md first, then ask me for only the source files you need. Do not restart or rebuild completed work. Treat documented status as unverified until I paste test output. Work in small steps, give PowerShell patches with anchor checks, wait for my pasted pytest result before moving on, and update the tracking files after each phase.