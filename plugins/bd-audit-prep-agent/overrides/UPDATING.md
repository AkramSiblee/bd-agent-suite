# Keeping your BD Audit Prep Agent up to date

The agent (audit modules, knowledge files, Bangladesh calendars, templates) is updated by the publisher and released
through the **BD Agent Suite** plugin.

- **Automatic updates (recommended).** Turn on auto-update for the `bd-agent-suite` marketplace: in the Claude app,
  **Customize > Plugins > Marketplaces > bd-agent-suite > Auto-update**, or in the Code tab `/plugin` > Marketplaces >
  bd-agent-suite > Enable auto-update. New versions then download when Claude opens and install into this folder the
  next time a conversation starts here.
- **By hand.** `/plugin` > Marketplaces > bd-agent-suite > Update marketplace, then start a new conversation here.
- **Check the version.** Ask Claude "which version is installed?" (`/bd-audit-prep-agent:update`), or open the
  BD Agent Suite Dashboard's Updates page.

What updates never touch: everything in `engagements/` (your clients) and the firm's own files in `knowledge/firm/`.
If the firm edited an agent file, the old copy is kept in `.bd-audit-prep-agent/backup/` before it is replaced; put
permanent firm instructions in `CLAUDE.local.md` instead.
