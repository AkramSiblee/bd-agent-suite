"""Tax depreciation under the Third Schedule Part 1 (ITA 2023 ss.42, 49, 50) - written-down value method.

Per asset row (intake "fixed_assets"):
  asset_class        key from reference/depreciation_rates_third_schedule.csv
  description        optional label
  opening_wdv        tax WDV brought forward (0 for a new asset)
  additions          cost of additions this income year
  first_year         True if the additions were first put to use / started commercial production this year
  disposed           True if the asset was sold or transferred this year (no allowance - para 7) [V]
  disposal_proceeds  recorded for the flag; the balancing gain/loss is NOT computed [verify]
  accelerated_year   1 or 2 for machinery claiming para 6 accelerated depreciation (on cost) [V text]
  cost               original cost, needed for accelerated_year 2
  passenger_car      True for a passenger car (cost capped - para 3) [V]

Conventions (stated in the flags, tagged [verify]):
  - no time apportionment for part-year use (the Third Schedule rates are annual);
  - in the first year, normal depreciation is charged on (WDV + additions - initial allowance);
  - the car cost cap is applied to additions in the year of purchase; the opening WDV is taken as already capped.
"""
from calc_common import round2

from .limits import depreciation_classes, limits_for


class DepreciationError(ValueError):
    pass


def _fmt(x):
    return format(x, ",.2f")


def compute_depreciation(assets, ay):
    classes = depreciation_classes()
    lim = limits_for(ay)
    rows, flags = [], []
    total = 0.0
    for i, a in enumerate(assets or [], 1):
        cls = a.get("asset_class")
        if cls not in classes:
            raise DepreciationError("fixed_assets row %d: unknown asset_class %r (see reference/depreciation_rates_third_schedule.csv)" % (i, cls))
        c = classes[cls]
        rate, init_rate = float(c["rate"]), float(c["initial_rate"])
        opening = float(a.get("opening_wdv") or 0.0)
        additions = float(a.get("additions") or 0.0)
        if opening < 0 or additions < 0:
            raise DepreciationError("fixed_assets row %d: opening_wdv and additions cannot be negative" % i)
        label = a.get("description") or c["label"]
        cost_disallowed = 0.0
        cap = float(lim["passenger_car_cost_cap"])
        if a.get("passenger_car") and additions > cap:
            cost_disallowed = additions - cap
            additions = cap
            flags.append("%s: passenger-car cost above BDT %s is not depreciable (Third Schedule para 3) [V]; BDT %s excluded."
                         % (label, format(cap, ",.0f"), _fmt(cost_disallowed)))
        initial = normal = accelerated = 0.0
        if a.get("disposed"):
            closing = 0.0
            flags.append("%s: disposed this year - no allowance in the year of sale (para 7) [V]. The balancing gain or loss "
                         "(proceeds BDT %s against the tax WDV) is not computed [verify]."
                         % (label, _fmt(float(a.get("disposal_proceeds") or 0.0))))
        elif a.get("accelerated_year"):
            yr = int(a["accelerated_year"])
            sched = lim["accelerated_depreciation"]["years"]
            if cls != "machinery_plant" or yr < 1 or yr > len(sched):
                raise DepreciationError("fixed_assets row %d: accelerated_year %s is not available for %s under the %s scheme"
                                        % (i, yr, cls, lim["accelerated_depreciation"]["scheme"]))
            cost = float(a.get("cost") or additions)
            if not cost:
                raise DepreciationError("fixed_assets row %d: accelerated depreciation needs the asset cost" % i)
            accelerated = round2(cost * sched[yr - 1])
            closing = round2(max(opening + additions - accelerated, 0.0))
            flags.append("%s: accelerated depreciation year %d (%s) at %.0f%% of cost (para 6) [V text]. Conditions: asset new to "
                         "Bangladesh, NBR application within 12 months, no tax-exemption claim; no normal or initial allowance on it."
                         % (label, yr, lim["accelerated_depreciation"]["scheme"], sched[yr - 1] * 100))
        else:
            if a.get("first_year") and additions and init_rate:
                initial = round2(additions * init_rate)
            normal = round2((opening + additions - initial) * rate)
            closing = round2(opening + additions - initial - normal)
        allowance = round2(initial + normal + accelerated)
        total += allowance
        rows.append({"description": label, "asset_class": cls, "rate": rate, "initial_rate": init_rate if initial else 0.0,
                     "opening_wdv": round2(opening), "additions": round2(additions), "cost_disallowed": round2(cost_disallowed),
                     "initial": initial, "normal": normal, "accelerated": accelerated, "allowance": allowance,
                     "closing_wdv": closing, "tag": c["tag"]})
    if rows:
        flags.append("Depreciation conventions: no part-year apportionment; first-year normal depreciation on the WDV after the "
                     "initial allowance [verify].")
    return {"rows": rows, "total_allowance": round2(total), "flags": flags}
