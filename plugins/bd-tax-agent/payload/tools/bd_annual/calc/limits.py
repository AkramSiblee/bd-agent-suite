"""Year-dependent limits for the engine: s.55 caps and Third Schedule cost rules
(reference/deduction_limits_by_ay.json) and depreciation rates (reference/depreciation_rates_third_schedule.csv)."""
import json
import os

from calc_common import REF, ay_start, load_csv, norm_ay


def limits_for(ay):
    ay = norm_ay(ay)
    with open(os.path.join(REF, "deduction_limits_by_ay.json"), encoding="utf-8") as f:
        data = json.load(f)
    for p in data["periods"]:
        if ay_start(p["ay_from"]) <= ay_start(ay) <= ay_start(p["ay_to"]):
            return p
    raise ValueError("No s.55 / Third Schedule limits stored for AY %s [verify]" % ay)


def depreciation_classes():
    return {r["asset_class"]: r for r in load_csv("depreciation_rates_third_schedule.csv")}
