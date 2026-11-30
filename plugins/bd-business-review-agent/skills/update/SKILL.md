---
name: update
description: Check which version of the BD Business Review Agent is installed, get the latest updates, and show what's new. Use when the user asks about updates, versions, or what changed in the BD Business Review Agent (business reviews, plans and lender packs, Bangladesh).
allowed-tools: Bash(bd-business-review-agent-sync:*)
---
# BD Business Review Agent updates

Speak plainly: the user is an accountant, not a programmer.

1. Run `bd-business-review-agent-sync --status` and explain the result in one or two sentences, including the licence line (who it is licensed to and until when).
   - If the licence is ending soon or not valid, say so and tell them to contact their provider; a new key is entered with `bd-business-review-agent-sync --licence "<key>"`.
   - If the folder is not a BD Business Review Agent folder yet, offer `/bd-business-review-agent:setup` instead.
   Then run `bd-business-review-agent-sync --updates` and explain it plainly: whether automatic updates are on, and whether a newer
   version is available or downloaded but not yet installed in this folder. If automatic updates are off, ask
   "Shall I turn automatic updates on for you?" and, only on a clear yes, run `bd-business-review-agent-sync --enable-auto-update`
   and tell them to restart the Claude app; if they say no or it reports a problem, give them step 2's clicks instead.
2. If the user wants the newest version, tell them how to fetch it, because Claude cannot run `/plugin` for them:
   - Type `/plugin`, open **Marketplaces**, select **bd-agent-suite**, choose **Update marketplace**.
   - Recommend **Enable auto-update** there too, so future updates arrive by themselves.
   - Then start a new conversation. The new version installs into this folder automatically when it starts.
3. If the status shows pending changes on the current version, run `bd-business-review-agent-sync --init` to apply them now.
4. To show what's new, read `WHATS-NEW.md` in this folder and summarise the latest entries.

Client folders (`data/`) and the firm's settings (`config/data-paths.json`, `config/firm-profile.json`) are never changed by updates. Agent files the firm edited are backed up in `.bd-business-review-agent/backup/` before they are replaced; the firm's own permanent instructions belong in `CLAUDE.local.md`.
