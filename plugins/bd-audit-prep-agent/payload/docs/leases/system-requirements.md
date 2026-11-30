# System requirements

What a brand-new machine needs before running this agent, and why each piece is needed. Windows
install commands shown use `winget`; macOS/Linux equivalents are noted where they differ from
`README.md`'s setup block.

## Required

| # | Component | Why | Install (Windows) |
|---|---|---|---|
| 1 | **Claude Code (CLI)** | Runs Phase 1 — the interactive contract reading, judgment calls (three-part embedded-lease test, sale-leaseback control assessment, economic-penalty analysis), and writes the `lease_record` JSON. This *is* the "LLM" in this project — there is no API key configured (`docs/leases/dev-notes.md`), so Claude Code talking to Claude via your subscription is the only place intelligence happens. | Install Node.js 18+ first (`winget install OpenJS.NodeJS.LTS`), then `npm install -g @anthropic-ai/claude-code`, then run `claude` and sign in. |
| 2 | **A Claude.ai subscription** (Pro, Max, Team, or Enterprise) | Claude Code needs an account with usage on it to run interactively. This repo deliberately does **not** use an Anthropic API key — see `dev-notes.md` — because a raw API call could reason differently on a re-run, which would break the byte-for-byte reproducibility CLAUDE.md requires. Pro is the minimum; Max gives more headroom for long contract-reading sessions. | claude.ai/upgrade |
| 3 | **Python 3.11+** | Runs Phase 2 — `audit_suite.leases.step1_extract_text`, `step2_validate_population`, `step3_run_pipeline`, and the `pytest` suite. All deterministic math and the workbook build happen here, in plain Python, with zero LLM calls. | `winget install Python.Python.3.12` (check "Add to PATH" if using the graphical installer instead). |
| 4 | **Python packages** (`pip install -r requirements.txt`) | `pydantic` validates the `lease_record` schema; `openpyxl` writes the output workbook with live formulas (never hardcoded results); `pdfplumber`/`pypdf` do text-layer PDF extraction; `pytesseract`/`pdf2image` are the OCR fallback; `pandas` handles the ancillary Excel inputs (entity profile, IBR table, FX rates, SSP data); `python-dateutil` for date math; `pytest` for the 65-test suite. | From repo root: `python -m venv .venv`, `.venv\Scripts\activate`, `pip install -r requirements.txt` |
| 5 | **Tesseract OCR** (system binary, not just the pip wrapper) | `pytesseract` is only a Python wrapper — it calls out to the real Tesseract engine to OCR scanned/low-quality PDF pages (e.g. sample contract `KIOSK-010`, flagged `needs_manual_rekey: true`). Without this binary installed, the OCR fallback silently fails. | `winget install UB-Mannheim.TesseractOCR`, then confirm with `tesseract --version` that it's on PATH. |
| 6 | **Poppler** (system binary) | `pdf2image` needs Poppler's `pdftoppm`/`pdftocairo` to rasterize PDF pages into images before Tesseract can OCR them — the missing link between "PDF page" and "image Tesseract can read." | No clean winget package; download the latest release from the `poppler-windows` GitHub releases, unzip, and add its `Library\bin` folder to PATH. |
| 7 | **LibreOffice** (`soffice` on PATH) | `scripts/leases/recalc_check.py` opens the output `.xlsx` headless in LibreOffice to force-recalculate every formula and catch `#REF!`/`#VALUE!` errors before the workbook ships — the "zero formula errors" gate CLAUDE.md requires after every pipeline run. | `winget install TheDocumentFoundation.LibreOffice`, then add `C:\Program Files\LibreOffice\program` to PATH so `soffice` resolves from any shell. |
| 8 | **Git** | Version control for the repo — tracking engine changes, diffing `workbook_builder.py`, etc. `<engagement>/Input/05_Leases/` and `<engagement>/Working/05_Leases/` per-engagement folders are gitignored, so real client contract data never enters git history — only `sample_engagement/` is checked in. | `winget install Git.Git` |

### macOS / Linux equivalents (from `README.md`)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# OCR fallback also needs system packages:
#   Debian/Ubuntu: sudo apt-get install tesseract-ocr poppler-utils
#   macOS:         brew install tesseract poppler
# Recalculation check needs LibreOffice (soffice) on PATH.
```

## Recommended, not required

| Component | Why | Install |
|---|---|---|
| **VS Code** | Not load-bearing — the pipeline runs fine from any terminal — but useful for reviewing `lease_record` JSON and diffing workbook-builder changes; Claude Code also has a VS Code extension that surfaces diffs/context inline. | `winget install Microsoft.VisualStudioCode` |

## What's deliberately *not* needed

- **No Anthropic API key.** The one thing people usually assume is required and isn't —
  `dev-notes.md` is explicit that adding an `anthropic` SDK dependency for runtime extraction
  would be a mistake here, both because no key is provisioned and because it would break
  byte-for-byte reproducibility.
- **No database.** Everything is file-based (`<engagement>/Input/05_Leases/`, `<engagement>/Working/05_Leases/`, `<engagement>/Output/05_Leases/` folders).
- **No Excel installation required for the pipeline itself** — LibreOffice does the recalc check
  headlessly. Excel is only needed if the client wants to *open and review* the output workbook
  the normal way.

## Quick sanity check after install

```powershell
python --version        # 3.11+
tesseract --version
pdftoppm -v              # confirms poppler is on PATH
soffice --version
claude --version
```

Then from the repo root: `pip install -r requirements.txt` followed by `pytest` — if all 65 tests
pass, the deterministic core is confirmed working before pointing the agent at a real engagement.
