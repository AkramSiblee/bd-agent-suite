---
name: setup
description: Install the BD Tax Agent (Bangladesh tax) in this folder (first-time setup for a firm). Use when the user asks to set up, install or start using the BD Tax Agent, or when this folder has no agent yet.
allowed-tools: Bash(bd-tax-agent-sync:*)
---
# Set up the BD Tax Agent in this folder

Speak plainly: the user is an accountant, not a programmer. One step at a time; say what each step does.

1. **Check the folder.** Show the full path of the current folder. Ask the user to confirm it is the folder they want for the BD Tax Agent and its client files (for example `Documents\BD Agents\BD Tax Agent`).
   - Each agent of the suite needs its **own** folder. If this folder holds another agent or unrelated files, suggest a new empty folder and opening that one instead.
   - If the path contains OneDrive, Dropbox or Google Drive: client files will be stored with that service too. The firm should confirm that this meets its confidentiality obligations (ICAB Code of Ethics, client engagement terms) before continuing.
2. **Licence.** Run `bd-tax-agent-sync --licence-status`.
   - If it says the licence is valid and includes this agent, go on.
   - Otherwise ask the user for the licence key their provider sent (it starts with `BD1.`), then run
     `bd-tax-agent-sync --licence "<key>"`. Without a valid key the agent cannot be installed; tell them to contact their provider.
3. **Check Python.** Run `python3 --version` (on Windows, `python --version` if that fails). It must be 3.10 or newer. If it is missing: Windows, install "Python 3.12" from the Microsoft Store; Mac, from python.org. Then start again.
4. **Install the agent files.** Run: `bd-tax-agent-sync --init`
   This copies the agent into the folder. The `input/`, `output/` and `inbox/` folders are created once and are never touched by updates.
5. **Install the libraries.** Run `python3 -m pip install --user -r requirements.txt`, then the check: `python3 tests/run_all.py`. Explain any failure in plain words and fix it before going on.
   - Optional, for scanned Bangla documents: Tesseract OCR with the Bangla language pack (`ben`). Offer it only if the firm works with scanned Bangla gazettes or receipts.
6. **Dashboard shortcut.** Run `bd-tax-agent-sync --shortcut`. It puts a "BD Agent Suite Dashboard" shortcut on the desktop: the firm's control panel in the web browser, on this computer only. It runs each agent's everyday tasks with one click, uploads client files into the right folder, shows setup checks, key figures and new output files, and hands questions to Claude. Show the user where the shortcut is.
7. **First steps for this agent.** Walk the user through these:
   - Ask a question here, for example "Tax on a salary of BDT 1,800,000 for a resident individual, assessment year 2026-27". Answers give the conclusion, the law, the NBR position and practical steps, and always state the income year and the assessment year.
   - Annual company computation: copy `templates/Company_Intake_Workbook.xlsx` into `input/` (or use the dashboard's "New company intake file"), fill in the yellow cells, and ask "Annual tax position for input/<file>.xlsx".
   - Company secretarial documents: fill `templates/Corporate_Intake_Workbook.xlsx`, put it in `input/` and say "Process corporate input".
   - Client letters: `templates/communications/` has the engagement letter, intake questionnaire, document request lists and email templates.
   - Client documents (returns, e-TDS certificates, Mushak forms, audited accounts) go in `input/`; then say "Process input".
   - Items tagged `[verify]` are not yet confirmed against the gazette: check them before relying on them.
8. **Automatic updates (important, do not skip).** Updates bring new Finance Act rates, SROs, fixes and new features,
   and they only arrive by themselves when automatic updates are on. Run `bd-tax-agent-sync --updates`.
   - If it shows "Automatic updates: ON", tell the user it is already set and go on.
   - If it shows OFF, **offer to turn it on for them**: ask "Automatic updates are off. Shall I turn them on for you?"
     and wait for the answer. Only on a clear yes, run `bd-tax-agent-sync --enable-auto-update` and tell them what it printed.
     It changes only this one setting in Claude's plugin settings, after keeping a backup copy.
     If it worked, tell them to restart the Claude app when setup is finished, and that
     **Customize > Plugins > Marketplaces > bd-agent-suite** should then show Auto-update on.
   - If they say no, if it shows unknown, or if the command reports a problem: walk them through it one click at a time.
     In the Claude app open **Customize > Plugins > Marketplaces**, select **bd-agent-suite** and turn on
     **Auto-update** (in the Code tab, `/plugin` > Marketplaces > **bd-agent-suite** > Enable auto-update also works).
   - Afterwards run `bd-tax-agent-sync --updates` again and confirm it shows ON. If it still does not, tell them the
     dashboard's **Updates** page will keep reminding them, and go on.
   - Explain in one sentence: new versions then download each time Claude opens, each agent folder installs them
     the next time a conversation starts there, and the dashboard's **Updates** page shows any agent that is behind.
   - Mention that between 1 June and mid-July (budget, Finance Act, new SROs) updates may come several times a week.
9. **Done.** Tell them to start a new conversation in this folder: the agent's rules load automatically from `CLAUDE.md`.
   Their own permanent instructions belong in `CLAUDE.local.md`, which updates never replace.
