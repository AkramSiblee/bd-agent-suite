---
name: setup
description: Set up the BD Agent Suite for a firm in one step - enter the licence key and install every agent the firm licensed (BD Tax Agent and the other BD agents), each in its own folder, with the dashboard. Use when the user asks to set up, install or start the BD Agent Suite or "all the agents".
allowed-tools: Bash(bd-suite:*)
---
# Set up the BD Agent Suite

Speak plainly: the user is an accountant, not a programmer. One step at a time; say what each step does.

1. **Licence key.** Run `bd-suite licence`. If no valid licence is shown, ask the user for the key their provider sent
   (it starts with `BD1.`) and run `bd-suite licence --set "<key>"`. Explain which agents it includes and when it ends.
   Without a valid key nothing can be installed: tell them to contact their provider.
2. **Where to install.** Suggest a folder such as `Documents\BD Agents` (show the full path) and ask the user to confirm it.
   Each licensed agent gets its own subfolder there. If the path is in OneDrive, Dropbox or Google Drive, client files will
   be stored with that service too: the firm should confirm that meets its confidentiality obligations first.
3. **Check Python.** Run `python3 --version` (on Windows `python --version` if that fails); 3.10 or newer is needed.
   If missing: Windows, install "Python 3.12" from the Microsoft Store; Mac, from python.org. Then start again.
4. **Install.** Run `bd-suite install --root "<folder>" --plugins --libraries`. This installs the plugins of the licensed agents,
   copies each agent into its folder and installs its Python libraries. Agents not in the licence are not installed.
   Explain anything listed under "To finish" in plain words.
5. **Dashboard.** Run `bd-suite shortcut`: a "BD Agent Suite Dashboard" shortcut appears on the desktop.
6. **Automatic updates (important, do not skip).** Updates bring new NBR rates, Finance Act changes, audit rules, fixes and new
   features, and they only arrive by themselves when automatic updates are on. Run `bd-suite updates`.
   - If it shows "Automatic updates: ON", tell the user it is already set and go on.
   - If it shows OFF, **offer to turn it on for them**: ask "Automatic updates are off. Shall I turn them on for you?"
     and wait for the answer. Only on a clear yes, run `bd-suite updates --enable-auto-update` and tell them what it printed.
     It changes only this one setting in Claude's plugin settings, after keeping a backup copy.
     If it worked, tell them to restart the Claude app when setup is finished, and that
     **Customize > Plugins > Marketplaces > bd-agent-suite** should then show Auto-update on.
   - If they say no, if it shows unknown, or if the command reports a problem: walk them through it one click at a time.
     In the Claude app open **Customize > Plugins > Marketplaces**, select **bd-agent-suite** and turn on
     **Auto-update** (in the Code tab, `/plugin` > Marketplaces > **bd-agent-suite** > Enable auto-update also works).
   - Afterwards run `bd-suite updates` again and confirm it shows ON. If it still does not, tell them the
     dashboard's **Updates** page will keep reminding them, and go on.
   - Explain in one sentence: new versions then download each time Claude opens, each agent folder installs them
     the next time a conversation starts there, and the dashboard's **Updates** page shows any agent that is behind.
7. **Finish.** Tell the user:
   - To work with an agent, open its folder in Claude (Code tab) and start a new conversation, or use the dashboard.
   - Every output is a draft for review by a qualified professional; items tagged [verify] must be checked against the
     gazette or NBR source before relying on them.

Never install into a folder the user did not confirm.
