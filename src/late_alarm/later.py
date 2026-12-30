"""Measures a reviewer asked for after the results were known. They aren't in HYPOTHESES.md and decide no verdict.

Arrays have one entry per market day, as in judge.py.
"""

import numpy as np

from late_alarm import judge


def days_without_a_cap(var, needed, t):
    """First day with VaR at 80% of the needed level, searched to the end of the data. None if it never comes."""
    enough = var[t:] >= 0.8 * needed
    return int(np.argmax(enough)) if enough.any() else None


def share_high_enough(var, turns, needed, last):
    """Share of days 1 to `last` with VaR at 80% of the needed level, averaged over turns."""
    return float(np.mean([var[t + 1 : t + last + 1] >= 0.8 * needed[t] for t in turns]))


def follows_a_turn(n, turns):
    """Days with a turn 1 to 500 trading days earlier, the window that HS remembers."""
    follows = np.zeros(n, dtype=bool)
    for t in turns:
        follows[t + 1 : t + 501] = True
    return follows


def measure(var99, profit, first, calm, turns, needed):
    """One dictionary per model."""
    names = list(var99)
    forecast_day = np.arange(len(profit)) >= first
    after = follows_a_turn(len(profit), turns)
    groups = {
        "all_days": forecast_day,
        "days_that_are_not_calm": forecast_day & ~calm,
        "calm_days_within_500_days_of_a_turn": calm & after,
        "other_calm_days": calm & ~after,
    }
    var = np.column_stack([var99[name][first:] for name in names])
    draws = judge.bootstrap_ratios(var, np.ones_like(var))
    table = {}
    for i, name in enumerate(names):
        x = var99[name]
        # The one factor that makes losses beat this model on 1% of days. Known only in hindsight.
        factor = float(np.quantile(-profit[first:] / x[first:], 0.99))
        reference = names.index(judge.reference_of(name))
        table[name] = {
            "days_without_a_cap": [days_without_a_cap(x, needed[t], t) for t in turns],
            "share_of_days_1_to_20_high_enough": share_high_enough(x, turns, needed, 20),
            "share_of_days_1_to_60_high_enough": share_high_enough(x, turns, needed, 60),
            "average_var": {group: float(x[days].mean()) if days.any() else None for group, days in groups.items()},
            "all_days_against_hs": {
                "gap": float(var[:, i].mean() - var[:, reference].mean()),
                "range99": judge.quantile_range(draws[:, i] - draws[:, reference], 0.99),
            },
            "if_beaten_on_1_percent": {
                "factor": factor,
                "calm_cost": float(factor * x[calm].mean()),
                "days_late": float(np.mean([judge.days_late(factor * x, needed[t], t)[0] for t in turns])),
            },
            "average_daily_change": float(np.mean(np.abs(np.diff(np.log(x[first:]))))),
        }
    return table
