"""Each risk model against a slow, plain version of its rule in HYPOTHESES.md. Simulated markets only."""

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from scipy.linalg import sqrtm
from sklearn.ensemble import HistGradientBoostingRegressor

from late_alarm import _core, data, models

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")

FIRST, REFIT = models.FIRST, models.REFIT
YIELDS = ["y3m", "y6m", "y1", "y2", "y3", "y5", "y7", "y10"]
RISK = ["var99", "var975", "es975"]
PNL = {"full": _core.pnl_full, "shortcut": _core.pnl_shortcut}
# First forecast, just before and on a refit, and the last day
DAYS = [FIRST, FIRST + REFIT - 1, FIRST + REFIT, FIRST + 58]

MARKET = data.simulate(11, FIRST + 59)
# Close the market until 7 calendar days have passed before the second of those days
WAIT = 7 - (MARKET.index[DAYS[1]] - MARKET.index[DAYS[1] - 1]).days
MARKET.index = MARKET.index[: DAYS[1]].append(MARKET.index[DAYS[1] :] + pd.Timedelta(days=WAIT)).rename("date")
LEVELS = np.column_stack([np.log1p(MARKET["ret"]).cumsum(), np.log(MARKET["vol"]), MARKET[YIELDS]])
MOVES = np.vstack([np.full(10, np.nan), LEVELS[1:] - LEVELS[:-1]])  # MOVES[t] is the move of day t


FITS = {}  # what run() fitted, by the window it fitted on


def window_key(column):
    return tuple(column.round(12))


@pytest.fixture(scope="module")
def result():
    def fit_and_remember(column, fit=models.fit_garch):
        FITS[window_key(column)] = found = fit(column)
        return found

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(models, "fit_garch", fit_and_remember)
        return models.run(MARKET)


def forecast(result, t, model, valuation):
    f = result[0]
    row = f[(f["date"] == MARKET.index[t]) & (f["model"] == model) & (f["valuation"] == valuation)]
    assert len(row) == 1
    return row[RISK].to_numpy()[0]


def losses(t, moves, pnl=_core.pnl_full):
    """Losses on day t of the book set the evening before."""
    before = MARKET.iloc[t - 1]
    return -pnl(before[YIELDS].to_numpy(), before["vol"], (MARKET.index[t] - MARKET.index[t - 1]).days, moves)


def plain_risk(x):
    var975 = np.quantile(x, 0.975)
    return [np.quantile(x, 0.99), var975, np.mean([loss for loss in x if loss >= var975])]


def slow_garch(moves, alpha, beta):
    """Variance of each day of the window and of the day after it."""
    long_run = sum(x * x for x in moves) / len(moves)
    variance = [long_run]
    for x in moves:
        variance.append((1 - alpha - beta) * long_run + alpha * x * x + beta * variance[-1])
    return np.array(variance)


def floored(vol, factor):
    return np.maximum(vol, 0.0001) if factor >= 2 else vol


# ---- The book's profit, VaR and ES ----


def test_risk_of_the_losses_1_to_100():
    x = np.random.default_rng(0).permutation(np.arange(1.0, 101))
    # NumPy's default quantile: 1 + 0.99 * 99 and 1 + 0.975 * 99. The losses at or above 97.525 are 98, 99 and 100.
    assert models.risk(x) == pytest.approx((99.01, 97.525, 99))


@pytest.mark.parametrize("valuation", PNL)
def test_profit_is_the_realised_move_on_yesterdays_book(result, valuation):
    profit = result[1][valuation]
    assert list(profit.index) == list(MARKET.index[1:])
    for t in (1, 2, 500, *DAYS):
        assert profit[MARKET.index[t]] == pytest.approx(-losses(t, MOVES[t : t + 1], PNL[valuation])[0], abs=1e-10)


# ---- HS ----


