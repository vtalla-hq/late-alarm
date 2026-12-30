"""Every measure on examples small enough to work out by hand, plus slow second versions written differently."""

import itertools
import json
import math

import numpy as np
import pandas as pd
import pytest

from late_alarm import data, judge


def calm_returns(n):
    return np.where(np.arange(n) % 2, 0.01, -0.01)  # the RMS of any stretch is exactly 0.01


# Shocks and turns


def test_a_shock_must_be_strictly_below_minus_three_times_the_rms():
    ret = calm_returns(400)
    ret[300] = -0.0299
    assert judge.find_shocks(ret) == []
    ret[300] = -0.0301
    assert judge.find_shocks(ret) == [300]
    ret[300] = 0.05  # a jump up is not a shock
    assert judge.find_shocks(ret) == []


def test_sixty_days_after_a_shock_belong_to_it_and_do_not_restart_the_count():
    ret = calm_returns(500)
    ret[[300, 340, 360]] = -0.2
    assert judge.find_shocks(ret) == [300]
    ret[361] = -0.2  # day 61 after 300, but only 21 days after 340
    assert judge.find_shocks(ret) == [300, 361]


def slow_shocks(ret):
    """The same rule in plain Python: list every big fall first, then strike out those within 60 days of a kept one."""
    big = []
    for t in range(250, len(ret)):
        total = 0.0
        for past in range(t - 250, t):
            total += ret[past] * ret[past]
        if ret[t] < 0 and ret[t] * ret[t] > 9 * total / 250:
            big.append(t)
    kept = []
    while big:
        kept.append(big[0])
        big = [t for t in big if t > kept[-1] + 60]
    return kept


def test_shocks_match_a_slow_second_version():
    found = 0
    for seed in range(5):
        ret = np.random.default_rng(seed).standard_t(3, size=2000) * 0.01
        shocks = judge.find_shocks(ret)
        assert shocks == slow_shocks(ret.tolist())
        found += len(shocks)
    assert found > 20


def test_risk_ratio_leaves_out_the_day_of_the_shock():
    profit = np.ones(400)
    profit[300] = -100
    profit[301:321] = 2
    assert judge.risk_ratio(profit, 300) == 2
    profit[321] = profit[49] = 50  # one day outside either window
    assert judge.risk_ratio(profit, 300) == 2
    assert math.isnan(judge.risk_ratio(profit, 380))  # only 19 days follow


def test_flags_on_turns():
    ret = np.zeros(400)
    ret[300], ret[360] = -0.05, -0.06
    assert judge.has_bigger_fall_later(ret, 300)
    ret[360], ret[361] = -0.05, -0.06  # as big, and bigger but on day 61
    assert not judge.has_bigger_fall_later(ret, 300)
    assert judge.has_recent_turn([50, 300], 300)
    assert not judge.has_recent_turn([49, 300, 320], 300)


# The yardstick


def test_yardstick_leaves_out_its_own_day_and_uses_ten_days_each_side():
    profit = np.ones(100)
    profit[50] = 100
    s = judge.yardstick(profit, first=20)
    assert s[50] == 1
    assert s[40] == s[60] == pytest.approx(np.sqrt((19 + 100**2) / 20))
    assert s[39] == s[61] == 1
    assert np.flatnonzero(np.isfinite(s)).tolist() == list(range(30, 90))


def test_yardstick_multiple_is_beaten_on_one_percent_of_days():
    s = np.full(1002, 2.0)
    s[0] = np.nan
    profit = -2.0 * np.arange(-1, 1001)  # loss over s is 0 to 1000 on the 1,001 days that count
    c = judge.yardstick_multiple(profit, s)
    assert c == pytest.approx(990)
    assert np.sum(-profit[1:] > c * s[1:]) == 10


def test_needed_level_uses_days_1_to_20():
    profit = np.zeros(100)
    profit[50] = profit[71] = 1000
    profit[51:71] = -3
    assert judge.needed_level(profit, 2.5, 50) == 7.5


# Days late


@pytest.mark.parametrize(
    ("catches_up_on", "expected"), [(0, (0, False)), (7, (7, False)), (60, (60, False)), (61, (60, True))]
)
def test_days_late_counts_from_the_shock_and_stops_at_60(catches_up_on, expected):
    var = np.full(200, 7.9)
    var[100 + catches_up_on :] = 8.0  # exactly 80% of 10
    var[99] = 50  # high the day before the shock doesn't count
    assert judge.days_late(var, 10, 100) == expected


