---
name: setup
description: Install the BD Business Review Agent (business reviews, plans, valuation and lender packs for Bangladesh clients) in this folder (first-time setup for a firm). Use when the user asks to set up, install or start using the BD Business Review Agent, or when this folder has no agent yet.
allowed-tools: Bash(bd-business-review-agent-sync:*)
---
# Set up the BD Business Review Agent in this folder

Speak plainly: the user is an accountant, not a programmer. One step at a time; say what each step does.

1. **Check the folder.** Show the full path of the current folder. Ask the user to confirm it is the folder they want for the BD Business Review Agent and its client files (for example `Documents\BD Agents\BD Business Review Agent`).
   - Each agent of the suite needs its **own** folder. If this folder holds another agent or unrelated files, suggest a new empty folder and opening that one instead.
   - If the path contains OneDrive, Dropbox or Google Drive: client files will be stored with that service too. The firm should confirm that this meets its confidentiality obligations (ICAB Code of Ethics, client engagement terms) before continuing.
2. **Licence.** Run `bd-business-review-agent-sync --licence-status`.
   - If it says the licence is valid and includes this agent, go on.
   - Otherwise ask the user for the licence key their provider sent (it starts with `BD1.`), then run
     `bd-business-review-agent-sync --licence "<key>"`. Without a valid key the agent cannot be installed; tell them to contact their provider.
3. **Check Python.** Run `python3 --version` (on Windows, `python --version` if that fails). It must be 3.10 or newer. If it is missing: Windows, install "Python 3.12" from the Microsoft Store; Mac, from python.org. Then start again.
4. **Install the agent files.** Run: `bd-business-review-agent-sync --init`
   This copies the agent into the folder. The `data/` folder (one folder per client) and the firm's settings in `config/data-paths.json` and `config/firm-profile.json` are created once and are never touched by updates.
5. **Install the libraries.** Run `python3 -m pip install --user openpyxl python-docx python-pptx matplotlib pymupdf "pywin32; sys_platform == 'win32'"`, then the check: `python3 scripts/verify_setup.py`. Explain any failure in plain words and fix it before going on.
   - Desktop Microsoft Excel and PowerPoint (Windows) are used for the final quality check of workbooks and decks. Without them the deliverables are still built, but that check is skipped.
   - Optional, for scanned trial balances and bank statements: `python3 -m pip install --user pdfplumber pytesseract pypdfium2 pillow numpy` plus Tesseract OCR. Offer it only if the firm needs it.
6. **Dashboard shortcut.** Run `bd-business-review-agent-sync --shortcut`. It puts a "BD Agent Suite Dashboard" shortcut on the desktop: the firm's control panel in the web browser, on this computer only. It runs each agent's everyday tasks with one click, uploads client files into the right folder, shows setup checks, key figures and new output files, and hands questions to Claude. Show the user where the shortcut is.
7. **First steps for this agent.** Walk the user through these:
   - Fill in `config/firm-profile.json`: firm name, partners and the disclaimer wording the quality-control partner approves. It appears on every memo and deck.
   - Practice review: `SAMPLE-BD-Client` is a Bangladeshi practice client (Kashful Foods Group, FY2026, BDT, 30 June year-end, 13 planted issues) and is the active client. Ask "Run this month's business review"; the review workbook, memo, deck and sign-off file appear in `data/SAMPLE-BD-Client/Output/`. `SAMPLE-Client` is an international example (USD, calendar year).
   - Practice 5-year plan: `python3 scripts/model5y/run_all.py --input data/SAMPLE-5Y-Manufacturing/Input/Karnaphuli_5Y_Model_Input.xlsx`.
   - Real client: create `data/<Client>/Input` and `Output` (or the dashboard's "Add a client"), make it the active client, and put one period workbook in `Input/` each cycle. Guidance for the client is in `guides/Client_Guide_What_To_Send.docx`; staff start with `guides/Firm_Staff_Quick_Start.docx`.
8. **Automatic updates (important, do not skip).** Updates bring new tax and Bangladesh Bank rules, industry models, fixes and new features,
   and they only arrive by themselves when automatic updates are on. Run `bd-business-review-agent-sync --updates`.
   - If it shows "Automatic updates: ON", tell the user it is already set and go on.
   - If it shows OFF, **offer to turn it on for them**: ask "Automatic updates are off. Shall I turn them on for you?"
     and wait for the answer. Only on a clear yes, run `bd-business-review-agent-sync --enable-auto-update` and tell them what it printed.
     It changes only this one setting in Claude's plugin settings, after keeping a backup copy.
     If it worked, tell them to restart the Claude app when setup is finished, and that
     **Customize > Plugins > Marketplaces > bd-agent-suite** should then show Auto-update on.
   - If they say no, if it shows unknown, or if the command reports a problem: walk them through it one click at a time.
     In the Claude app open **Customize > Plugins > Marketplaces**, select **bd-agent-suite** and turn on
     **Auto-update** (in the Code tab, `/plugin` > Marketplaces > **bd-agent-suite** > Enable auto-update also works).
   - Afterwards run `bd-business-review-agent-sync --updates` again and confirm it shows ON. If it still does not, tell them the
     dashboard's **Updates** page will keep reminding them, and go on.
   - Explain in one sentence: new versions then download each time Claude opens, each agent folder installs them
     the next time a conversation starts there, and the dashboard's **Updates** page shows any agent that is behind.
9. **Done.** Tell them to start a new conversation in this folder: the agent's rules load automatically from `CLAUDE.md`.
   Their own permanent instructions belong in `CLAUDE.local.md`, which updates never replace.
   Every deliverable is a draft for the reviewer's sign-off.

Never run the install in a folder the user did not confirm.