@pytest.mark.parametrize("valuation", PNL)
@pytest.mark.parametrize("t", DAYS)
def test_hs_is_the_last_500_days(result, t, valuation):
    expected = plain_risk(losses(t, MOVES[t - 500 : t], PNL[valuation]))
    assert forecast(result, t, "HS", valuation) == pytest.approx(expected, abs=1e-9)


# ---- Normal and t models ----


def slopes(t):
    """Change in the book's profit per unit of each factor's move, and per day of time, from full repricing that evening."""
    before = MARKET.iloc[t - 1]

    def profit(days, moves):
        return _core.pnl_full(before[YIELDS].to_numpy(), before["vol"], days, moves)

    h = 1e-5
    factors = (profit(0, h * np.eye(10)) - profit(0, -h * np.eye(10))) / (2 * h)
    one, two, three = (profit(days, np.zeros((1, 10)))[0] for days in (1, 2, 3))
    return factors, 3 * one - 1.5 * two + three / 3  # the slope at 0 of the cubic through 0, 1, 2 and 3 days


def formula(t, cov):
    slope, per_day = slopes(t)
    sd = np.sqrt(slope @ cov @ slope)
    gain = per_day * (MARKET.index[t] - MARKET.index[t - 1]).days
    tail = stats.norm.expect(lambda z: z, lb=stats.norm.ppf(0.975)) / 0.025  # average of a normal's worst 2.5%
    return [2.3263479 * sd - gain, 1.9599640 * sd - gain, tail * sd - gain]


def ewma_by_weights(t):
    """The covariance known on evening t-1, as one weighted sum instead of a recursion."""
    past = MOVES[1:t]
    start, later = past[:250], past[250:]
    age = np.arange(len(later))[::-1]
    return 0.94 ** len(later) * (start.T @ start) / 250 + (later.T * (0.06 * 0.94**age)) @ later


@pytest.mark.parametrize("t", DAYS)
def test_delta_normal_vc_matches_the_formula(result, t):
    cov = np.cov(MOVES[t - 500 : t], rowvar=False)
    assert forecast(result, t, "VC", "delta") == pytest.approx(formula(t, cov), abs=1e-4)


@pytest.mark.parametrize("t", DAYS)
def test_delta_normal_ewma_matches_the_formula(result, t):
    assert forecast(result, t, "EWMA", "delta") == pytest.approx(formula(t, ewma_by_weights(t)), abs=1e-4)


@pytest.mark.parametrize("t", DAYS)
def test_ewma_recursion_equals_its_weights(t):
    assert models.ewma_covariances(MOVES)[t - 1] == pytest.approx(ewma_by_weights(t), rel=1e-9, abs=1e-18)


def test_floor_raises_volatility_and_keeps_correlation():
    vol, corr = np.array([0.01, 0.05] + [0.00004] * 4 + [0.0006] * 4), np.full((10, 10), 0.5) + 0.5 * np.eye(10)
    new_vol, new_corr = models.split(corr * np.outer(vol, vol))
    assert new_vol == pytest.approx([0.01, 0.05] + [0.0001] * 4 + [0.0006] * 4)
    assert new_corr == pytest.approx(corr)


def test_draws():
    normal, student = models.random_draws()
    assert normal.shape == student.shape == (50_000, 10)
    assert stats.kstest(normal.ravel(), "norm").pvalue > 0.01
    # Every column is t with 5 degrees of freedom, scaled to variance 1. Columns share the chi-square, so test each.
    unit = stats.t(5, scale=np.sqrt(3 / 5))
    assert min(stats.kstest(column, unit.cdf).pvalue for column in student.T) > 0.001
    ratio = student / normal
    assert ratio == pytest.approx(np.repeat(ratio[:, :1], 10, axis=1))


