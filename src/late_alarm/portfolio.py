"""Portfolio choice: smallest expected shortfall against smallest variance and equal weights, after trading costs."""

import cvxpy as cp
import numpy as np
import pandas as pd

from late_alarm import _core, judge
from late_alarm.data import YIELD_COLS

ASSETS = ["index", "note 2y", "note 5y", "note 10y", "put writer"]
COST = np.array([0.0010, 0.0002, 0.0002, 0.0002, 0.0010])  # of the amount traded: assumed, not measured
WINDOW, LIMIT, TAIL = 1000, 0.40, 0.025
NOTES = {"note 2y": (2, 3), "note 5y": (5, 5), "note 10y": (10, 7)}  # maturity, column in the par curve


def asset_returns(market):
    """Daily returns. Notes and the put are bought new every evening, as in the book."""
    par, vol, ret = market[list(YIELD_COLS)].to_numpy(), market["vol"].to_numpy(), market["ret"].to_numpy()
    days = np.diff(market.index).astype("timedelta64[D]").astype(int)
    rate = 4 * np.log1p(par[:, 0] / 4)
    rows = []
    for t in range(1, len(market)):
        years = days[t - 1] / 365
        notes = [_core.bond(par[t], par[t - 1, k], maturity, years)["price"] / 100 - 1 for maturity, k in NOTES.values()]
        strike = 100 * np.exp(-vol[t - 1] * np.sqrt(30 / 365))
        sold = _core.option(False, 100, strike, 30 / 365, rate[t - 1], vol[t - 1])["price"]
        owed = _core.option(False, 100 * (1 + ret[t]), strike, 30 / 365 - years, rate[t], vol[t])["price"]
        rows.append([ret[t], *notes, par[t - 1, 0] * years + (sold - owed) / 100])
    return pd.DataFrame(rows, index=market.index[1:], columns=ASSETS)


def smallest_risk():
    """Two functions from a window of past returns to weights: smallest 97.5% ES, and smallest variance."""
    past = cp.Parameter((WINDOW, len(ASSETS)))
    weights, level = cp.Variable(len(ASSETS)), cp.Variable()
    limits = [cp.sum(weights) == 1, weights >= 0, weights <= LIMIT]
    # Rockafellar and Uryasev: at its smallest over `level`, this is the expected shortfall
    shortfall = level + cp.sum(cp.pos(-past @ weights - level)) / (TAIL * WINDOW)
    problems = {
        "smallest ES": cp.Problem(cp.Minimize(shortfall), limits),
        "smallest variance": cp.Problem(cp.Minimize(cp.sum_squares(past @ weights)), limits),
    }

    def solver(name):
        def solve(window):
            # Percent, and for variance around the average, so the solver sees numbers of ordinary size
            past.value = 100 * (window - window.mean(axis=0) if name == "smallest variance" else window)
            problems[name].solve(solver=cp.CLARABEL)
            if problems[name].status != cp.OPTIMAL:
                raise RuntimeError(f"{name}: {problems[name].status}")
            found = weights.value.clip(0, LIMIT)
            return found / found.sum()

        return solve

    return {name: solver(name) for name in problems}


def first_days_of_months(dates):
    """Positions of the first trading day of each month, from the first one with a full window behind it."""
    month = dates.month.to_numpy()
    first = np.flatnonzero(month[1:] != month[:-1]) + 1
    return first[first >= WINDOW - 1]


def backtest(returns, choose):
    """Daily returns after costs. Weights chosen on the evening of a month's first trading day earn from the next day.

    Buying the first holdings comes before the first return, so its cost and its size are left out for every portfolio.
    """
    r = returns.to_numpy()
    trades = first_days_of_months(returns.index)
    held, out, chosen, traded = np.zeros(len(ASSETS)), [], [], 0.0
    for t in range(trades[0], len(r)):
        if t > trades[0]:
            day = held @ r[t]
            held = held * (1 + r[t]) / (1 + day)
        if t in trades:
            target = choose(r[t - WINDOW + 1 : t + 1])
            cost = COST @ np.abs(target - held)
            traded += np.abs(target - held).sum() if t > trades[0] else 0
            held = target
            chosen.append(target)
        else:
            cost = 0.0
        if t > trades[0]:
            out.append((1 + day) * (1 - cost) - 1)
    return pd.Series(out, index=returns.index[trades[0] + 1 :]), np.array(chosen), traded


def shortfall(returns):
    losses = -np.asarray(returns)
    return losses[losses >= np.quantile(losses, 1 - TAIL)].mean()


def compare(market):
    """Out-of-sample results of the three portfolios, and H7."""
    returns = asset_returns(market)
    rules = {**smallest_risk(), "equal weights": lambda window: np.full(len(ASSETS), 1 / len(ASSETS))}
    cash = pd.Series(
        market["y3m"].to_numpy()[:-1] * np.diff(market.index).astype("timedelta64[D]").astype(int) / 365,
        index=market.index[1:],
    )
    daily, table = {}, {}
    for name, choose in rules.items():
        daily[name], chosen, traded = backtest(returns, choose)
        r = daily[name]
        extra = r - cash[r.index]
        table[name] = {
            "es975": float(shortfall(r)),
            "return_a_year": float(252 * r.mean()),
            "volatility_a_year": float(np.sqrt(252) * r.std()),
            "return_above_cash_per_volatility": float(np.sqrt(252) * extra.mean() / extra.std()),
            "traded_a_year": float(traded / len(r) * 252),
            "average_weights": dict(zip(ASSETS, chosen.mean(axis=0).tolist(), strict=True)),
        }

    a, b = daily["smallest ES"].to_numpy(), daily["smallest variance"].to_numpy()
    rng = np.random.default_rng(judge.SEED)
    gaps = []
    for _ in range(judge.DRAWS):
        days = judge.stationary_index(rng, len(a))
        gaps.append(shortfall(a[days]) - shortfall(b[days]))
    gap, range95 = float(shortfall(a) - shortfall(b)), judge.quantile_range(gaps, 0.95)
    lower = gap < 0 and range95[1] < 0
    return {
        "first_day": str(daily["smallest ES"].index[0].date()),
        "days": len(a),
        "portfolios": table,
        "es_gap": {"smallest ES minus smallest variance": gap, "range95": range95},
    }, {"held": not lower, "found": {"gap": gap, "range95": range95}}
