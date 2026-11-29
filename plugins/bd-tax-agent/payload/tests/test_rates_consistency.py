import json
import os

from calc_common import load_csv, load_rates

TAGS = {"[V]", "[S]", "[S-press]", "[verify]"}


def test_corporate_csv_sane():
    for r in load_csv("corporate_rates_by_ay.csv"):
        assert r["tag"] in TAGS, r
        s, b = float(r["rate_standard"]), float(r["rate_bank_transfer"])
        assert 0 < b <= s < 0.5, r
        assert r["last_verified"] and r["source"], r


def test_thresholds_csv_matches_json():
    rates = load_rates()["individual"]
    for r in load_csv("thresholds_by_category_by_ay.csv"):
        blk = rates.get("AY" + r["assessment_year"])
        if blk is None or r["category"] not in blk.get("thresholds", {}):
            continue
        assert blk["thresholds"][r["category"]] == int(r["threshold_bdt"]), r


def test_individual_blocks_tagged():
    for k, blk in load_rates()["individual"].items():
        assert blk["tag"] in TAGS, k
        if blk["slabs"]:
            assert blk["slabs"][-1][0] is None
            assert all(0 < s[1] < 0.5 for s in blk["slabs"])


def test_all_csv_tags_valid():
    for name in ("wht_rates_by_section_and_date.csv", "turnover_tax_rates.csv", "excise_bank_balance_slabs_by_fy.csv",
                 "excise_air_tickets.csv", "customs_tariff_structure.csv", "deadlines_calendar.csv"):
        for r in load_csv(name):
            assert r["tag"] in TAGS, (name, r)


def test_bill_vs_act_threshold_in_conflicts():
    txt = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "conflicts_to_confirm.md"), encoding="utf-8").read()
    assert "375,000" in txt and "400,000" in txt
