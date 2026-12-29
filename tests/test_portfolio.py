import numpy as np
import pandas as pd
import pytest
from scipy.optimize import linprog

from late_alarm import _core, data, portfolio

MARKET = data.simulate(4, 1100)
N = len(portfolio.ASSETS)


@pytest.fixture(scope="module")
def returns():
    return portfolio.asset_returns(MARKET)


@pytest.fixture(scope="module")
def solve():
    return portfolio.smallest_risk()


def test_asset_returns_add_up_to_the_book(returns):
    """20 of each note, 40 of the index and the short put on 100 are the book, priced by another function."""
    par, vol = MARKET[list(data.YIELD_COLS)].to_numpy(), MARKET["vol"].to_numpy()
    for t in (1, 5, 250, 900):
        days = (MARKET.index[t] - MARKET.index[t - 1]).days
        move = np.array([[np.log1p(MARKET["ret"].iloc[t]), np.log(vol[t] / vol[t - 1]), *(par[t] - par[t - 1])]])
        r = returns.iloc[t - 1]
        put = 100 * (r["put writer"] - par[t - 1, 0] * days / 365)
        book = 40 * r["index"] + 20 * r[["note 2y", "note 5y", "note 10y"]].sum() + put
        assert book == pytest.approx(_core.pnl_full(par[t - 1], vol[t - 1], days, move)[0], abs=1e-10)


def test_smallest_es_matches_a_linear_program(solve):
    # Unrelated fat-tailed assets, so the best weights are a real mix and depend on how much of the tail counts
    window = 0.01 * np.random.default_rng(0).standard_t(3, size=(1000, N)) * [1, 1.1, 1.2, 1.3, 1.4]
    w = solve["smallest ES"](window)
    assert 0.02 < w.min() and w.max() < 0.38
    # Variables: weights, level, one excess loss per day
    cost = np.r_[np.zeros(N), 1, np.full(1000, 1 / 25)]
    rows = np.hstack([-window, -np.ones((1000, 1)), -np.eye(1000)])
    bounds = [(0, 0.4)] * N + [(None, None)] + [(0, None)] * 1000
    best = linprog(cost, rows, np.zeros(1000), [np.r_[np.ones(N), np.zeros(1001)]], [1], bounds)
    worst25 = np.sort(-window @ w)[-25:].mean()
    assert worst25 == pytest.approx(best.fun, rel=1e-6)


def test_smallest_variance_beats_nearby_weights(returns, solve):
    window = returns.to_numpy()[:1000]
    w = solve["smallest variance"](window)
    assert w.sum() == pytest.approx(1) and w.min() >= 0 and w.max() <= 0.4 + 1e-9
    rng = np.random.default_rng(0)
    others = rng.dirichlet(np.ones(N), 5000)
    others = others[others.max(axis=1) <= 0.4]
    assert (window @ w).var() <= (window @ (0.9 * w + 0.1 * others).T).var(axis=0).min() * (1 + 1e-9)


def test_costs_drift_and_timing_by_hand():
    """Ten assets-days worked out by hand: buy on the first trading day, earn from the next, trade back next month."""
    dates = pd.bdate_range("2000-01-03", periods=1045)
    r = pd.DataFrame(0.0, index=dates, columns=portfolio.ASSETS)
    trades = portfolio.first_days_of_months(dates)
    start, second = trades[:2]
    assert start >= 999 and dates[start].month != dates[start - 1].month
    r.iloc[start, 0] = 0.5  # the trading day itself earns nothing yet
    r.iloc[start + 1, 0] = 0.10
    equal = np.full(N, 0.2)
    out, chosen, _ = portfolio.backtest(r, lambda window: equal)
    assert out.index[0] == dates[start + 1]
    assert out.iloc[0] == pytest.approx(0.2 * 0.10)
    held = np.array([0.22, 0.2, 0.2, 0.2, 0.2]) / 1.02
    cost = np.array([0.001, 0.0002, 0.0002, 0.0002, 0.001]) @ np.abs(equal - held)
    assert out[dates[second]] == pytest.approx(-cost)
    assert np.count_nonzero(out) == 2
    assert len(chosen) == len(trades)


def test_weights_never_use_later_days(returns, solve):
    trades = portfolio.first_days_of_months(returns.index)
    changed = returns.copy()
    changed.iloc[trades[1] + 1 :] = 0.03 * np.random.default_rng(1).standard_normal(changed.iloc[trades[1] + 1 :].shape)
    for choose in solve.values():
        a, b = (portfolio.backtest(x, choose)[1] for x in (returns, changed))
        assert np.array_equal(a[:2], b[:2])
        assert not np.array_equal(a[2:], b[2:])


def test_h7_can_come_out_both_ways(monkeypatch):
    monkeypatch.setattr(portfolio.judge, "DRAWS", 200)
    result, h7 = portfolio.compare(MARKET)
    gap, high = h7["found"]["gap"], h7["found"]["range95"][1]
    assert h7["held"] is not (gap < 0 and high < 0)
    assert set(result["portfolios"]) == {"smallest ES", "smallest variance", "equal weights"}

    def risky_variance():
        rules = {"smallest ES": lambda w: np.array([0, 0.4, 0.4, 0.2, 0.0])}
        return rules | {"smallest variance": lambda w: np.array([0.4, 0, 0, 0.2, 0.4])}

    monkeypatch.setattr(portfolio, "smallest_risk", risky_variance)
    assert portfolio.compare(MARKET)[1]["held"] is False
