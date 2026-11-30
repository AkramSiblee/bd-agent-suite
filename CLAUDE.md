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
- Done 2026-11-29: `bd-audit-prep-agent` 0.1.0 (data `engagements/`, firm files `knowledge/firm/`; demos `--sample bd` and
  `--with-samples`; 620 tests pass installed, 1 skipped). The 27 "pending changes" in the source were CRLF-corrupted PDFs
  (restored from git, nothing committed). Both agents' CLAUDE.md get the licence section at build time. `build.py` and
  `agent_sync.py` use extended-length paths (deep test fixtures exceed 260 characters); this repo needs
  `git config core.longpaths true`.
- Done 2026-11-29: `bd-business-review-agent` 0.1.0 (excludes `developer/`, `sales/`, `docs/`; data `data/`, firm files
  `config/data-paths.json` and `config/firm-profile.json`; practice clients `SAMPLE-Client` and `SAMPLE-5Y-Manufacturing`
  shipped from `overrides/data/`; `data-paths.json` defaults to the local `data/` folder and SAMPLE-Client). Its tests stay
  in the source (`developer/test-cases/*/check_case.py`, desktop Excel); installed check: `scripts/verify_setup.py`,
  `profile_inputs.py`, `model5y/run_all.py` on the sample. `build.py` replace/append now match CRLF working copies.
  Hub 0.1.2 lists all three agents. The source's tb-import test now writes to `developer/_scratch/` (fixed in source
  commit after fc36c72; `--refresh-samples` regenerates the shipped samples).
- All three BD agents are packaged.
- 2026-11-30 QA of the installed audit prep and business review agents: fixes released as 0.1.1 of both (audit: JE screen
  on Bangladesh GL extracts, step pinning; review: income year from the client profile, profiler checks, TDS overdue,
  console encoding). Open recommendations: Bangladesh sample for the business review and for audit modules 1-6,
  lakh/crore number style in reports, remaining English strings in Bangla outputs, US standard citations in audit outputs.
- Done 2026-11-29: `bd-tax-agent` 0.2.0 (Canadian-agent parity: engine v2, RJSC documents, communications, reports,
  10 new domains); the build inserts the licence check into every file in the agent's `licence_check` globs
  (`build.py` `inject_licence`); 195 shipped tests pass with a licence, tools exit 3 without one.
- GitHub: `AkramSiblee/bd-agent-suite` (public), branch `main`. Firms: `/plugin marketplace add AkramSiblee/bd-agent-suite`.
