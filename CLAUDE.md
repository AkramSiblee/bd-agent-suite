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

## Status (2026-11-29)
- Done: `bd-tax-agent` 0.1.0 built and tested (install, licence gate, 123 agent tests passing, update with backup,
  client data kept, unrelated folders untouched). `bd-suite` hub 0.1.0 (licence/install/status/shortcut/updates,
  setup + licence skills; dashboard overview, agent page, tasks tested). Dashboard agent list fixed (was the CPA list).
- Next: package `bd-audit-prep-agent` (source `../bd_Audit_Prep_Agent`; data `engagements/`, demo `sample_engagement_bd`;
  commit its pending changes first), then `bd-business-review-agent` (exclude `sales/`, `developer/`).
- Done 2026-11-29: `bd-tax-agent` 0.2.0 (Canadian-agent parity: engine v2, RJSC documents, communications, reports,
  10 new domains); the build inserts the licence check into every file in the agent's `licence_check` globs
  (`build.py` `inject_licence`); 195 shipped tests pass with a licence, tools exit 3 without one.
- GitHub: `AkramSiblee/bd-agent-suite` (public), branch `main`. Firms: `/plugin marketplace add AkramSiblee/bd-agent-suite`.
