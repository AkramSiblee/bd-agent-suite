import importlib.util
import json
import os
import tempfile

_root = os.path.join(os.path.dirname(__file__), "..")
_spec = importlib.util.spec_from_file_location("build_output", os.path.join(_root, "tools", "io", "build_output.py"))
bo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bo)


def test_all_formats_build_from_sample_spec():
    spec = json.load(open(os.path.join(_root, "tools", "io", "sample_spec.json"), encoding="utf-8"))
    out = tempfile.mkdtemp()
    for fmt, fn in bo.BUILD.items():
        p = os.path.join(out, "t." + fmt)
        fn(spec, p)
        assert os.path.getsize(p) > 5000, fmt


def test_number_formatting():
    assert bo._fmt(1377000) == "1,377,000" and bo._fmt(-154200) == "-154,200" and bo._fmt(0.5) == "0.50"