def test_days_late_threshold():
    var = np.arange(200.0)
    assert [judge.days_late(var, 100, 50, x)[0] for x in (0.7, 0.8, 0.9, 1.0)] == [20, 30, 40, 50]


def test_late_table_mean_median_and_share_stuck():
    var = np.full(1000, 1.0)
    var[104:] = 10
    var[300:] = 1.0
    table = judge.late_table(
        {"HS full": np.full(1000, 1.0), "FHS full": var}, [100, 200, 300], dict.fromkeys([100, 200, 300], 10)
    )
    assert table["FHS full"]["each"] == [4, 0, 60]
    assert table["FHS full"]["mean"] == pytest.approx(64 / 3)
    assert table["FHS full"]["median"] == 4
    assert table["FHS full"]["stuck"] == pytest.approx(1 / 3)
    assert table["HS full"]["stuck"] == 1
    assert table["FHS full"]["against_hs"]["gap"] == pytest.approx(64 / 3 - 60)
    assert "against_hs" not in table["HS full"]
    assert judge.late_table({"HS full": var}, [], {}) == {}


def test_shortcuts_are_compared_with_the_hs_shortcut():
    assert judge.reference_of("FHS shortcut") == "HS shortcut"
    assert judge.reference_of("VC delta") == judge.reference_of("FHS full") == "HS full"


def test_path_to_needed_averages_over_turns():
    var = np.arange(300.0)
    path = judge.path_to_needed(var, [100, 120, 140, 160, 200], {100: 100, 120: 120, 140: 140, 160: 160, 200: 400})
    assert len(path) == 66
    assert path[0] == pytest.approx((95 / 100 + 115 / 120 + 135 / 140 + 155 / 160 + 195 / 400) / 5)
    assert path[5] == pytest.approx((4 + 0.5) / 5)


# Ranges and rules


@pytest.mark.parametrize("differences", [[5] * 8, [-5] * 8, [4, -1, 3, 0, 6, -2, 5], [1, -1, 2, -2]])
def test_sign_flip_matches_every_possible_flip(differences):
    differences = np.array(differences)
    totals = [abs(np.dot(signs, differences)) for signs in itertools.product([-1, 1], repeat=len(differences))]
    exact = np.mean(np.array(totals) >= abs(differences.sum()))
    assert judge.sign_flip_p(differences) == exact


def test_sign_flip_cannot_be_clear_with_seven_turns():
    assert judge.sign_flip_p(np.full(7, -60)) == 2 / 2**7  # 0.0156
    assert judge.sign_flip_p(np.full(8, -60)) == 2 / 2**8  # 0.0078
    assert judge.sign_flip_p(np.full(60, 60)) == 2 / 2**60
    assert judge.sign_flip_p(np.zeros(12)) == 1


@pytest.mark.parametrize(
    ("gap", "is_clear", "expected"),
    [
        (-20, False, "can't tell"),
        (2.9, True, "no difference that matters"),
        (-2.9, True, "no difference that matters"),
        (3, True, "slower"),
        (-3, True, "faster"),
    ],
)
def test_verdict(gap, is_clear, expected):
    assert judge.verdict(gap, is_clear, 3, "slower", "faster") == expected


def test_compare_late_calls_faster_slower_and_too_small_to_matter():
    hs = np.full(12, 40)
    assert judge.compare_late(hs - 10, hs)["verdict"] == "faster"
    assert judge.compare_late(hs + 10, hs)["verdict"] == "slower"
    assert judge.compare_late(hs + 2, hs)["verdict"] == "no difference that matters"
    assert judge.compare_late(hs + np.array([30, -29] * 6), hs)["verdict"] == "can't tell"


def test_compare_cost_uses_the_99_percent_range_and_5_percent_of_hs():
    draws = np.linspace(0.0, 1.0, 1001)
    result = judge.compare_cost(0.5, draws, 5.0)
    assert result["range99"] == pytest.approx([0.005, 0.995])
    assert result["verdict"] == "dearer"
    assert judge.compare_cost(0.5, draws, 11.0)["verdict"] == "no difference that matters"
    assert judge.compare_cost(-0.5, -draws, 5.0)["verdict"] == "cheaper"
    assert judge.compare_cost(0.5, draws - 0.01, 5.0)["verdict"] == "can't tell"  # a 95% range would leave out zero


