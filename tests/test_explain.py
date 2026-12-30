import numpy as np
import pytest

from late_alarm import _core, data, explain, models

MARKET = data.simulate(3, 400)


@pytest.fixture(scope="module")
def profit():
    par, vol = MARKET[list(data.YIELD_COLS)].to_numpy(), MARKET["vol"].to_numpy()
    moves, days = models.factor_moves(MARKET), np.diff(MARKET.index).astype("timedelta64[D]").astype(int)
    return {
        name: np.array([pnl(par[t - 1], vol[t - 1], int(days[t - 1]), moves[t : t + 1])[0] for t in range(1, 400)])
        for name, pnl in (("full", _core.pnl_full), ("shortcut", _core.pnl_shortcut))
    }


def test_the_parts_add_up(profit):
    parts = explain.explain(MARKET, profit["full"])
    assert parts.sum(axis=1).to_numpy() == pytest.approx(profit["full"], abs=1e-12)
    # What they explain is the delta-gamma shortcut, which the core works out on its own
    assert parts[explain.PARTS].sum(axis=1).to_numpy() == pytest.approx(profit["shortcut"], abs=1e-10)


def test_each_part_moves_only_with_its_own_cause():
    still = MARKET.iloc[:2].copy()
    still.iloc[1, 1:10] = still.iloc[0, 1:10]
    causes = {"index": {"ret": 0.02}, "volatility": {"vol": 0.25}, "rates": {"y10": 0.05}, "time": {}}
    for cause, change in causes.items():
        market = still.copy()
        market.loc[market.index[1], "ret"] = 0.0
        for column, value in change.items():
            market.loc[market.index[1], column] = value
        parts = explain.explain(market, np.zeros(1)).iloc[0]
        assert {name for name in explain.PARTS if abs(parts[name]) > 1e-12} == {cause, "time"}


def test_summary_sizes(profit):
    parts = explain.explain(MARKET, profit["full"])
    some = parts.index[10:30]
    result = explain.summarise(parts, profit["full"], some)
    assert result["after_turns"]["rates"] == pytest.approx(np.sqrt(np.mean(parts["rates"].iloc[10:30] ** 2)))
    assert result["all_days"]["profit"] == pytest.approx(np.sqrt(np.mean(profit["full"] ** 2)))
    after = np.sqrt(np.mean(profit["full"][10:30] ** 2))
    assert result["after_turns"]["profit"] == pytest.approx(after)
    unexplained = np.sqrt(np.mean(parts["unexplained"].iloc[10:30] ** 2))
    assert result["after_turns"]["unexplained_over_profit"] == pytest.approx(unexplained / after)
    for sign in (1, -1):  # the largest is a loss in one of the two
        largest = explain.summarise(sign * parts, profit["full"], some)["largest_unexplained"]
        assert largest == pytest.approx(np.abs(parts["unexplained"]).max())


def test_a_missing_return_is_refused(profit):
    market = MARKET.copy()
    market.iloc[200, market.columns.get_loc("ret")] = np.nan
    with pytest.raises(ValueError, match="finite"):
        explain.explain(market, profit["full"])
