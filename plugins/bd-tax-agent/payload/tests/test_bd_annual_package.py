"""Runs the engine scenario package (core scenarios, category sweep, data-defect cases)."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("run_package", os.path.join(HERE, "bd_annual", "scenario_package", "run_package.py"))
pkg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pkg)


def _check(results):
    bad = [r for r in results if not r[2]]
    assert results and not bad, "\n".join("%s %s: %s" % (r[0], r[1], r[3]) for r in bad)


def test_core_scenarios():
    _check(pkg.run_core())


def test_category_sweep():
    _check(pkg.run_sweep())


def test_data_defects():
    _check(pkg.run_defects())
