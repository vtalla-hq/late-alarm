"""The measures added after the results, on examples worked out by hand."""

import numpy as np
import pytest

from late_alarm import later


def test_days_without_a_cap_looks_past_day_60():
    var = np.ones(300)
    var[90] = 8  # day 80 after the shock, exactly at 80% of 10
    assert later.days_without_a_cap(var, 10, 10) == 80
    assert later.days_without_a_cap(var, 10, 90) == 0
    assert later.days_without_a_cap(var, 10, 91) is None


def test_share_high_enough_leaves_out_the_day_of_the_shock():
    var = np.ones(200)
    var[[10, 11, 30, 31]] = 8  # days 0, 1, 20 and 21 after the first shock
    needed = {10: 10, 100: 10}
    assert later.share_high_enough(var, [10], needed, 20) == 2 / 20
    assert later.share_high_enough(var, [10], needed, 60) == 3 / 60
    assert later.share_high_enough(var, [10, 100], needed, 20) == 1 / 20


def test_a_turn_is_remembered_for_500_days():
    follows = later.follows_a_turn(1000, [100])
    assert (np.flatnonzero(follows)[[0, -1]] == [101, 600]).all()


def test_measures_of_two_models_by_hand(monkeypatch):
    monkeypatch.setattr(later.judge, "DRAWS", 50)
    n, first, shock = 1100, 100, 200
    profit = np.full(n, -1.0)
    profit[first::50] = -3.0  # 2% of forecast days lose 3
    calm = np.zeros(n, dtype=bool)
    calm[[650, 660, 750]] = True
    hs, fhs = np.full(n, 2.0), np.full(n, 1.0)
    fhs[660], fhs[750] = 3.0, 5.0
    fhs[210] = 1.7  # day 10: too low as it is, high enough once scaled by 3
    needed = {shock: 6.0}
    var = {"HS full": hs, "FHS full": fhs}
    table = later.measure(var, profit, first, calm, [shock], needed)

    average = table["FHS full"]["average_var"]
    assert average["calm_days_within_500_days_of_a_turn"] == 2.0  # days 650 and 660
    assert average["other_calm_days"] == 5.0
    assert average["days_that_are_not_calm"] == pytest.approx(1 + 0.7 / 997)
    assert average["all_days"] == pytest.approx(1 + (0.7 + 2 + 4) / 1000)
    gap = table["FHS full"]["all_days_against_hs"]
    assert gap["gap"] == pytest.approx(-1 + 6.7 / 1000)
    assert gap["range99"][0] <= gap["gap"] <= gap["range99"][1] < 0
    assert table["HS full"]["all_days_against_hs"]["range99"] == [0, 0]

    fhs[250] = 6.0  # day 50
    late = later.measure(var, profit, first, calm, [shock], needed)["FHS full"]
    assert late["share_of_days_1_to_20_high_enough"] == 0
    assert late["share_of_days_1_to_60_high_enough"] == 1 / 60
    assert late["days_without_a_cap"] == [50]

    # Beaten on 2% of days, so the 99% quantile of loss / VaR is 3 / 1
    scaled = table["FHS full"]["if_beaten_on_1_percent"]
    assert scaled == {"factor": 3, "calm_cost": 3 * 3.0, "days_late": 10}
    assert table["HS full"]["if_beaten_on_1_percent"]["days_late"] == 60
    assert table["HS full"]["average_daily_change"] == 0
    steps = 2 * (np.log(1.7) + np.log(3) + np.log(5))
    assert table["FHS full"]["average_daily_change"] == pytest.approx(steps / 999)