@pytest.fixture(scope="module")
def imagined(result):
    """Tomorrow's moves on the last day, with the GARCH fits run() would use there, and what they should look like."""
    t = DAYS[-1]
    fits = garch_fits(t)
    moves, _ = models.scenarios(MOVES[1:t], ewma_by_weights(t), fits, *models.random_draws())
    window = MOVES[t - 1000 : t]
    vols = np.column_stack([floored(np.sqrt(slow_garch(window[:, k], *fits[k])), k) for k in range(10)])
    garch = np.corrcoef(window / vols[:-1], rowvar=False) * np.outer(vols[-1], vols[-1])
    plain = np.cov(MOVES[t - 500 : t], rowvar=False)
    return moves, {"VC": plain, "MC": plain, "EWMA": ewma_by_weights(t), "GARCH": garch}


@pytest.mark.parametrize("model", ["VC", "EWMA", "GARCH", "MC"])
def test_random_moves_have_the_right_covariance(imagined, model):
    moves, target = imagined[0][model], imagined[1][model]
    vol = np.sqrt(np.diag(target))
    assert moves.shape == (50_000, 10)
    assert np.abs(moves.mean(axis=0) / vol).max() < 4 / np.sqrt(50_000)
    # A variance from 50,000 draws is off by about 0.006 for a normal and 0.013 for this t (in units of the volatilities)
    off = np.abs((np.cov(moves, rowvar=False) - target) / np.outer(vol, vol)).max()
    assert off < (0.052 if model == "MC" else 0.026)


@pytest.mark.parametrize("model", ["VC", "EWMA", "GARCH", "MC"])
def test_random_moves_are_these_very_draws(imagined, model):
    """The seed, the order of the draws and the symmetric square root, written out again."""
    rng = np.random.default_rng(20261228)
    draws = rng.standard_normal((50_000, 10))
    if model == "MC":
        draws = draws * np.sqrt(3 / rng.chisquare(5, size=(50_000, 1)))
    cov = imagined[1][model]
    vol = np.sqrt(np.diag(cov))
    corr = cov / np.outer(vol, vol)
    floors = np.array([0, 0] + [0.0001] * 8)
    expected = draws @ sqrtm(corr).real * np.maximum(vol, floors)
    assert imagined[0][model] == pytest.approx(expected, rel=1e-6, abs=1e-10)


@pytest.mark.parametrize("model", ["VC", "EWMA", "GARCH", "MC"])
@pytest.mark.parametrize("valuation", PNL)
def test_random_moves_are_repriced(result, imagined, model, valuation):
    t = DAYS[-1]
    expected = plain_risk(losses(t, imagined[0][model], PNL[valuation]))
    assert forecast(result, t, model, valuation) == pytest.approx(expected, abs=1e-8)


# ---- GARCH ----


def garch_fits(t):
    """The run's own fits from the latest refit day on or before t. Fitting again gives other last digits on some computers."""
    refit = FIRST + (t - FIRST) // REFIT * REFIT
    return [FITS[window_key(column)] for column in MOVES[refit - 1000 : refit].T]


def garch_series(alpha, beta, days, seed):
    z = np.random.default_rng(seed).standard_normal(days)
    x, variance = np.empty(days), 1.0
    for i in range(days):
        x[i] = np.sqrt(variance) * z[i]
        variance = (1 - alpha - beta) + alpha * x[i] ** 2 + beta * variance
    return 0.01 * x


def grid_search(x):
    """Best average of log(variance) + square / variance on a fine grid, all grid points in one plain recursion."""
    few_near_0 = 0.999 * np.linspace(0, 1, 100) ** 2  # finer where alpha is tiny
    alpha, beta = (g.ravel() for g in np.meshgrid(few_near_0, np.linspace(0, 0.999, 100)))
    allowed = alpha + beta <= 0.999 + 1e-12
    alpha, beta = alpha[allowed], beta[allowed]
    squares = x**2 / np.mean(x**2)
    variance, total = np.ones(len(alpha)), 0
    for s in squares:
        total = total + np.log(variance) + s / variance
        variance = (1 - alpha - beta) + alpha * s + beta * variance
    return total.min() / len(x)


@pytest.mark.parametrize(("alpha", "beta"), [(0.08, 0.90), (0.15, 0.70)])
def test_garch_recovers_known_parameters(alpha, beta):
    found = models.fit_garch(garch_series(alpha, beta, 100_000, seed=1))
    assert found == pytest.approx((alpha, beta), abs=0.02)


