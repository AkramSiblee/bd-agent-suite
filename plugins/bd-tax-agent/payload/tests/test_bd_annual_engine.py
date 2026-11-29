"""Annual company engine v2: depreciation, s.55 caps, losses, turnover-tax carry-forward, surcharge, ss.22-23,
advance tax, validation and the Excel intake round trip. Expected figures are worked by hand in the comments."""
import json
import os
import tempfile

from bd_annual.build_intake_workbook import build
from bd_annual.calc.depreciation import compute_depreciation
from bd_annual.calc.disallowances import compute_disallowances
from bd_annual.calc.losses import compute_loss_setoff
from bd_annual.engine import IntakeError, compute
from bd_annual.intake.excel_reader import read_workbook

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _full():
    return json.load(open(os.path.join(ROOT, "templates", "company_intake_full_example.json"), encoding="utf-8"))


def _base(**kw):
    d = {"company_name": "Test Co", "assessment_year": "2026-27", "category": "non_listed_company",
         "turnover": 100_000_000, "accounting_profit": 10_000_000}
    d.update(kw)
    return d


def test_depreciation_schedule():
    # machinery: initial 25% x 12m = 3m; normal 10% x (30m + 12m - 3m) = 3.9m
    # car: cost capped at 6m (AY 2026-27) -> 10% = 600k; computers 25% x 3m = 750k; building 10% x 40m = 4m
    r = compute(_full())
    assert r["tax_depreciation"] == 12_250_000
    rows = {x["description"]: x for x in r["depreciation_schedule"]}
    assert rows["Machinery pool"]["initial"] == 3_000_000 and rows["Machinery pool"]["normal"] == 3_900_000
    assert rows["Director car"]["cost_disallowed"] == 2_500_000 and rows["Director car"]["allowance"] == 600_000
    assert rows["Old generator (sold)"]["allowance"] == 0


def test_car_cap_by_year():
    a = [{"asset_class": "motor_vehicle_not_for_hire", "additions": 8_500_000, "passenger_car": True}]
    assert compute_depreciation(a, "2025-26")["total_allowance"] == 300_000   # 30 lakh cap x 10%
    assert compute_depreciation(a, "2026-27")["total_allowance"] == 600_000   # 60 lakh cap x 10%


def test_accelerated_depreciation():
    a = [{"description": "Plant", "asset_class": "machinery_plant", "additions": 100_000_000, "accelerated_year": 1}]
    r = compute_depreciation(a, "2026-27")
    assert r["total_allowance"] == 60_000_000 and r["rows"][0]["closing_wdv"] == 40_000_000
    a2 = [{"asset_class": "machinery_plant", "opening_wdv": 40_000_000, "cost": 100_000_000, "accelerated_year": 2}]
    assert compute_depreciation(a2, "2026-27")["total_allowance"] == 40_000_000


def test_s55_caps():
    # profit 48.45m: entertainment cap 4% x (48.45m + 3.5m) = 2.078m -> 1.422m disallowed
    # promotion cap 1% x 850m = 8.5m -> 0.5m; travel 0.5% x 850m = 4.25m -> 0.75m; perquisites over 25 lakh: 0.7m + 0.2m
    r = compute(_full())
    items = {i["code"]: i["disallowed"] for i in r["disallowance_items"]}
    assert items == {"s55_entertainment": 1_422_000, "s55_promotion": 500_000, "s55_overseas_travel": 750_000,
                     "s55_royalty": 0, "s55_perquisites": 900_000, "s55_non_bank": 0}
    assert r["s55_disallowed"] == 3_572_000


def test_non_bank_rule():
    # 60% of payments outside banks (> 50%) -> 25% of the non-bank amount
    r = compute_disallowances({"payments_total_excl_salary_rent_raw_materials": 10_000_000, "payments_non_bank": 6_000_000},
                              "2026-27", 100_000_000, 5_000_000)
    assert r["total_disallowed"] == 1_500_000
    r2 = compute_disallowances({"payments_total_excl_salary_rent_raw_materials": 10_000_000, "payments_non_bank": 5_000_000},
                               "2026-27", 100_000_000, 5_000_000)
    assert r2["total_disallowed"] == 0          # exactly 50% is not "more than 50%"


def test_promotion_cap_before_fa2026():
    r = compute_disallowances({"promotion": 1_000_000}, "2025-26", 100_000_000, 0)
    assert r["total_disallowed"] == 500_000     # 0.5% of turnover before FA 2026


def test_losses_six_years():
    # AY 2019-20 loss: last usable AY 2025-26 -> expired in 2026-27; AY 2022-23 loss used in full
    r = compute(_full())
    assert r["losses_set_off"] == 6_000_000
    sched = {x["assessment_year"]: x for x in r["loss_schedule"]}
    assert sched["2019-20"]["expired"] and sched["2022-23"]["carried_forward"] == 0
    r2 = compute_loss_setoff([{"assessment_year": "2020-21", "amount": 9_000_000}], "2026-27", 4_000_000)
    assert r2["used"] == 4_000_000 and r2["rows"][0]["carried_forward"] == 5_000_000
    assert any("last year" in f for f in r2["flags"])


