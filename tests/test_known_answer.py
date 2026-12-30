"""One small market where the true risk is known. scripts/check_method.py does the same with many full-length ones."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from late_alarm import _core, data, judge

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_method.py"


@pytest.fixture(scope="module")
def check_method():
    spec = importlib.util.spec_from_file_location("check_method", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def result(check_method):
    return check_method.check_true_model(seed=20261228, days=5000, first=1001, draws=2000)


def test_the_true_model_passes(result):
    true = result["tests"]["true"]
    assert not true["kupiec"]["rejected"]
    assert true["es_ratio"] == pytest.approx(1, abs=0.15)


def test_a_model_30_percent_too_low_is_caught(result):
    too_low = result["tests"]["too_low"]
    assert too_low["kupiec"]["rejected"]
    assert too_low["share_beaten"] > 0.02


def test_the_true_model_is_on_time_and_the_needed_level_is_near_the_truth(result):
    assert len(result["late"]) >= 3
    assert np.mean(result["late"]) < 3
    assert np.mean(result["needed_against_true"]) == pytest.approx(1, abs=0.25)


def test_true_risk_uses_the_evening_before_and_the_days_until_t(check_method):
    market = data.simulate(3, 40)
    risk = check_method.true_risk(market, seed=3, first=30, draws=500)
    assert np.isnan(risk[:, :30]).all()
    for t in (31, 35):  # a Tuesday and a Monday
        before = market.iloc[t - 1]
        moves = data.true_moves(market.iloc[t], before["vol"], 500, 3 * 100_000 + t)
        days = (market.index[t] - market.index[t - 1]).days
        losses = -_core.pnl_full(before[list(data.YIELD_COLS)].to_numpy(), before["vol"], days, moves)
        assert risk[0, t] == pytest.approx(np.quantile(losses, 0.99), abs=1e-12)
        worst = losses[losses >= np.quantile(losses, 0.975)]
        assert risk[2, t] == pytest.approx(worst.mean(), abs=1e-12)
    assert {(market.index[t] - market.index[t - 1]).days for t in (31, 35)} == {1, 3}


def test_stand_ins_do_not_see_today(check_method):
    profit = np.random.default_rng(0).standard_normal(900)
    changed = profit.copy()
    changed[800:] = -50
    for before, after in zip(*(check_method.stand_ins(p, 1).values() for p in (profit, changed)), strict=True):
        assert np.array_equal(before[:801], after[:801], equal_nan=True)
        assert before[850] != after[850]


def test_the_two_equal_models_are_compared_with_each_other(check_method, monkeypatch):
    monkeypatch.setattr(check_method, "DAYS", 5000)
    monkeypatch.setattr(judge, "DRAWS", 100)
    found = check_method.check_rules(1)
    market = data.simulate(1, 5000)
    profit = check_method.book_profit(market)
    turns, needed, calm = check_method.events(market, profit, check_method.FIRST)
    var = check_method.stand_ins(profit, 1)
    late = {name: np.array([judge.days_late(v, needed[t], t)[0] for t in turns]) for name, v in var.items()}
    assert found["equal"]["gap"] == (late["half A"] - late["half B"]).mean()
    assert found["ewma"]["gap"] == (late["EWMA"] - late["HS"]).mean()
    assert len({late[name].mean() for name in late}) == 4  # or a mix-up wouldn't show

    first = check_method.FIRST
    cost = {name: v[first:][calm[first:]].mean() for name, v in var.items()}
    assert found["cost"]["HS"] == pytest.approx(cost["HS"]) and found["cost"]["EWMA"] == pytest.approx(cost["EWMA"])
    gap = cost["half A"] - cost["half B"]
    assert found["equal_cost"]["gap_share"] == pytest.approx(gap / cost["half B"], rel=1e-9)
    is_calm = calm[first:, None].astype(float)
    for name in ("HS", "EWMA"):  # each on its own: the drawn days are the same
        draws = judge.bootstrap_ratios(np.where(is_calm, var[name][first:, None], 0), is_calm)
        assert found["range95"][name] == pytest.approx(judge.quantile_range(draws, 0.95))


def test_a_shock_on_the_first_forecast_day_does_not_count(check_method):
    market = data.simulate(1, 5000)
    profit = check_method.book_profit(market)
    turns = check_method.events(market, profit, check_method.FIRST)[0]
    assert check_method.events(market, profit, turns[0] - 1)[0] == turns
    assert check_method.events(market, profit, turns[0])[0] == turns[1:]


def test_the_bars_can_be_missed(check_method, result):
    def passes(late, true_rejected=False, low_caught=True):
        tests = {
            model: result["tests"][model]
            | {name: {"rejected": rejected} for name in ("kupiec", "independence", "joint")}
            for model, rejected in (("true", true_rejected), ("too_low", low_caught))
        }
        row = {"tests": tests, "late": late, "needed_against_true": [1.0]}
        return list(check_method.summarise_true_model([row])["passes"].values())

    assert passes([0, 1, 1, 1, 9]) == [True, True, True, True]
    assert passes([0, 1, 9, 9, 9], true_rejected=True, low_caught=False) == [False] * 4
    assert passes([0, 1, 1, 2, 2])[2] is False  # 60% is under the bar of 70%
