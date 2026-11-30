"""Audit Prep Agent — deterministic core for external financial statement audit-readiness prep.

See /docs (or the project's skill-and-workflow spec) for the full module map.
This package intentionally makes zero LLM calls at runtime in its core modules;
the few LLM-assisted touchpoints (PBC free-text parsing, confirmation-document
extraction, variance-narrative drafting) are isolated behind small, clearly
marked extension points -- see pbc_tracker.py, confirmations.py, and
variance_narrative.py.
"""

__version__ = "0.1.0"
