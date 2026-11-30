---
name: update
description: Check which version of the BD Audit Prep Agent is installed, get the latest updates, and show what's new. Use when the user asks about updates, versions, or what changed in the BD Audit Prep Agent (external audit preparation, Bangladesh).
allowed-tools: Bash(bd-audit-prep-agent-sync:*)
---
# BD Audit Prep Agent updates

Speak plainly: the user is an accountant, not a programmer.

1. Run `bd-audit-prep-agent-sync --status` and explain the result in one or two sentences, including the licence line (who it is licensed to and until when).
   - If the licence is ending soon or not valid, say so and tell them to contact their provider; a new key is entered with `bd-audit-prep-agent-sync --licence "<key>"`.
   - If the folder is not a BD Audit Prep Agent folder yet, offer `/bd-audit-prep-agent:setup` instead.
   Then run `bd-audit-prep-agent-sync --updates` and explain it plainly: whether automatic updates are on, and whether a newer
   version is available or downloaded but not yet installed in this folder. If automatic updates are off, ask
   "Shall I turn automatic updates on for you?" and, only on a clear yes, run `bd-audit-prep-agent-sync --enable-auto-update`
   and tell them to restart the Claude app; if they say no or it reports a problem, give them step 2's clicks instead.
2. If the user wants the newest version, tell them how to fetch it, because Claude cannot run `/plugin` for them:
   - Type `/plugin`, open **Marketplaces**, select **bd-agent-suite**, choose **Update marketplace**.
   - Recommend **Enable auto-update** there too, so future updates arrive by themselves.
   - Then start a new conversation. The new version installs into this folder automatically when it starts.
3. If the status shows pending changes on the current version, run `bd-audit-prep-agent-sync --init` to apply them now.
4. To show what's new, read `WHATS-NEW.md` in this folder and summarise the latest entries.

Engagements (`engagements/`) and the firm's files in `knowledge/firm/` are never changed by updates. Agent files the firm edited are backed up in `.bd-audit-prep-agent/backup/` before they are replaced; the firm's own permanent instructions belong in `CLAUDE.local.md`.
