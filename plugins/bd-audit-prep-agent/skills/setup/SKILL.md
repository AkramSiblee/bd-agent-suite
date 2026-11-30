---
name: setup
description: Install the BD Audit Prep Agent (external audit preparation, Bangladesh) in this folder (first-time setup for a firm). Use when the user asks to set up, install or start using the BD Audit Prep Agent, or when this folder has no agent yet.
allowed-tools: Bash(bd-audit-prep-agent-sync:*)
---
# Set up the BD Audit Prep Agent in this folder

Speak plainly: the user is an accountant, not a programmer. One step at a time; say what each step does.

1. **Check the folder.** Show the full path of the current folder. Ask the user to confirm it is the folder they want for the BD Audit Prep Agent and its engagements (for example `Documents\BD Agents\BD Audit Prep Agent`).
   - Each agent of the suite needs its **own** folder. If this folder holds another agent or unrelated files, suggest a new empty folder and opening that one instead.
   - If the path contains OneDrive, Dropbox or Google Drive: client files will be stored with that service too. The firm should confirm that this meets its confidentiality obligations (ICAB Code of Ethics, ISA 230 and ISQM 1 on audit documentation, client engagement terms) before continuing.
2. **Licence.** Run `bd-audit-prep-agent-sync --licence-status`.
   - If it says the licence is valid and includes this agent, go on.
   - Otherwise ask the user for the licence key their provider sent (it starts with `BD1.`), then run
     `bd-audit-prep-agent-sync --licence "<key>"`. Without a valid key the agent cannot be installed; tell them to contact their provider.
3. **Check Python.** Run `python3 --version` (on Windows, `python --version` if that fails). It must be 3.10 or newer. If it is missing: Windows, install "Python 3.12" from the Microsoft Store; Mac, from python.org. Then start again.
4. **Install the agent files.** Run: `bd-audit-prep-agent-sync --init`
   This copies the agent into the folder. The `engagements/` folder and the firm's files in `knowledge/firm/` are created once and are never touched by updates.
5. **Install the libraries.** Run `python3 -m pip install --user -e ".[all]"`, then the check: `audit-suite --help` (if the command is not found, `python3 -m audit_suite.cli --help`). Explain any failure in plain words and fix it before going on.
   - Optional: Tesseract OCR and Poppler for scanned lease contracts; pandoc for Word audit programs. Offer them only if the firm needs them.
6. **Dashboard shortcut.** Run `bd-audit-prep-agent-sync --shortcut`. It puts a "BD Agent Suite Dashboard" shortcut on the desktop: the firm's control panel in the web browser, on this computer only. It runs each agent's everyday tasks with one click, uploads client files into the right folder, shows setup checks, key figures and new output files, and hands questions to Claude. Show the user where the shortcut is.
7. **First steps for this agent.** Walk the user through these:
   - Fill in the firm profile and methodology in `knowledge/firm/` (Firm_Profile.xlsx, Risk_Rating_Scale.xlsx).
   - Practice run on the Bangladesh sample: `audit-suite init demo_bd --sample bd`, then `audit-suite run --home demo_bd`. Results go to `engagements/demo_bd/Output/`. (`audit-suite init demo --with-samples` gives the original sample with files for all eight modules.)
   - Real client: `audit-suite init Client_ABC_FY2026`, put the client's files into the module folders it creates under `Input/`, then `audit-suite run --home Client_ABC_FY2026`, and in Claude `/run-engagement Client_ABC_FY2026` for the judgment steps.
   - Bank confirmations: the module stops and asks for the firm's own bank confirmation format (no standard Bangladesh form exists yet).
8. **Automatic updates (important, do not skip).** Updates bring new audit rules, Bangladesh calendars, fixes and new features,
   and they only arrive by themselves when automatic updates are on. Run `bd-audit-prep-agent-sync --updates`.
   - If it shows "Automatic updates: ON", tell the user it is already set and go on.
   - If it shows OFF, **offer to turn it on for them**: ask "Automatic updates are off. Shall I turn them on for you?"
     and wait for the answer. Only on a clear yes, run `bd-audit-prep-agent-sync --enable-auto-update` and tell them what it printed.
     It changes only this one setting in Claude's plugin settings, after keeping a backup copy.
     If it worked, tell them to restart the Claude app when setup is finished, and that
     **Customize > Plugins > Marketplaces > bd-agent-suite** should then show Auto-update on.
   - If they say no, if it shows unknown, or if the command reports a problem: walk them through it one click at a time.
     In the Claude app open **Customize > Plugins > Marketplaces**, select **bd-agent-suite** and turn on
     **Auto-update** (in the Code tab, `/plugin` > Marketplaces > **bd-agent-suite** > Enable auto-update also works).
   - Afterwards run `bd-audit-prep-agent-sync --updates` again and confirm it shows ON. If it still does not, tell them the
     dashboard's **Updates** page will keep reminding them, and go on.
   - Explain in one sentence: new versions then download each time Claude opens, each agent folder installs them
     the next time a conversation starts there, and the dashboard's **Updates** page shows any agent that is behind.
9. **Done.** Tell them to start a new conversation in this folder: the agent's rules load automatically from `CLAUDE.md`.
   Their own permanent instructions belong in `CLAUDE.local.md`, which updates never replace.
   Every output is a draft for review by the engagement team; nothing is ever sent to the client.

Never run the install in a folder the user did not confirm.
