# TASKS (updated 2026-12-04)

## Completed
- Phases 0-4: setup, rules, ingest, quality, cleaning, KPIs. 44 tests (user-pasted output).
- Phase 5 dashboard, Phase 6 Excel/CSV report, redesign B/C/D: implemented and committed. User-reported working, no numbers sent. There is no separate Phase C commit in git log.
- Phase 7 (partial): uploaded columns that clash with analysis column names are kept and renamed "<name> (uploaded)". src/ingest.py + tests/test_collision.py. 83 tests pass.
- app.py: duplicate checkbox moved into "Advanced cleaning options" (default OFF, commit bfa64ae). Week comparison table shows orders/units with 0 decimals. *.bak ignored.

## Current: Phase E verification (OPEN)
Browser checks not yet reported: demo numbers (net 204,684.17, orders 564); duplicate box unticked and effect; data quality counts vs cleaning tab; Excel 11 sheets + 3 downloads; bad uploads (.txt renamed, empty CSV); date filter warnings; collision_test.csv in Columns recognised and Excel Cleaned data; new expander and table decimals.

## Pending
- Phase 7: product names may reach st.markdown unescaped ($...$ LaTeX, [text](url) links): suspected, unconfirmed, needs insights.py/ui.py. Performance (upload cap is 50 MB; st.cache_data hashes the whole DataFrame on each rerun). Ingest edge cases (delimiter sniff uses first 5,000 chars; short alias list). Confirm rows_in_range includes the whole end day. Category filter untested. test_ui.py is thin.
- Phase F: critical UX review as an Upwork client; rank top 5 improvements.
- Phase 8: README, screenshots, architecture, limitations. Confirm UCI currency and license (CC BY 4.0?) on the UCI page first.
- Phase 9: final commercial review.