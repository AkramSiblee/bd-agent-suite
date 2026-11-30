# Keeping your BD Business Review Agent up to date

The agent (skills, scripts, industry models, Bangladesh tax and Bangladesh Bank rules) is updated by the publisher and
released through the **BD Agent Suite** plugin.

- **Automatic updates (recommended).** Turn on auto-update for the `bd-agent-suite` marketplace: in the Claude app,
  **Customize > Plugins > Marketplaces > bd-agent-suite > Auto-update**, or in the Code tab `/plugin` > Marketplaces >
  bd-agent-suite > Enable auto-update. New versions then download when Claude opens and install into this folder the
  next time a conversation starts here.
- **By hand.** `/plugin` > Marketplaces > bd-agent-suite > Update marketplace, then start a new conversation here.
- **Check the version.** Ask Claude "which version is installed?" (`/bd-business-review-agent:update`), or open the
  BD Agent Suite Dashboard's Updates page.

What updates never touch: the client folders in `data/` and the firm's settings in `config/data-paths.json` and
`config/firm-profile.json`. If the firm edited another agent file, the old copy is kept in
`.bd-business-review-agent/backup/` before it is replaced; put permanent firm instructions in `CLAUDE.local.md` instead.
