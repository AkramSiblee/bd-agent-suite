---
name: licence
description: Show the BD Agent Suite licence (firm, agents, end date) or enter a new licence key. Use when the user asks about their licence, a trial ending, renewing, or has received a new key.
allowed-tools: Bash(bd-suite:*)
---
# BD Agent Suite licence

1. Run `bd-suite status` and explain in plain words: who the licence is for, which agents it includes, when it ends, and
   where each agent is installed.
2. If the user has a new key (it starts with `BD1.`), run `bd-suite licence --set "<key>"` and confirm what it now includes.
   If it adds agents that are not installed yet, offer `/bd-suite:setup` to install them.
3. If the licence has ended or is about to, tell them to contact their BD Agent Suite provider. Their client files are
   never changed or deleted by the licence check.
