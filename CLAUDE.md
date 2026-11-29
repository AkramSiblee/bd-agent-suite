# BD Agent Suite - working notes for Claude

This folder is the Claude Code plugin marketplace for the Bangladesh agents. Read `README.md` for layout, release
and licence steps. It mirrors the CPA Agent Suite (installed at `~/.claude/plugins/marketplaces/cpa-agent-suite/`),
which is the reference for every design choice.

## Rules
- The source agents live beside this folder (`../bd_tax_agent`, `../bd_Audit_Prep_Agent`,
  `../business-plan-review-agent-BD`). The build only reads them; never edit a source agent from here without asking.
- Edit shared code in `shared/`, never the generated copies in `plugins/*/` (payload/, payload-manifest.json,
  agent_sync.py, bd_licence.py, dashboard/, bin/ are overwritten by `python build/build.py <agent>`).
- Never commit or print the private key (`~/.bd-agent-suite-publisher/licence_private_key.pem`).
- Test installs in a scratch folder with `BD_SUITE_HOME` pointed at a temp folder, so the real licence folder is untouched.
- Commit/push only when the user asks.

## Status (2026-11-28)
- Done: `bd-tax-agent` 0.1.0 built and tested (install, licence gate, 123 agent tests passing, update with backup,
  client data kept, unrelated folders untouched).
- Next: package `bd-audit-prep-agent` (source `../bd_Audit_Prep_Agent`; data `engagements/`, demo `sample_engagement_bd`),
  then `bd-business-review-agent` (exclude `sales/`, `developer/`), then the `bd-suite` hub
  (one key installs all, like `cpa-suite` with `suite_agents.json`).
- Open gaps: tools-level licence check (`require()`) not yet added to the BD calculators.
- GitHub: `AkramSiblee/bd-agent-suite` (private), branch `main`.