def test_mean_range_by_hand():
    # The mean of two draws from {0, 1} is 0, a half or 1 with chances 1/4, 1/2, 1/4
    assert judge.mean_range(np.array([0, 1])) == [0, 1]
    assert judge.mean_range(np.array([0, 1]), level=0.4) == [0.5, 0.5]
    assert judge.mean_range(np.full(5, 7)) == [7, 7]


def slow_index(rng, n, mean_block):
    """The stationary bootstrap one day at a time: start a new block, or take the day after the last one."""
    starts, chances = rng.integers(n, size=n), rng.random(n)
    days = []
    for i in range(n):
        if i == 0 or chances[i] < 1 / mean_block:
            days.append(int(starts[i]))
        else:
            days.append(0 if days[-1] == n - 1 else days[-1] + 1)
    return days


def test_bootstrap_index_matches_a_slow_second_version():
    wrapped = 0
    for seed in range(20):
        n, block = 50 + 37 * seed, 5 + 10 * seed
        fast = judge.stationary_index(np.random.default_rng(seed), n, block).tolist()
        assert fast == slow_index(np.random.default_rng(seed), n, block)
        wrapped += (n - 1, 0) in itertools.pairwise(fast)
    assert wrapped > 5


def test_blocks_average_250_days():
    index = judge.stationary_index(np.random.default_rng(1), 2_000_000)
    blocks = 1 + np.sum(np.diff(index) % len(index) != 1)
    assert len(index) / blocks == pytest.approx(250, rel=0.05)


def test_bootstrap_ratios_match_adding_up_the_drawn_days(monkeypatch):
    monkeypatch.setattr(judge, "DRAWS", 30)
    rng = np.random.default_rng(3)
    top, bottom = rng.random((400, 2)), rng.random((400, 2))
    draws = judge.bootstrap_ratios(top, bottom)
    rng = np.random.default_rng(judge.SEED)
    for row in draws:
        days = slow_index(rng, 400, 250)
        assert row == pytest.approx(top[days].sum(axis=0) / bottom[days].sum(axis=0))


# Cost


def test_calm_days_are_quiet_and_away_from_shocks():
    s = np.r_[np.nan, np.arange(1.0, 200.0), np.nan]  # median 100
    calm = judge.calm_days(s, [20])
    assert np.flatnonzero(calm).tolist() == [*range(1, 20), *range(81, 101)]


def test_cost_table_by_hand():
    calm = np.array([True, True, False, True])
    loss = np.array([1.0, 3.0, 9.0, 2.0])
    hs, vc = np.array([2.0, 2.0, 8.0, 2.0]), np.array([1.0, 4.0, 5.0, 4.0])
    risk = {"HS full": hs, "VC delta": vc}
    table = judge.cost_table(loss, calm, risk, risk, {name: 2 * v for name, v in risk.items()})
    assert table["HS full"]["calm_cost"] == 2
    assert table["VC delta"]["calm_cost"] == 3
    assert table["VC delta"]["calm_cost_es"] == 6
    assert table["HS full"]["calm_share_beaten"] == pytest.approx(1 / 3)  # a loss equal to VaR doesn't beat it
    assert table["VC delta"]["calm_share_beaten"] == 0
    assert table["VC delta"]["calm_cost_against_hs"]["gap"] == 1
    assert table["VC delta"]["calm_cost_against_hs"]["gap_share"] == 0.5
    assert table["HS full"]["range95"]["calm_cost"] == pytest.approx([2, 2])


