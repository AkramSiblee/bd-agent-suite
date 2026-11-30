> **In the Audit Prep Agent:** put this module's client documents in `<engagement>/Input/02_Fraud_Brainstorming/` (the README there lists what goes in), and find results in `<engagement>/Output/02_Fraud_Brainstorming/`. Intermediate files go to `<engagement>/Working/02_Fraud_Brainstorming/`. Run it with `audit-suite run --home <engagement> --modules fraud_risk` or `/run-engagement`. Folder names below may describe the module's original standalone repository.

# Fraud Risk Brainstorming Documenter

Structures the ISA 240 / PCAOB AS 2401 / AU-C 240 mandatory engagement team
fraud discussion into audit-ready documentation: a pre-session checklist,
a Fraud Risk Brainstorming Memo, a Fraud Risk Register, and an
access-restricted Escalation Log — built from raw session notes across the
full audit lifecycle (planning, interim, final, and ad-hoc trigger-based
re-discussions), including group/component engagements.

## Setup

New machine with nothing installed yet (VS Code, Node, Python, Claude Code)?
See **`SETUP.md`** for the full first-time install walkthrough. If those are
already installed:

```bash
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -e ".[fraud_risk]"   # from the suite root
```

## Running it

Open this folder in VS Code, then open Claude Code and just ask it to run
the pipeline against an input package — **`CLAUDE.md`** has the full
operating sequence and Claude Code reads it automatically. In short:

```bash
python -m audit_suite.fraud_risk.cli ingest <engagement>/Input/02_Fraud_Brainstorming -o <engagement>/Working/02_Fraud_Brainstorming/ingested.json
# → Claude Code reads <engagement>/Working/02_Fraud_Brainstorming/ingested.json and writes
#   <engagement>/Working/02_Fraud_Brainstorming/topic_coverage.json, <engagement>/Working/02_Fraud_Brainstorming/register_rows.json,
#   <engagement>/Working/02_Fraud_Brainstorming/escalation_fields.json (see CLAUDE.md §2)
python -m audit_suite.fraud_risk.cli boilerplate --ingested <engagement>/Working/02_Fraud_Brainstorming/ingested.json --topic-coverage <engagement>/Working/02_Fraud_Brainstorming/topic_coverage.json
python -m audit_suite.fraud_risk.cli flag --ingested <engagement>/Working/02_Fraud_Brainstorming/ingested.json --topic-coverage <engagement>/Working/02_Fraud_Brainstorming/topic_coverage.json --escalation-fields <engagement>/Working/02_Fraud_Brainstorming/escalation_fields.json -o <engagement>/Working/02_Fraud_Brainstorming/flags.json
python -m audit_suite.fraud_risk.cli export --ingested <engagement>/Working/02_Fraud_Brainstorming/ingested.json --topic-coverage <engagement>/Working/02_Fraud_Brainstorming/topic_coverage.json --flags <engagement>/Working/02_Fraud_Brainstorming/flags.json --register <engagement>/Working/02_Fraud_Brainstorming/register_rows.json --escalation-fields <engagement>/Working/02_Fraud_Brainstorming/escalation_fields.json -o output
```

## What's in this repo

```
docs/            Full methodology (Skill-Workflow-Spec) and data contract (IO-Spec)
skills/          Portable Claude Skill version, installable independent of this repo
src/             The pipeline: ingestion, topics catalog, schema, boilerplate check,
                 flag engine, framework_terms (ISA/PCAOB/AU-C terminology + citations),
                 CLI, and export/ (memo, register, escalation log, checklist, handoffs)
<engagement>/Input/02_Fraud_Brainstorming/   Group, recurring, ISA fixture — exercises the J-block,
                 boilerplate detection, thin/bad-rebuttal and fraud-triangle-skew cases
tests/fraud_risk/fixtures/castellan/   Single-entity, first-year, PCAOB fixture — exercises the
                 K-block, PCAOB terminology, missing-attendee/incident-routing/
                 required-session hard gates, and the "good content" calibration cases
<engagement>/Input/02_Fraud_Brainstorming/*/worked_example/   Each fixture's validated topic_coverage.json /
                 register_rows.json / escalation_fields.json / flags.json, plus that
                 fixture's full generated output — copy into <engagement>/Working/02_Fraud_Brainstorming/ to skip the
                 judgment step when testing a code change
tests/           score_against_answer_key.py (Thornbury) and score_castellan_answer_key.py
                 (Castellan) — each grades a run against that fixture's built-in answer key
<engagement>/Working/02_Fraud_Brainstorming/         Scratch space for a given engagement's intermediate JSON files (gitignored)
<engagement>/Output/02_Fraud_Brainstorming/          Where a run's deliverables land (gitignored)
```

## Testing a pipeline change

