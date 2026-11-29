# Keeping your BD Tax Agent up to date

The knowledge base (tax rules, rates by assessment year, calculators) is updated by the publisher and released through
the **BD Agent Suite** plugin. In June-July, when the budget, Finance Act and import-stage SROs land, updates may come
several times a week.

Use of this agent is governed by your **Client Licence Agreement** and the `LICENSE` file: it is for your own practice
only and may not be copied, shared or resold.

## Automatic updates (recommended)
Turn on auto-update once: in the Claude app open **Customize > Plugins > Marketplaces**, select **bd-agent-suite** and
turn on **Auto-update** (or ask Claude: `/bd-tax-agent:update`). New versions then download each time Claude opens and
install into this folder the next time a conversation starts here.

## Updating by hand
`/plugin` > **Marketplaces** > **bd-agent-suite** > **Update marketplace**, then start a new conversation in this folder.

## What updates never touch
- `input/`, `output/`, `inbox/` and anything you keep in `clients/`
- `CLAUDE.local.md` (put the firm's own permanent instructions there)
- An agent file you edited is saved to `.bd-tax-agent/backup/<date>/` before it is replaced.

## How to tell your copy is current
Ask Claude `/bd-tax-agent:update`, or open the dashboard's **Updates** page. `WHATS-NEW.md` lists what changed.
If an update's notes say `requirements.txt` changed, run `python -m pip install --user -r requirements.txt` again.
