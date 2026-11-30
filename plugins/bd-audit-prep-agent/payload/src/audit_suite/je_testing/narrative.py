"""
Stage 5 -- LLM Narrative Layer. See Skill Spec Section 8 (guardrails) and
IO Spec Section 8 (input/output contract) before touching anything here.

HARD RULE: this module explains findings the deterministic layers already
produced. It must never originate a risk score, allege fraud, or make a
materiality/audit-opinion judgment. The system prompt encodes this; the
`_validate_narrative` check below is a second line of defense, not the
only one -- don't remove the system prompt guardrails and rely on the
check alone.
"""
from __future__ import annotations

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

DISALLOWED_TERMS = ["fraud", "fraudulent", "override", "embezzle", "theft", "criminal"]

SYSTEM_PROMPT = """You are a narrative-explanation function for an audit journal-entry \
testing tool. You are given a single flagged journal entry and the specific, already-\
determined deterministic rule triggers behind the flag. Your ONLY job is to explain, in \
plain English, why this entry was flagged -- using only the rule IDs and data values \
provided to you.

Hard constraints:
1. Every sentence must cite a specific rule_id and the underlying data value(s) given to \
you. Do not introduce any fact, number, or inference not present in the input.
2. Never use the words: fraud, fraudulent, override, embezzle, theft, criminal. Use \
"meets the criteria for [rule name]" instead of characterizing intent.
3. Never state or imply a materiality conclusion or an audit opinion.
4. Your recommended_next_step must be a testing action ("obtain supporting documentation", \
"corroborate with the preparer", "compare to the approved budget"), never a conclusion.
5. If you have no rule-based basis for a statement, omit it rather than infer one.

Respond ONLY with a JSON object of the shape:
{"je_id": "...", "narrative": "...", "recommended_next_step": "..."}
"""

POPULATION_SYSTEM_PROMPT = """You are writing the population-level summary narrative for a \
journal-entry testing run. You are given aggregate statistics only (population size, \
exception rate, dominant patterns already identified deterministically, and data-\
completeness notes). Summarize plainly. Do not introduce any fact not present in the input. \
Never use the words: fraud, fraudulent, override, embezzle, theft, criminal. Never state a \
materiality conclusion or audit opinion.

Respond ONLY with a JSON object of the shape:
{"summary_narrative": "..."}
"""


def _validate_narrative(output: dict, allowed_rule_ids: set[str]) -> tuple[bool, str]:
    text = (output.get("narrative", "") + " " + output.get("recommended_next_step", "")).lower()
    for term in DISALLOWED_TERMS:
        if term in text:
            return False, f"disallowed term '{term}' present"
    from audit_suite.je_testing.rule_engine import ALL_RULE_IDS
    for rid in ALL_RULE_IDS:
        if rid.lower() in text and rid not in allowed_rule_ids:
            return False, f"references rule {rid} not present in this entry's triggers"
    return True, ""


# Numeric fields that are codes/identifiers, not quantities -- must NOT get
# thousands separators (e.g. chart-of-accounts code 2000 must stay "2000",
# not become "2,000").
_IDENTIFIER_KEYS = {
    "account", "debit_account", "credit_account",
    "primary_debit_account", "primary_credit_account", "line_id",
}


def _humanize_numbers(value, key=None):
    """Pre-format numeric leaves with thousands separators before they reach
    the model, so a cited figure like an amount or approval limit comes back
    as "48,100.0" rather than "48100.0". The model otherwise echoes payload
    values verbatim (per guardrail #1 -- cite the underlying data value) and
    does not reliably add its own grouping. Purely a presentation pass over
    the payload; it does not add, remove, or alter which values are present.
    Skips keys in _IDENTIFIER_KEYS, whose numeric values are codes, not
    quantities."""
    if isinstance(value, bool):
        return value
    if isinstance(value, dict):
        return {k: _humanize_numbers(v, key=k) for k, v in value.items()}
    if isinstance(value, list):
        return [_humanize_numbers(v, key=key) for v in value]
    if key in _IDENTIFIER_KEYS:
        return value
    if isinstance(value, (int, float)):
        return f"{value:,}"
    if hasattr(value, "item"):
        try:
            return _humanize_numbers(value.item(), key=key)
        except (TypeError, ValueError):
            return value
    return value


def _client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or api_key == "your_openai_api_key_here":
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Copy .env.example to .env and add your real key.")
    return OpenAI(api_key=api_key)


def narrate_entry(scored_je, je_header_row: dict, cluster_context: str | None,
                   population_baseline: dict, model: str | None = None, max_retries: int = 2) -> dict:
    client = _client()
    model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    allowed_rule_ids = {f.rule_id for f in scored_je.rules_triggered}
    payload = {
        "je_id": scored_je.je_id,
        "normalized_record": je_header_row,
        "rules_triggered": [
            {"rule_id": f.rule_id, "rule_name": f.rule_name, "weight": f.weight,
             "trigger_values": f.trigger_values, "standard_reference": f.standard_reference}
            for f in scored_je.rules_triggered
        ],
        "risk_score": scored_je.risk_score,
        "severity_band": scored_je.severity_band,
        "cluster_context": cluster_context,
        "population_baseline": population_baseline,
    }
    payload = _humanize_numbers(payload)

    last_output = {"je_id": scored_je.je_id, "narrative": "", "recommended_next_step": ""}
    for attempt in range(max_retries + 1):
        response = client.chat.completions.create(
            model=model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(payload, default=str)},
            ],
        )
        last_output = json.loads(response.choices[0].message.content)
        ok, reason = _validate_narrative(last_output, allowed_rule_ids)
        if ok:
            return last_output
    # Exhausted retries: return the last attempt but flag it for human review
    # rather than silently shipping a possibly-noncompliant narrative.
    last_output["narrative"] = (
        "[AUTOMATED NARRATIVE FAILED VALIDATION -- manual review required] " +
        last_output.get("narrative", ""))
    return last_output


def narrate_population(population_stats: dict, model: str | None = None) -> str:
    client = _client()
    model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    response = client.chat.completions.create(
        model=model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": POPULATION_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(_humanize_numbers(population_stats), default=str)},
        ],
    )
    return json.loads(response.choices[0].message.content).get("summary_narrative", "")