# Tests of the forecasts. Published values: MathWorks Risk Management Toolbox, EquityIndex example, opened December 28, 2026,
# https://www.mathworks.com/help/risk/varbacktest.cc.html (and .pof.html, .cci.html). 1,043 days. Counts of pairs of days:
# not beaten then not beaten, beaten then not, not beaten then beaten, both beaten.
# The source prints 5 significant digits, so it is itself off by up to 5e-5 of the value.
PUBLISHED = [
    # rate, days beaten, pairs, Kupiec, independence, joint: each a ratio and its p-value
    (0.05, 57, (932, 53, 53, 4), (0.46147, 0.49694), (0.25866, 0.61104), (0.72013, 0.69763)),
    (0.01, 17, (1008, 17, 17, 0), (3.5118, 0.060933), (0.56393, 0.45268), (4.0757, 0.13031)),
    (0.05, 59, (928, 55, 55, 4), (0.91023, 0.34005), (0.13847, 0.70981), (1.0487, 0.59194)),
    (0.01, 12, (1018, 12, 12, 0), (0.22768, 0.63325), (0.27962, 0.59695), (0.5073, 0.77597)),
    (0.01, 22, (998, 22, 22, 0), (9.8298, 0.0017171), (0.94909, 0.32995), (10.779, 0.0045645)),
]


def days_with_pairs(n00, n10, n01, n11):
    """A run of days with these pairs: one long cluster, single beaten days after it, then the remaining quiet days."""
    days = [False] + [True] * (n11 + 1) + [False]
    days += [True, False] * (n01 - 1)
    return np.array(days + [False] * n00)


@pytest.mark.parametrize(("rate", "x", "pairs", "coverage", "independence", "joint"), PUBLISHED)
def test_coverage_tests_match_published_values(rate, x, pairs, coverage, independence, joint):
    beaten = days_with_pairs(*pairs)
    assert (len(beaten), beaten.sum()) == (1043, x)
    assert judge.kupiec(beaten, rate) == pytest.approx(coverage, rel=5e-5)
    assert judge.christoffersen(beaten) == pytest.approx(independence, rel=5e-5)
    assert judge.joint_test(beaten, rate) == pytest.approx(joint, rel=5e-5)


def test_coverage_tests_without_any_beaten_day_or_with_only_beaten_days():
    never = np.zeros(1000, dtype=bool)
    assert judge.kupiec(never)[0] == pytest.approx(-2 * 1000 * np.log(0.99))
    assert judge.christoffersen(never) == (0, 1)
    assert judge.kupiec(~never)[0] == pytest.approx(-2 * 1000 * np.log(0.01))
    assert judge.christoffersen(~never) == (0, 1)


def test_independence_rejects_a_cluster_and_kupiec_does_not():
    beaten = np.zeros(1000, dtype=bool)
    beaten[500:510] = True
    assert judge.kupiec(beaten) == pytest.approx((0, 1))
    assert judge.christoffersen(beaten)[1] < 1e-6


@pytest.mark.parametrize(("days_beaten", "zone"), [(4, "green"), (5, "amber"), (9, "amber"), (10, "red")])
def test_basel_zone_edges(days_beaten, zone):
    beaten = np.zeros(250, dtype=bool)
    beaten[10 : 10 + days_beaten] = True
    assert judge.basel_zones(beaten)[zone] == 1


def test_basel_zones_count_every_trailing_window():
    beaten = np.zeros(1000, dtype=bool)
    beaten[500:505] = True  # all five are inside the windows that end on days 504 to 749, 246 of 751
    assert judge.basel_zones(beaten) == {"green": pytest.approx(505 / 751), "amber": pytest.approx(246 / 751), "red": 0}


def test_es_ratio_by_hand_and_a_loss_equal_to_var_does_not_count():
    loss, var, es = np.array([1.0, 5.0, 2.0, 7.0]), np.array([2.0, 4.0, 2.0, 4.0]), np.array([3.0, 6.0, 100.0, 4.0])
    assert judge.es_ratio(loss, var, es) == pytest.approx((5 + 7) / (0.025 * (3 + 6 + 100 + 4)))
    assert judge.es_ratio(loss, var + 10, es) == 0
    assert (
        judge.forecast_tests(np.tile(loss, 100), np.tile(loss, 100), np.tile(var, 100), np.tile(es, 100))["days_beaten"]
        == 0
    )


def test_shortcut_change_counts_days_1_to_20_after_turns():
    full, shortcut = np.full(200, 2.0), np.full(200, 2.0)
    shortcut[51:71], shortcut[50], shortcut[71] = 1.0, 99, 99
    assert judge.shortcut_change(full, shortcut, [50, 120]) == -0.25


# Everything together, on markets with stand-in forecasts


