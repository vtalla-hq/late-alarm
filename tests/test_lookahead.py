"""No forecast may change when the future does. Rows from day t on are replaced by garbage, and only the date of t is kept."""

import numpy as np
import pandas as pd
import pytest

from late_alarm import data, models

MARKET = data.simulate(5, models.FIRST + 45)
FIRST, REFIT = models.FIRST, models.REFIT
YIELDS = list(data.YIELD_COLS)
# The first forecast, the day before a refit, the refit day, the day after it, and one in the middle
DAYS = [FIRST, FIRST + REFIT - 1, FIRST + REFIT, FIRST + REFIT + 1, FIRST + 32]
VERSIONS = {(model, v) for model in ("HS", "VC", "EWMA", "GARCH", "FHS", "MC", "ML") for v in ("full", "shortcut")}
VERSIONS |= {("VC", "delta"), ("EWMA", "delta")}


def garbage_from(t):
    """The market up to evening t-1, then four made-up days."""
    rng = np.random.default_rng(t)
    market = MARKET.iloc[: t + 4].copy()
    later = market.index[t:]
    market.loc[later, "ret"] = rng.uniform(-0.08, 0.08, size=4)
    market.loc[later, "vol"] *= rng.uniform(1.1, 1.5, size=4)
    # Wilder yields than this leave the days after t, whose past they are, with scenarios that no curve fits
    market.loc[later, YIELDS] += rng.uniform(-0.002, 0.002, size=(4, 8))
    dates = market.index.to_numpy().copy()
    dates[t + 1 :] = dates[t] + np.cumsum(rng.integers(2, 9, size=3)).astype("timedelta64[D]")
    return market.set_index(pd.DatetimeIndex(dates))


def versions_that_saw_the_future(run):
    """For each day tried, the (model, valuation) pairs whose forecasts up to and including that day changed."""
    normal, _ = run(MARKET)
    seen = {}
    for t in DAYS:
        changed, _ = run(garbage_from(t))
        before, after = (f[f["date"] <= MARKET.index[t]].reset_index(drop=True) for f in (normal, changed))
        assert set(zip(before["model"], before["valuation"], strict=True)) == VERSIONS
        assert len(before) == (t - FIRST + 1) * len(VERSIONS)
        pd.testing.assert_frame_equal(before.iloc[:, :3], after.iloc[:, :3])
        rows = (before.iloc[:, 3:].to_numpy() != after.iloc[:, 3:].to_numpy()).any(axis=1)
        seen[t] = set(before.loc[rows, ["model", "valuation"]].itertuples(index=False, name=None))
    return seen


def test_no_forecast_sees_its_own_day_or_later():
    assert versions_that_saw_the_future(models.run) == {t: set() for t in DAYS}


def test_the_check_catches_every_model_when_it_may_see_day_t():
    def one_day_early(market):
        return models.run(market.shift(-1).ffill())

    assert versions_that_saw_the_future(one_day_early) == {t: VERSIONS for t in DAYS}


@pytest.mark.parametrize("t", DAYS)
def test_the_garbage_is_garbage(t):
    changed = garbage_from(t)
    assert changed.iloc[:t].equals(MARKET.iloc[:t])
    assert changed.index[t] == MARKET.index[t]
    columns = ["ret", "vol", *YIELDS]
    assert (changed[columns].iloc[t:].to_numpy() != MARKET[columns].iloc[t : t + 4].to_numpy()).all()