def test_full_example_totals():
    # taxable 52.022m - 6m = 46.022m; 27.5% = 12,656,050; turnover tax 1% x 850m = 8.5m;
    # b/f turnover tax 800k used (headroom 4.156m); credits 11.2m; early filing rebate capped at 25,000
    r = compute(_full())
    assert r["taxable_income"] == 46_022_000 and r["normal_tax"] == 12_656_050
    assert r["turnover_tax"] == 8_500_000 and r["turnover_tax_bf_used"] == 800_000
    assert r["income_tax"] == 11_856_050 and r["total_tax"] == 11_856_050
    assert r["filing_adjustment"] == -25_000 and r["balance_payable"] == 631_050
    assert r["advance_tax_next_year"] == 5_656_050
    assert [i["due"] for i in r["advance_tax_plan"]["instalments"]] == ["2026-09-15", "2026-12-15", "2027-03-15", "2027-06-15"]


def test_turnover_tax_bf_cannot_go_below_floor():
    # normal 2.75m vs turnover tax 1m: headroom 1.75m, so only 1.75m of a 3m b/f is used
    r = compute(_base(turnover_tax_bf=3_000_000))
    assert r["turnover_tax_bf_used"] == 1_750_000 and r["income_tax"] == 1_000_000
    assert r["turnover_tax_cf"] == 1_250_000


def test_tobacco_surcharge():
    r = compute(_base(category="tobacco"))
    # 45% x 10m = 4.5m; turnover tax 3% x 100m = 3m; surcharge 2.5% x 10m = 250k
    assert r["income_tax"] == 4_500_000 and r["tobacco_surcharge"] == 250_000 and r["total_tax"] == 4_750_000


def test_listed_distribution_taxes():
    r = compute(_base(category="listed_ge10pct_float",
                      dividends={"post_tax_profit": 20_000_000, "cash_dividend": 2_000_000, "stock_dividend": 3_000_000}))
    # s.22: 10% x (30% x 20m - 2m) = 400k; s.23: stock 3m > cash 2m -> 300k
    assert r["retained_earnings_tax"] == 400_000 and r["stock_dividend_tax"] == 300_000
    assert r["total_tax"] == r["income_tax"] + 700_000


def test_validation_names_every_problem():
    try:
        compute({"assessment_year": "2026-27", "category": "nonsense", "turnover": "a lot", "tin": "123"})
    except IntakeError as e:
        msg = str(e)
        for word in ("company_name", "accounting_profit", "turnover must be a number", "category", "tin"):
            assert word in msg, word
        return
    raise AssertionError("expected IntakeError")


def test_fixed_assets_need_book_depreciation():
    d = _base(fixed_assets=[{"asset_class": "office_equipment", "opening_wdv": 1_000_000}])
    try:
        compute(d)
    except IntakeError as e:
        assert "accounting_depreciation" in str(e)
        return
    raise AssertionError("expected IntakeError")


def test_excel_round_trip():
    j = _full()
    p = os.path.join(tempfile.mkdtemp(), "x.xlsx")
    build(p, j)
    back = read_workbook(p)
    a, b = compute(j), compute(back)
    for k in ("taxable_income", "tax_depreciation", "s55_disallowed", "losses_set_off", "total_tax", "balance_payable"):
        assert a[k] == b[k], k


def test_blank_template_reads_as_missing_fields():
    try:
        compute(read_workbook(os.path.join(ROOT, "templates", "Company_Intake_Workbook.xlsx")))
    except IntakeError as e:
        assert "company_name" in str(e) and "turnover" in str(e)
        return
    raise AssertionError("expected IntakeError")


def test_filing_charge_nets_against_refund():
    # credits 30m exceed tax 2.75m; late filing adds max(2% x 2.75m, 25,000) = 55,000 -> refund 27,195,000, nothing payable
    r = compute(_base(income_year_end="2026-06-30", filing_date="2027-04-05", source_tax_credit=30_000_000))
    assert r["filing_adjustment"] == 55_000
    assert r["balance_payable"] == 0 and r["refund_or_carry_forward"] == 27_195_000
    # early-filing rebate on a payable balance: 5% capped at 25,000
    r2 = compute(_base(income_year_end="2026-06-30", filing_date="2026-12-01"))
    assert r2["filing_adjustment"] == -25_000 and r2["balance_payable"] == 2_725_000


def test_past_instalments_flagged():
    r = compute(_base(income_year_end="2026-06-30", as_of="2026-11-29"))
    assert any("2026-09-15 are already past" in f for f in r["flags"])
    r2 = compute(_base(income_year_end="2026-06-30", as_of="2026-08-01"))
    assert not any("already past" in f for f in r2["flags"])