def forecasts_from(var, dates):
    """Long-form forecasts from {(model, valuation): 99% VaR}. The 97.5% VaR and ES are fixed shares of it."""
    frames = [
        pd.DataFrame({"date": dates, "model": m, "valuation": v, "var99": x, "var975": 0.8 * x, "es975": 1.02 * x})
        for (m, v), x in var.items()
    ]
    return pd.concat(frames, ignore_index=True)


NAMES = [(m, v) for m in ("HS", "VC", "EWMA", "GARCH", "FHS", "MC", "ML") for v in ("full", "shortcut")]
NAMES += [("VC", "delta"), ("EWMA", "delta")]


def planted():
    """Ten shocks 250 days apart, with days late chosen here: FHS 7, ML 25, everyone else 40."""
    n, first = 3800, 1001
    ret, profit = calm_returns(n), np.where(np.arange(n) % 2, 1.0, -1.0)
    shocks = list(range(1200, 3700, 250))
    late = {"FHS": 7, "ML": 25}
    var = {name: np.full(n, 2.5) for name in NAMES}
    for t in shocks:
        ret[t], profit[t] = -0.1, -10
        profit[t + 1 : t + 61] *= 4
        for (model, _), v in var.items():
            v[t + late.get(model, 40) : t + 100] = 30
    dates = pd.bdate_range("1990-01-01", periods=n, name="date")
    market = pd.DataFrame({"ret": ret}, index=dates)
    return (
        market,
        forecasts_from({k: v[first:] for k, v in var.items()}, dates[first:]),
        pd.Series(profit, dates),
        shocks,
    )


@pytest.fixture(scope="module")
def planted_results():
    market, forecasts, profit, _ = planted()
    return judge.judge(market, forecasts, profit)


def test_judge_finds_the_planted_days_late(planted_results):
    market, _, _, shocks = planted()
    models = planted_results["models"]
    assert [s["date"] for s in planted_results["shocks"]] == [str(market.index[t].date()) for t in shocks]
    assert {name: m["late"]["mean"] for name, m in models.items() if name in judge.HEADLINE} == {
        "HS full": 40, "VC delta": 40, "EWMA full": 40, "GARCH full": 40, "FHS full": 7, "MC full": 40, "ML full": 25,
    }  # fmt: skip
    assert planted_results["shocks"][3]["days_late"]["ML full"] == 25
    assert planted_results["sample"]["turns"] == 10
    # The bar is raised by turns exactly 250 days before, for all but the first
    assert [s["turn_in_250_days_before"] for s in planted_results["shocks"]] == [False] + [True] * 9


def test_judge_answers_the_hypotheses_on_the_planted_market(planted_results):
    held = {name: h["held"] for name, h in planted_results["hypotheses"].items()}
    # Only FHS is faster, nobody is dearer, FHS stays faster at equal cost, and ML is later than FHS
    assert (held["H1"], held["H2"], held["H3"], held["H5"], held["H6"]) == (False, False, True, False, True)
    assert planted_results["hypotheses"]["H1"]["found"]["FHS full"] == "faster"
    assert planted_results["hypotheses"]["H6"]["found"]["gap"] == 18


def test_each_turn_is_left_out_once(planted_results):
    left_out = planted_results["each_turn_left_out"]
    assert [x["turn"] for x in left_out] == [s["date"] for s in planted_results["shocks"]]
    assert all(len(x["late"]["FHS full"]["each"]) == 9 for x in left_out)


def test_h4_and_h5_need_the_right_direction_and_size():
    late = {name: {"against_hs": {"verdict": "faster"}} for name in judge.HEADLINE}
    cost = {name: {"calm_cost_against_hs": {"verdict": "dearer"}} for name in judge.HEADLINE}

    def held(share, rejected, change):
        tests = {"VC delta": {"share_beaten": share, "kupiec": {"rejected": rejected, "p": 0.0}}}
        found = judge.check_hypotheses(late, late, cost, tests, {"verdict": "faster"}, change)
        return found["H4"]["held"], found["H5"]["held"], found["H6"]["held"]

    assert held(0.03, True, -0.06) == (True, True, False)
    assert held(0.001, True, 0.05) == (False, True, False)  # rejected for being beaten too rarely
    assert held(0.012, False, 0.049) == (False, False, False)


