# Reference build: Meridian Technologies Group, FY2025 (sample data)

These scripts built the FY2025 deliverables for the synthetic `TEST-Meridian-FY2025` client in the Advisory
Suite layout (refreshed 19 Nov 2026, build step 5). They're kept here as a **worked example of the
structure**, not as a pipeline to re-run:

| Script | Phase | Module | Role |
|---|---|---|---|
| `common.py` | — | — | Loads `model.json`; engagement folders (`brlib.engagement_dir`); module stamps; firm profile |
| `build_model.py` | 1-5 | Intake / Review | Parses the input workbook, consolidates, runs the analysis, writes `model.json` |
| `build_workbook.py` | 6 | Review | Formula-driven history workbook → `2_Review/<Period>_Review_Model_<CCY>.xlsx`, stamped, Module columns. Raw records (Data, Bookings, Roster, GL Detail tabs) in blue; every aggregate is a formula over them; `scripts/qa/xlsx_audit.py` PASS |
| `build_memo.py` | 6 | Reporting | Executive memo via `scripts/report/docx_kit.py` → `2_Review/<Period>_Review_Memo_<CCY>.docx` |
| `build_deck.py` | 6 | Reporting | Board deck via `scripts/report/pptx_kit.py` → `2_Review/<Period>_Review_Deck_<CCY>.pptx` |
| `build_signoff_spec.py` | 9 | QA | Control figures for `scripts/build_signoff.py`, read from the finished model |

Each build step appends a record to `<Period>/_handoff/manifest.json`.

**Do not reuse these for another cycle as-is.** They hardcode FY2025 periods, the US01/UK01/IN01 entities,
USD, an absolute project path in `common.py`, and, in the memo and deck, narrative facts specific to that
dataset (the Vantage churn, the September revolver draw, and so on).

For a new cycle, Claude writes fresh scripts to `<outputs>/<Period>/_work/` that follow this same split (model,
then workbook, then memo and deck reading from the model). They use `scripts/brlib.py` for paths, safe writes
and the manifest, the Reporting kits for layout and branding, and take every fact from that cycle's data.
