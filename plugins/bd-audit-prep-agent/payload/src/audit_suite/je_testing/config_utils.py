"""Merge an engagement's JE settings over the shipped defaults.

    python -m audit_suite.je_testing.config_utils --base default_config.yaml --overlay engagement_config.yaml --out config_used.yaml

The overlay holds only what differs for the engagement (materiality, period ends,
related-party list, restricted accounts ...). The merged file is what the run uses;
it is written to Working/07_JE_Testing/ and its parameters are reproduced in the
workpaper's Rule_Configuration_Used tab.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml


def merge_configs(base: Path, *overlays: Path, out: Path) -> Path:
    """Default config <- derived overlay <- engagement overlay (later wins; nested dicts merged)."""
    merged = yaml.safe_load(Path(base).read_text(encoding="utf-8"))
    for ov in overlays:
        if ov and Path(ov).is_file():
            for k, v in (yaml.safe_load(Path(ov).read_text(encoding="utf-8")) or {}).items():
                merged[k] = {**merged.get(k, {}), **v} if isinstance(v, dict) and isinstance(merged.get(k), dict) else v
    Path(out).write_text(yaml.safe_dump(merged, sort_keys=False), encoding="utf-8")
    return Path(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Merge JE engagement settings over the defaults.")
    p.add_argument("--base", required=True, type=Path)
    p.add_argument("--overlay", action="append", type=Path, default=[])
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args(argv)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    merge_configs(a.base, *a.overlay, out=a.out)
    print(f"Config used: {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