@pytest.fixture(scope="module")
def simulated():
    """A simulated market with quick stand-ins: 500-day historical VaR, and faster ones of different heights."""
    market = data.simulate(7, 3000)
    profit = pd.Series(100 * market["ret"] - 0.05 * (100 * market["ret"]).clip(upper=0) ** 2, market.index)
    slow = (-profit).rolling(500).quantile(0.99).shift(1)
    quick = 2.5 * np.sqrt((profit**2).ewm(alpha=0.06).mean()).shift(1)
    size = {"HS": 1, "VC": 0.5, "EWMA": 1, "GARCH": 1.1, "FHS": 1.2, "MC": 1.3, "ML": 0.9}
    var = {(m, v): (slow if m in ("HS", "VC", "MC") else quick)[1001:] * size[m] for m, v in NAMES}
    return market, forecasts_from({k: v.to_numpy() for k, v in var.items()}, market.index[1001:]), profit


@pytest.fixture(scope="module")
def simulated_results(simulated):
    return judge.judge(*simulated)


def test_ten_times_the_money_changes_no_days_late_and_no_verdict(simulated, simulated_results):
    market, forecasts, profit = simulated
    bigger = forecasts.assign(**{m: 10 * forecasts[m] for m in ("var99", "var975", "es975")})
    results = judge.judge(market, bigger, 10 * profit)
    for name, model in simulated_results["models"].items():
        assert results["models"][name]["late"] == model["late"]
        assert results["models"][name]["cost"]["calm_cost"] == pytest.approx(10 * model["cost"]["calm_cost"])
        assert results["models"][name]["tests"]["kupiec"] == model["tests"]["kupiec"]
    assert {h: r["held"] for h, r in results["hypotheses"].items()} == {
        h: r["held"] for h, r in simulated_results["hypotheses"].items()
    }


def test_equal_cost_makes_models_of_the_same_shape_equal(simulated_results):
    models = simulated_results["models"]
    ewma, fhs = models["EWMA full"], models["FHS full"]  # the same forecasts, FHS 1.2 times as high
    assert ewma["equal_cost_scale"] == pytest.approx(1.2 * fhs["equal_cost_scale"])
    assert ewma["late"]["each"] != fhs["late"]["each"]
    assert ewma["late_equal_cost"]["each"] == fhs["late_equal_cost"]["each"]
    assert models["HS full"]["equal_cost_scale"] == 1
    assert models["VC delta"]["equal_cost_scale"] == pytest.approx(2)


def test_results_can_be_published(simulated, simulated_results):
    """Summary statistics only: no list longer than the 66-day average, and none of the market's returns."""
    text = json.dumps(simulated_results)
    longest = max(len(x) for x in lists_in(simulated_results))
    assert longest <= 66
    numbers = {round(abs(x), 12) for x in numbers_in(simulated_results)}
    assert not numbers & {round(abs(r), 12) for r in simulated[0]["ret"]}
    assert len(text) < 1_000_000
    assert len(judge.model_table(simulated_results)) == 16


def lists_in(value):
    children = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return ([value] if isinstance(value, list) else []) + [x for child in children for x in lists_in(child)]


def numbers_in(value):
    if isinstance(value, dict | list):
        return [x for child in (value.values() if isinstance(value, dict) else value) for x in numbers_in(child)]
    return [value] if isinstance(value, float) else []


def test_judge_refuses_gaps_and_missing_numbers(simulated):
    market, forecasts, profit = simulated
    with pytest.raises(ValueError, match="cover every market day"):
        judge.judge(market, forecasts[forecasts["date"] != market.index[2000]], profit)
    with pytest.raises(ValueError, match="missing or not finite"):
        judge.judge(market, forecasts.drop(index=5), profit)
    with pytest.raises(ValueError, match="profit is missing"):
        judge.judge(market, forecasts, profit.drop(market.index[1500]))
    with pytest.raises(ValueError, match="duplicate"):
        judge.judge(market, pd.concat([forecasts, forecasts.iloc[:1]]), profit)


