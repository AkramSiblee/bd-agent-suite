from calc_common import assessment_year_for, income_year_for, norm_ay, regime_for


def test_norm_and_years():
    assert norm_ay(2026) == "2026-27"
    assert norm_ay("AY2026-27") == "2026-27"
    assert income_year_for("2026-27") == "2025-26"
    assert assessment_year_for("2025-26") == "2026-27"


def test_regime():
    assert regime_for("2022-23") == "ITO1984"
    assert regime_for("2023-24") == "ITA2023"


def test_bad_year():
    try:
        norm_ay("2026-28")
    except ValueError:
        return
    raise AssertionError("expected ValueError")
