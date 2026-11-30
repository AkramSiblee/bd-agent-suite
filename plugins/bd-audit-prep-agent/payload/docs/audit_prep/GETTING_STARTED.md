# Getting Started — New Laptop Setup

This project runs through **Claude Code**, an AI coding assistant that reads
`CLAUDE.md` for context and uses this folder's subagents automatically. You
don't need to know how to code to run it — but you do need a handful of tools
installed first. This guide gets a brand-new laptop from zero to "pipeline
runs and produces a binder."

Total setup time: roughly 20–30 minutes, most of it waiting for installers.

---

## 1. What to install, and why

| # | Tool | Why you need it |
|---|---|---|
| 1 | **Python 3.10 or newer** | The entire pipeline is a Python package (`src/audit_suite/audit_prep/`). Nothing runs without it. |
| 2 | **VS Code** | The editor this project is built to be opened in. Claude Code runs inside it (or alongside it) and needs a project folder to work on. |
| 3 | **Claude Code** (CLI + VS Code integration) | The AI agent itself. It reads `CLAUDE.md` on startup for full project context and routes you to the right subagent in `.claude/agents/` automatically depending on which file you're touching. |
| 4 | **Node.js 18+** | Claude Code is distributed and run via `npm` (Node's package manager), so Node has to be present before you can install Claude Code. |
| 5 | **A Claude account with API/Console access, or a Claude subscription** | Claude Code needs to authenticate against Anthropic to actually respond. |
| 6 | **Git** *(recommended, not strictly required)* | Lets you pull future updates to this project cleanly and keep a change history. The project can also just be copied as a folder without it. |
| 7 | **Microsoft Excel, or a free alternative (LibreOffice Calc / Google Sheets)** | The pipeline's main output is a 24-tab `.xlsx` workpaper binder — you need something that opens Excel files to review it. |
| 8 | **Microsoft Word, or a free alternative (LibreOffice Writer)** | The pipeline also auto-generates a `findings_summary.docx` reviewer document. |
| 9 | **Any PDF viewer** | Also auto-generates `findings_summary.pdf` — every OS has a built-in viewer (Preview on Mac, Edge/Acrobat on Windows), so nothing extra to install here. |
| 10 | *(Optional)* **An OpenAI API key** | Only needed if you want to turn on the three LLM-assisted extension points (non-standard PBC list parsing, scanned confirmation extraction, or AI-drafted variance narratives). The core pipeline — tie-outs, reconciliations, JE testing, sampling, SoD detection — runs with **zero** API calls by design. Skip this unless you know you need it. |

---

## 2. Install steps

### Windows

1. **Python** — download from [python.org/downloads](https://www.python.org/downloads/).
   During install, **check "Add python.exe to PATH"** before clicking Install —
   this is the single most common setup mistake.
2. **Node.js** — download the LTS version from [nodejs.org](https://nodejs.org/).
   Default install options are fine.
3. **VS Code** — download from [code.visualstudio.com](https://code.visualstudio.com/).
4. **Git** — download from [git-scm.com](https://git-scm.com/downloads) (optional, see above).
5. **Claude Code** — open a terminal (PowerShell) and run:
   ```powershell
   npm install -g @anthropic-ai/claude-code
   ```
   Then run `claude` once to sign in with your Anthropic account.
6. **Excel/Word** — whatever you already use, or install
   [LibreOffice](https://www.libreoffice.org/) (free) if you don't have
   Microsoft Office.

### Mac

1. **Python** — macOS ships an old system Python; install a current one from
   [python.org/downloads](https://www.python.org/downloads/) or via
   [Homebrew](https://brew.sh/): `brew install python`.
2. **Node.js** — `brew install node`, or the installer from
   [nodejs.org](https://nodejs.org/).
3. **VS Code** — download from [code.visualstudio.com](https://code.visualstudio.com/).
4. **Git** — usually already present (`git --version` in Terminal); if not,
   `brew install git`.
5. **Claude Code** — in Terminal:
   ```bash
   npm install -g @anthropic-ai/claude-code
   ```
   Then run `claude` once to sign in.
6. **Excel/Word** — whatever you already use, or install
   [LibreOffice](https://www.libreoffice.org/) (free).

---

## 3. First run

1. **Get the project folder** onto the laptop (via the shared drive link,
   zip file, or `git clone` if a repo URL was provided) and open it in VS
   Code: `File > Open Folder…`.

2. **Open a terminal inside VS Code** (`` Terminal > New Terminal `` , or
   `` Ctrl+` ``) and install the Python dependencies:
   ```bash
   pip install -e ".[dev,reports]"
   ```
   - `dev` pulls in `pytest` (the test runner).
   - `reports` pulls in `python-docx` and `reportlab`, needed for the
     findings-summary `.docx`/`.pdf` files the pipeline generates
     automatically.

3. **Confirm everything works** by running the test suite:
   ```bash
   pytest tests/audit_prep -v
   ```
   All tests should pass (196 as of this writing). If they don't, that's the
   first thing to fix before doing anything else — see `CLAUDE.md`'s
   "Before you change a module" section.

4. **Run the pipeline against the included sample engagement** (fully
   synthetic test data, safe to run immediately):
   ```bash
   python -m audit_suite.audit_prep.pipeline \
       --data-dir sample_engagement/Input/08_Audit_Prep_Binder/ \
       --out <engagement>/Output/08_Audit_Prep_Binder/binder.xlsx \
       --continue-on-tie-out-failure
   ```
   This produces three files in `<engagement>/Output/08_Audit_Prep_Binder/`:
   - `binder.xlsx` — the full workpaper binder (24 tabs)
   - `findings_summary.docx` — a reviewer-friendly findings write-up
   - `findings_summary.pdf` — the same, as PDF

   (`--continue-on-tie-out-failure` is needed only for the sample data,
   which has one deliberate tie-out break planted in it to prove the
   pipeline halts correctly by default. Real engagement data that actually
   ties out won't need this flag.)

5. **Open Claude Code from inside the project folder** and just ask it to
   do things in plain language — it already has full context from
   `CLAUDE.md` and will route to the right subagent automatically.

---

## 4. Running against a real client engagement

1. Create a new folder under `data/` with the inputs listed in `INPUT_FILES.md` ("Which files do I need") — only three are required. See
   `docs/audit_prep/io-spec.md` for the exact format (or ask Claude Code to walk you
   through it; the `intake-normalization-agent` subagent exists for this).
   For the engagement settings (materiality, year-end, thresholds), copy
   `templates/08_Audit_Prep_Binder/Engagement_Settings.xlsx` into that folder and fill in the
   yellow cells on its `Settings` tab in Excel — no YAML editing needed.
2. Run:
   ```bash
   python -m audit_suite.audit_prep.pipeline --data-dir data/<engagement-name> --out <engagement>/Output/08_Audit_Prep_Binder/<name>.xlsx
   ```
3. Start your review at the `00_Run_Manifest` tab in the binder, then read
   `findings_summary.docx`/`.pdf` for the flagged items.

---

## 5. Security note

This project's `.env` file (if present) holds an API key used only for the
optional LLM extension points described above. **Do not commit it, email it,
or share it outside this project.** If you're setting this up fresh for a
new engagement and want the LLM features, generate your own key at
[platform.openai.com](https://platform.openai.com/) and put it in a local
`.env` file (`OPENAI_API_KEY=...`) — never reuse a key that was shared to you
inside project files.