@pytest.mark.parametrize("made_up", [True, False])
def test_the_command_writes_results_and_tables(simulated, tmp_path, monkeypatch, made_up):
    from late_alarm import __main__ as command

    market, forecasts, profit = simulated
    # Each source gives its own market, and the models must get the one that was asked for
    asked, other = ("simulate", "load") if made_up else ("load", "simulate")
    given_to_source, given_to_models = [], []
    monkeypatch.setattr(command.data, asked, lambda *given: given_to_source.append(given) or market)
    monkeypatch.setattr(command.data, other, lambda *given: pytest.fail("the wrong market"))

    def run(given):
        given_to_models.append(given)
        return forecasts, pd.DataFrame({"full": profit.iloc[1:]})

    monkeypatch.setattr(command.models, "run", run)
    monkeypatch.setattr(command.portfolio, "compare", lambda given: ({"days": 5}, {"held": True, "found": {}}))
    monkeypatch.setattr("sys.argv", ["late_alarm", "--simulated"] if made_up else ["late_alarm"])
    monkeypatch.setenv("GIT_COMMIT", "abc")
    monkeypatch.chdir(tmp_path)
    command.main()
    assert given_to_source == [(judge.SEED, 9197) if made_up else ("raw",)] and given_to_models[0] is market
    end = "-simulated" if made_up else ""
    assert {path.name for path in tmp_path.iterdir()} == {f"results{end}", f"daily{end}"} | (set() if made_up else {"site"})
    folder = tmp_path / f"results{end}"
    results = json.loads((folder / "results.json").read_text())
    assert results["made_from"]["commit"] == "abc"
    assert results["made_from"]["simulated_market"] is made_up
    assert results["sample"]["data_end"] == str(market.index[-1].date())
    assert len(pd.read_csv(folder / "models.csv")) == 16
    assert len(pd.read_csv(folder / "shocks.csv")) == results["sample"]["shocks"]
    assert pd.read_csv(folder / "hypotheses.csv")["hypothesis"].tolist() == ["H1", "H2", "H3", "H4", "H5", "H6", "H7"]
    assert results["portfolio"] == {"days": 5}
    page = json.loads(((folder if made_up else tmp_path / "site") / "data.json").read_text())
    assert list(page["models"]) == judge.HEADLINE and page["sample"] == results["sample"]
    assert page["turns"] == [shock["date"] for shock in results["shocks"] if shock["is_turn"]]
    for name, model in page["models"].items():
        full = results["models"][name]
        assert model["late"]["each"] == full["late"]["each"] and model["late"]["range95"] == full["late"]["range95"]
        assert (model["late_equal_cost"], model["cost"]) == (full["late_equal_cost"]["mean"], full["cost"]["calm_cost"])
        assert model["cost_range95"] == full["cost"]["range95"]["calm_cost"]
    assert page["models"]["EWMA full"]["speed"] == results["models"]["EWMA full"]["late"]["against_hs"]["verdict"]
    assert page["models"]["EWMA full"]["price"] == results["models"]["EWMA full"]["cost"]["calm_cost_against_hs"]["verdict"]
    turns = [market.index.get_loc(shock["date"]) for shock in results["shocks"] if shock["is_turn"]]
    days = sorted({t + k for t in turns for k in range(1, 21)})
    assert list(command.after_turns(market.index, results["shocks"])) == list(market.index[days])
    rms = np.sqrt((profit.iloc[days] ** 2).mean())
    assert results["profit_split"]["after_turns"]["profit"] == pytest.approx(rms, rel=1e-3)
    assert len(pd.read_csv(tmp_path / f"daily{end}" / "forecasts.csv")) == len(forecasts)
    assert command.publishable({"a": [1.23456, math.nan], "b": 2026}) == {"a": [1.235, None], "b": 2026}


def test_daily_values_are_saved_before_anything_can_go_wrong(simulated, tmp_path, monkeypatch):
    from late_alarm import __main__ as command

    market, forecasts, profit = simulated
    monkeypatch.setattr(command.data, "simulate", lambda seed, days: market)
    monkeypatch.setattr(command.models, "run", lambda given: (forecasts, pd.DataFrame({"full": profit.iloc[1:]})))
    monkeypatch.setattr(command.judge, "judge", lambda *given: 1 / 0)
    monkeypatch.setattr("sys.argv", ["late_alarm", "--simulated"])
    monkeypatch.setenv("GIT_COMMIT", "abc")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ZeroDivisionError):
        command.main()
    assert len(pd.read_csv(tmp_path / "daily-simulated" / "forecasts.csv")) == len(forecasts)


def test_the_settings_fixed_in_the_plan():
    assert (judge.SEED, judge.DRAWS) == (20261228, 10_000)
