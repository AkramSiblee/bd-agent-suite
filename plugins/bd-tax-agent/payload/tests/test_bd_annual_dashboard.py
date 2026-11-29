"""The workbook Dashboard must agree with the engine. Recalculates filled workbooks with LibreOffice (soffice) and
compares every mapped Dashboard row. Skips (passes with a note) when LibreOffice is not installed."""
import json
import os
import shutil
import subprocess
import tempfile

from openpyxl import load_workbook

from bd_annual.build_intake_workbook import DASH_ROWS, DASH_TO_ENGINE, build
from bd_annual.engine import compute

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "tests", "bd_annual", "scenario_package", "1_core_scenarios")


def _soffice():
    for c in ("soffice", r"C:\Program Files\LibreOffice\program\soffice.exe", "/usr/bin/soffice",
              "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        if shutil.which(c) or os.path.isfile(c):
            return c
    return None


def _recalc_all(intakes):
    exe = _soffice()
    if not exe:
        print("SKIP dashboard test: LibreOffice not installed")
        return None
    d = tempfile.mkdtemp()
    paths = []
    for name, j in intakes:
        p = os.path.join(d, name + ".xlsx")
        build(p, j)
        paths.append(p)
    out = os.path.join(d, "out")
    os.makedirs(out)
    subprocess.run([exe, "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", out] + paths,
                   capture_output=True, timeout=300, check=True)
    return {os.path.basename(p)[:-5]: load_workbook(os.path.join(out, os.path.basename(p)), data_only=True)["Dashboard"]
            for p in paths}


def test_dashboard_matches_engine():
    intakes = [("full", json.load(open(os.path.join(ROOT, "templates", "company_intake_full_example.json"), encoding="utf-8")))]
    for f in sorted(os.listdir(PKG)):
        if f.endswith(".json") and not f.endswith(".expected.json"):
            intakes.append((f[:-5], json.load(open(os.path.join(PKG, f), encoding="utf-8"))))
    sheets = _recalc_all(intakes)
    if sheets is None:
        return
    bad = []
    for name, j in intakes:
        res = compute(j)
        ws = sheets[name]
        for i, (row, _label, _f) in enumerate(DASH_ROWS):
            if row not in DASH_TO_ENGINE:
                continue
            v, e = ws.cell(row=4 + i, column=2).value, res.get(DASH_TO_ENGINE[row], 0.0)
            if not isinstance(v, (int, float)) or abs(v - e) > 0.01:
                bad.append("%s %s: dashboard %r engine %r" % (name, row, v, e))
    assert not bad, "\n".join(bad)