```bash
python tests/fraud_risk/score_against_answer_key.py <engagement>/Input/02_Fraud_Brainstorming <engagement>/Working/02_Fraud_Brainstorming/topic_coverage.json <engagement>/Working/02_Fraud_Brainstorming/flags.json
python tests/fraud_risk/score_castellan_answer_key.py tests/fraud_risk/fixtures/castellan <engagement>/Working/02_Fraud_Brainstorming/topic_coverage.json <engagement>/Working/02_Fraud_Brainstorming/flags.json
```

Test against both — they exercise different branches (group/recurring/ISA
vs. single-entity/first-year/PCAOB), and this checks structural regressions
only, not whether the actual memo output reads well.

## Cross-tool handoffs

This tool exports two files other automations in the same audit suite
consume directly — see `<engagement>/Working/02_Fraud_Brainstorming/handoff_je_testing_agent.json` and
`<engagement>/Working/02_Fraud_Brainstorming/handoff_risk_assessment_memo_generator.json`, and IO-Spec §5.6–5.7
for the schema.

## FAQ

**What is this agent for?**
It turns the raw notes from an engagement team's mandatory ISA 240 / PCAOB
AS 2401 / AU-C 240 fraud discussion into finished deliverables: a Fraud Risk
Brainstorming Memo, a Fraud Risk Register, an access-restricted Escalation
Log, and pre-session checklists. Claude Code does the reading-comprehension
judgment (did the team actually, meaningfully discuss each required topic);
deterministic Python code does the parsing, rule-based flagging, and
Word/Excel generation.

**Where do I put my input files?**
In a new folder of their own, e.g. `<engagement>/Input/02_Fraud_Brainstorming/<client_name>/`, alongside
the two example folders. That folder needs exactly one `.xlsx` workbook
(Engagement Metadata, Team & Components, Session Log, Known/Suspected Fraud
Log, Whistleblower Hotline Log, and Prior-Year Memo Excerpt tabs) plus one
`.docx` file per session/component, named as referenced in the Session Log
tab. Use `<engagement>/Input/02_Fraud_Brainstorming/` or `tests/fraud_risk/fixtures/castellan/` as a
template for the tab/column layout.

**How do I actually provide the input to the agent?**
Run `python -m audit_suite.fraud_risk.cli ingest <your_folder> -o <engagement>/Working/02_Fraud_Brainstorming/ingested.json`, then
tell Claude Code to continue — it reads `CLAUDE.md` and works through the
rest of the operating sequence automatically (topic-coverage judgment,
boilerplate check, flagging, export).

**Where does the output get saved?**
`<engagement>/Output/02_Fraud_Brainstorming/` at the repo root, once you run the `export` CLI step: the memo
(`.docx`), the Fraud Risk Register (`.xlsx`), the Escalation Log (`.xlsx`),
one checklist per session type (`.docx`), and the two cross-tool handoff
JSON files. `<engagement>/Output/02_Fraud_Brainstorming/` and `<engagement>/Working/02_Fraud_Brainstorming/` are both gitignored — they're
per-engagement local files, not something that gets pushed to GitHub.

**Does any of my data leave my machine?**
No Anthropic API key is used anywhere in this pipeline. The judgment step
runs as Claude Code itself (the agent you're already talking to), not a
separate API call — see the "Division of labor" section of `CLAUDE.md`.

**What format do my session notes need to be in?**
Format-agnostic — plain text, bullet points, or a transcript, as long as
it's a `.docx` file referenced by the Session Log tab. There's no required
template for the notes themselves; the agent reads for content, not layout.

**Is the output ready to hand to the audit team as-is?**
Not without a human read-through. Step 6 of `CLAUDE.md` requires opening the
generated memo, checking every "Evidenced" line traces to a real excerpt,
and confirming the hard gates in the Open Items section make sense — then
reporting the memo's status (Draft vs. Final) to the team. A memo is
watermarked DRAFT automatically if any hard gate is still open.

**What's a "hard gate" vs. a "flag"?**
Hard gates block the memo from being marked Final (e.g. no final session
logged, a known incident never routed for review) — see Skill-Workflow-Spec
§8. Graduated flags surface calibration concerns (a thin rebuttal, a topic
only mentioned in passing) without blocking sign-off. Both are computed
deterministically by `src/audit_suite/fraud_risk/flag_engine.py` from what you and the notes
actually recorded — never inferred or guessed.

**Can I run this on a real engagement, not just the two sample fixtures?**
Yes — that's the intended use. `<engagement>/Input/02_Fraud_Brainstorming/` and
`tests/fraud_risk/fixtures/castellan/` exist only to validate the pipeline (and to show
you the expected input layout); a real engagement is just another folder
under `<engagement>/Input/02_Fraud_Brainstorming/` (or anywhere you point `ingest` at) with your own
workbook and session notes.

**I changed something in `src/` — how do I check I didn't break anything?**
See "Testing a pipeline change" above — score both fixtures, not just one;
they deliberately exercise different code paths (group/recurring/ISA vs.
single-entity/first-year/PCAOB).