def rounded_and_mostly_flat():
    """A yield that is published to 1 basis point and moves on one day in 20."""
    rng = np.random.default_rng(4)
    return 0.0001 * rng.choice([-1, 0, 1], p=[0.025, 0.95, 0.025], size=1000)


def volatility_moves(seed):
    return np.diff(np.log(data.simulate(seed, 1001)["vol"].to_numpy()))


def ends_in_a_crash():
    """Two peaks: the climb from the best grid point alone ends on the lower one."""
    x = np.log1p(data.simulate(6, 1100)["ret"]).to_numpy()[1:1001].copy()
    x[-1] = -0.242
    return x


@pytest.mark.parametrize(
    "x",
    [garch_series(0.08, 0.90, 1000, 2), garch_series(0.3, 0.3, 1000, 3), *MOVES[1:1001, [0, 1, 2, 9]].T]
    + [rounded_and_mostly_flat(), np.eye(1000)[700] * 0.0001, ends_in_a_crash(), garch_series(0.05, 0.949, 1000, 0)]
    + [volatility_moves(87), volatility_moves(75)],
    ids=["calm", "jumpy", "index", "vol", "y3m", "y10", "mostly flat", "one move", "crash", "slow to forget"]
    + ["alpha only", "tiny alpha"],
)
def test_garch_fit_is_at_least_as_good_as_a_grid_search(x):
    alpha, beta = models.fit_garch(x)
    assert alpha >= 0 and beta >= 0 and alpha + beta <= 0.999 + 1e-12
    variance = slow_garch(x, alpha, beta)[:-1] / np.mean(x**2)
    assert np.mean(np.log(variance) + x**2 / np.mean(x**2) / variance) <= grid_search(x) + 1e-6


# ---- FHS ----


def slow_fhs(window, fits):
    """Each factor's past moves, divided by their own day's volatility and multiplied by tomorrow's."""
    out = np.empty_like(window)
    for k in range(10):
        vol = floored(np.sqrt(slow_garch(window[:, k], *fits[k])), k)
        for day in range(len(window)):
            out[day, k] = window[day, k] / vol[day] * vol[-1]
    return out


@pytest.mark.parametrize("valuation", PNL)
@pytest.mark.parametrize("t", DAYS)
def test_fhs_matches_the_slow_version(result, t, valuation):
    expected = plain_risk(losses(t, slow_fhs(MOVES[t - 1000 : t], garch_fits(t)), PNL[valuation]))
    assert forecast(result, t, "FHS", valuation) == pytest.approx(expected, abs=1e-8)


def fhs(window, fits):
    return models.scenarios(window, np.eye(10), fits, *models.random_draws())[0]["FHS"]


def test_fhs_is_plain_history_when_volatility_is_constant():
    # Moves of one size and random sign have the same square every day, so any GARCH volatility stays constant
    window = 0.01 * np.random.default_rng(6).choice([-1.0, 1.0], size=(1000, 10))
    assert fhs(window, [(0.1, 0.85)] * 10) == pytest.approx(window)


def test_fhs_scales_up_when_volatility_doubles():
    window = 0.01 * np.random.default_rng(6).choice([-1.0, 1.0], size=(1000, 10))
    window[-200:] *= 2
    ratio = np.abs(fhs(window, [(0.1, 0.85)] * 10) / window)
    # Squares are 1, then 4, so the long-run variance is 0.8 * 1 + 0.2 * 4 = 1.6. The recursion settles where
    # h = 0.05 * 1.6 + 0.1 * square + 0.85 * h: at 1.2 in the old days and 3.2 in the new ones.
    assert ratio[300:800] == pytest.approx(np.full((500, 10), np.sqrt(3.2 / 1.2)), rel=1e-3)
    assert ratio[-50:] == pytest.approx(np.ones((50, 10)), rel=1e-3)


