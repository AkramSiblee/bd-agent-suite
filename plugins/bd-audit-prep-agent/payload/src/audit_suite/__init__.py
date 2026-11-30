"""Audit Prep Agent.

One package, eight modules that cover an external audit from planning to binder
(the Python package is ``audit_suite``; the command is ``audit-suite``):

- ``audit_suite.risk_memo``      ISA 315 risk assessment memo and risk matrix (planning)
- ``audit_suite.fraud_risk``     ISA 240 fraud brainstorming memo, register and escalation log (planning)
- ``audit_suite.pbc``            PBC list build, receipt tracking and client chase (requests)
- ``audit_suite.confirmations``  bank / AR / legal / intercompany confirmations (evidence)
- ``audit_suite.leases``         IFRS 16 / ASC 842 lease abstraction and recalculation (evidence)
- ``audit_suite.revenue``        IFRS 15 / ASC 606 customer contract review (evidence)
- ``audit_suite.je_testing``     15-rule journal-entry anomaly screen (fieldwork)
- ``audit_suite.audit_prep``     GL/TB intake, lead schedules, reconciliations, JE testing,
                                 sampling, SoD, variance analysis and the indexed binder

Each module can be used on its own; ``audit-suite`` (``audit_suite.cli``) runs them together.
"""
# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("bd-audit-prep-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

__version__ = "0.1.0"
