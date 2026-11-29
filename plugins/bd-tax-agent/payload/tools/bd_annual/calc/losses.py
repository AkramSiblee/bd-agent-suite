"""Business-loss set-off under ITA 2023 s.70 [V]: carried forward for 6 assessment years after the year of loss;
no set-off of losses from exempt, reduced-rate or final-tax sources (the intake must list only eligible losses).

Intake "losses_brought_forward": [{"assessment_year": "2022-23", "amount": 1000000}, ...] (unabsorbed balances).
Used oldest first. Unabsorbed depreciation (s.71) is collected as "unabsorbed_depreciation_bf" but NOT set off:
the section heading is confirmed, its operative rule is not yet in the knowledge base [verify].
"""
from calc_common import ay_start, norm_ay, round2

CARRY_YEARS = 6


def _ay(start):
    return "%d-%02d" % (start, (start + 1) % 100)


def compute_loss_setoff(losses, ay, income_before_losses):
    ay = norm_ay(ay)
    rows, flags = [], []
    available = max(income_before_losses, 0.0)
    for l in sorted(losses or [], key=lambda x: ay_start(x["assessment_year"])):
        lay = norm_ay(l["assessment_year"])
        amt = float(l["amount"])
        if amt < 0:
            raise ValueError("losses_brought_forward: the amount for AY %s must be positive (the unabsorbed loss)" % lay)
        if ay_start(lay) >= ay_start(ay):
            raise ValueError("losses_brought_forward: AY %s is not earlier than the assessment year %s" % (lay, ay))
        last = ay_start(lay) + CARRY_YEARS
        expired = ay_start(ay) > last
        used = 0.0 if expired else min(amt, available)
        available -= used
        rows.append({"assessment_year": lay, "brought_forward": round2(amt), "expired": expired,
                     "last_year_of_use": _ay(last), "used": round2(used),
                     "carried_forward": 0.0 if expired else round2(amt - used)})
        if expired:
            flags.append("Loss of AY %s (BDT %s) has expired: s.70 allows 6 years, last usable in AY %s [V]."
                         % (lay, format(amt, ",.2f"), _ay(last)))
        elif ay_start(ay) == last and amt - used > 0:
            flags.append("Loss of AY %s: BDT %s is unused and this is its last year (s.70) [V]; it lapses after this year."
                         % (lay, format(amt - used, ",.2f")))
    current_loss = round2(-income_before_losses) if income_before_losses < 0 else 0.0
    if current_loss:
        flags.append("Business loss this year BDT %s: carry it forward, usable up to AY %s (s.70) [V]; not against exempt, "
                     "reduced-rate or final-tax income." % (format(current_loss, ",.2f"), _ay(ay_start(ay) + CARRY_YEARS)))
    used_total = round2(sum(r["used"] for r in rows))
    return {"rows": rows, "used": used_total, "current_year_loss": current_loss,
            "carried_forward_total": round2(sum(r["carried_forward"] for r in rows) + current_loss), "flags": flags}