def test_fhs_floor_keeps_rounding_noise_from_exploding():
    rng = np.random.default_rng(7)
    window = 0.01 * rng.standard_normal((1000, 10))
    window[:, 2] = 0.00001 * rng.standard_normal(1000)  # far below 1 basis point: divided and multiplied by the floor
    window[:, 3] = 0
    scaled = fhs(window, [(0.1, 0.85)] * 10)
    assert scaled[:, 2] == pytest.approx(window[:, 2])
    assert (scaled[:, 3] == 0).all()


# ---- ML ----


def slow_inputs(t):
    """The ten numbers known on evening t-1, one at a time."""
    vol, y = MARKET["vol"].to_numpy(), MARKET[YIELDS].to_numpy()
    profit = PROFIT[1:t]

    def rms(x):
        return np.sqrt(np.mean(np.square(x)))

    return [
        vol[t - 1],
        np.log(vol[t - 1] / vol[t - 2]),
        np.log(vol[t - 1] / vol[t - 6]),
        rms(profit[-5:]),
        rms(profit[-20:]),
        rms(profit[-60:]),
        -profit[-1],
        y[t - 1, 7],
        y[t - 1, 7] - y[t - 1, 0],
        rms(np.diff(y[t - 21 : t, 7])),
    ]


PROFIT = np.array([np.nan] + [-losses(t, MOVES[t : t + 1])[0] for t in range(1, len(MARKET))])


@pytest.mark.parametrize("valuation", PNL)
@pytest.mark.parametrize("t", DAYS)
def test_ml_matches_the_slow_version(result, t, valuation):
    refit = FIRST + (t - FIRST) // REFIT * REFIT
    x = np.array([slow_inputs(day) for day in range(61, refit)])
    y = np.array([losses(day, MOVES[day : day + 1], PNL[valuation])[0] for day in range(61, refit)])
    tree = {
        level: HistGradientBoostingRegressor(
            loss="quantile", quantile=level, max_iter=100, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=50,
            early_stopping=False,
        ).fit(x, y)
        for level in (0.99, 0.975)
    }  # fmt: skip
    today = np.array([slow_inputs(t)])
    fitted, var975 = tree[0.975].predict(x), tree[0.975].predict(today)[0]
    ratio = np.mean([loss / v for loss, v in zip(y, fitted, strict=True) if loss > v])
    expected = [max(tree[0.99].predict(today)[0], var975), var975, var975 * ratio]
    assert forecast(result, t, "ML", valuation) == pytest.approx(expected, abs=1e-8)


def test_ml_99_is_never_below_97_5():
    rng = np.random.default_rng(1)
    start = 2500  # late enough to show that it trains on all past days, not on a window
    inputs = rng.uniform(size=(start + REFIT, 10))
    loss = rng.standard_t(3, size=start + REFIT) * (1 + 3 * inputs[:, 0])
    today = slice(start, start + REFIT)
    past = slice(61, start)
    plain = [
        HistGradientBoostingRegressor(
            loss="quantile", quantile=level, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=50, early_stopping=False
        ).fit(inputs[past], loss[past]).predict(inputs[today])
        for level in (0.99, 0.975)
    ]  # fmt: skip
    assert (plain[0] < plain[1]).any()  # or this test shows nothing
    var99, var975, _ = models.ml_block(inputs, loss, start).T
    assert var975 == pytest.approx(plain[1])
    assert var99 == pytest.approx(np.maximum(*plain))


def test_ml_predicts_nothing_above_its_training_range():
    rng = np.random.default_rng(8)
    inputs = rng.uniform(size=(FIRST + REFIT, 10))
    loss = 10 * inputs[:, 0] + rng.standard_normal(len(inputs))
    inputs[FIRST:] = 1000  # a crisis far outside anything seen
    var99, var975, _ = models.ml_block(inputs, loss, FIRST).T
    assert (var99 > 8).all() and (var99 <= loss[61:FIRST].max()).all()
    assert (var975 <= loss[61:FIRST].max()).all()


