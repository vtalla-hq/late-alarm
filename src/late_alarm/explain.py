"""Where the book's daily profit comes from: rates, the index, volatility and time, and what those don't explain."""

import numpy as np
import pandas as pd

from late_alarm import _core
from late_alarm.data import YIELD_COLS

PARTS = ["index", "volatility", "rates", "time"]


def explain(market, profit):
    """Each day's profit by full repricing, split with the evening before's first and second-order sensitivities."""
    par, vol = market[list(YIELD_COLS)].to_numpy(), market["vol"].to_numpy()
    years = np.diff(market.index).astype("timedelta64[D]").astype(int) / 365
    rows = []
    for t in range(1, len(market)):
        first, second = _core.sensitivities(par[t - 1], vol[t - 1])
        change = np.array([market["ret"].iloc[t], vol[t] - vol[t - 1], *(par[t] - par[t - 1]), years[t - 1]])
        each = change * (first + 0.5 * second * change)
        rows.append([each[0], each[1], each[2:10].sum(), each[10]])
    parts = pd.DataFrame(rows, index=market.index[1:], columns=PARTS)
    parts = parts.assign(unexplained=profit - parts.sum(axis=1, skipna=False))
    if not np.isfinite(parts).all(axis=None):
        raise ValueError("a part of the profit isn't a finite number")
    return parts


def summarise(parts, profit, after_turns):
    """Size of each part (root mean square, per 100 of notional) on all days and on days 1 to 20 after turns."""

    def sizes(days):
        rms = np.sqrt((parts[days] ** 2).mean())
        whole = np.sqrt((profit[days] ** 2).mean())
        return {
            "profit": float(whole),
            **{name: float(x) for name, x in rms.items()},
            "unexplained_over_profit": float(rms["unexplained"] / whole),
        }

    return {
        "all_days": sizes(np.ones(len(parts), dtype=bool)),
        "after_turns": sizes(parts.index.isin(after_turns)),
        "largest_unexplained": float(parts["unexplained"].abs().max()),
    }