# ---- The whole run ----


def test_shape(result):
    forecasts, profit = result
    assert list(forecasts.columns) == ["date", "model", "valuation", *RISK]
    assert list(forecasts["date"].unique()) == list(MARKET.index[FIRST:])
    assert not forecasts.duplicated(["date", "model", "valuation"]).any()
    assert len(forecasts) == 59 * 16
    assert list(profit.columns) == ["full", "shortcut"]


def test_same_bits_with_one_thread(result, monkeypatch):
    monkeypatch.setattr(models, "THREADS", 1)
    forecasts, profit = models.run(MARKET)
    pd.testing.assert_frame_equal(forecasts, result[0], check_exact=True)
    pd.testing.assert_frame_equal(profit, result[1], check_exact=True)


def test_a_scenario_without_a_curve_names_the_model_and_the_day():
    market = data.simulate(12, FIRST + 3)
    market.loc[market.index[FIRST - 1] :, "y10"] += 0.09
    with pytest.raises(ValueError, match=rf"HS full on {market.index[FIRST].date()}: no finite answer"):
        models.run(market)


def test_a_yield_stuck_at_zero():
    market = data.simulate(12, FIRST + 3)
    market["y3m"] = 0.0
    market["y6m"] = 0.0004 + rounded_and_mostly_flat().cumsum().round(4)[np.arange(len(market)) % 1000]
    forecasts, _ = models.run(market)
    assert np.isfinite(forecasts[RISK]).all(axis=None)
    assert (forecasts["var99"] > 0).all()


# ---- Coverage in a market whose true risk is known ----


def true_losses(market, t, draws):
    before = market.iloc[t - 1]
    moves = data.true_moves(market.iloc[t], before["vol"], draws, seed=t)
    days = (market.index[t] - market.index[t - 1]).days
    return -_core.pnl_full(before[YIELDS].to_numpy(), before["vol"], days, moves)


def test_true_distribution_is_beaten_on_1_percent_of_days():
    market = data.simulate(21, 2001)
    moves = models.factor_moves(market)
    beaten = 0
    for t in range(1, 2001):
        before = market.iloc[t - 1]
        days = (market.index[t] - market.index[t - 1]).days
        loss = -_core.pnl_full(before[YIELDS].to_numpy(), before["vol"], days, moves[t : t + 1])[0]
        beaten += loss > np.quantile(true_losses(market, t, 5000), 0.99)
    # 2,000 independent days at 1% give 20, give or take 4.4. The band is three of those either way.
    assert 7 <= beaten <= 33


@pytest.fixture(scope="module")
def chance_of_beating():
    """For each model, the average true chance of a loss above its 99% VaR, over every 4th of 800 days.

    Asking the true distribution instead of counting beaten days takes most of the luck out: 800 days would give only 8.
    """
    market = data.simulate(21, FIRST + 800)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(models, "DRAWS", 5000)  # for speed: their luck is small against the bands below
        forecasts, _ = models.run(market)
    var99 = forecasts[forecasts["valuation"] == "full"].pivot(index="date", columns="model", values="var99")
    chances = [
        (true_losses(market, t, 5000)[:, None] > var99.loc[market.index[t]].to_numpy()).mean(axis=0)
        for t in range(FIRST, len(market), 4)
    ]
    return dict(zip(var99.columns, np.mean(chances, axis=0), strict=True))


# FHS should be near 1%. A normal curve with the right volatility is beaten on 1.4% of days here, because this market has
# the fatter tails of a t with 7 degrees of freedom, so GARCH's band reaches higher. Both leave about half as much again for
# parameters estimated from 1,000 days. VC, too slow and too thin, must fall outside.
def test_fhs_and_garch_come_close_to_1_percent(chance_of_beating):
    assert 0.007 < chance_of_beating["FHS"] < 0.015
    assert 0.007 < chance_of_beating["GARCH"] < 0.022
    assert chance_of_beating["VC"] > 0.022
