"""Seven risk models. Each one forecasts tomorrow's loss on the book from what is known this evening.

run() does it for a whole market. Row t of every array belongs to day t: moves[t] takes the market from evening t-1 to
evening t. A forecast for day t may use moves[1:t], the prices of evening t-1 and the date of t.
"""

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from late_alarm import _core
from late_alarm.data import YIELD_COLS

SEED = 20261228
DRAWS = 50_000
SHORT, LONG = 500, 1000  # days of history: HS, VC and MC use the short window, GARCH and FHS the long one
FIRST = LONG + 1  # the first day with 1,000 moves before it
REFIT = 21
DECAY, EWMA_START = 0.94, 250
MAX_PERSISTENCE = 0.999
FLOOR = np.array([0.0, 0.0] + [1e-4] * len(YIELD_COLS))  # smallest volatility: 1 basis point, for yields only
ML_START = 61  # the first day with 60 profits before it
THREADS = 4

VALUATIONS = {"full": _core.pnl_full, "shortcut": _core.pnl_shortcut}


def factor_moves(market):
    """Index log return, option volatility log change and 8 yield changes. The first row has no evening before it."""
    moves = np.full((len(market), 10), np.nan)
    moves[:, 0] = np.log1p(market["ret"])
    moves[1:, 1] = np.diff(np.log(market["vol"]))
    moves[1:, 2:] = np.diff(market[list(YIELD_COLS)], axis=0)
    return moves


def risk(losses):
    """99% VaR, 97.5% VaR and 97.5% ES of equally likely losses."""
    var99, var975 = np.quantile(losses, [0.99, 0.975])
    return var99, var975, losses[losses >= var975].mean()


# ---- Normal and t models: volatilities, correlations and random draws ----


def split(cov):
    """Volatilities, floored, and correlations. A factor that never moved gets correlation 0 with the others."""
    vol = np.sqrt(np.diag(cov))
    divisor = np.where(vol > 0, vol, 1)
    corr = cov / np.outer(divisor, divisor)
    np.fill_diagonal(corr, 1)
    return np.maximum(vol, FLOOR), corr


def ewma_covariances(moves):
    """Row t is the covariance known on evening t."""
    out = np.full((len(moves), 10, 10), np.nan)
    start = moves[1 : EWMA_START + 1]
    cov = start.T @ start / EWMA_START
    for t in range(EWMA_START + 1, len(moves)):
        cov = DECAY * cov + (1 - DECAY) * np.outer(moves[t], moves[t])
        out[t] = cov
    return out


def random_draws():
    """Independent normal draws, and the same draws as Student t with 5 degrees of freedom and variance 1."""
    rng = np.random.default_rng(SEED)
    normal = rng.standard_normal((DRAWS, 10))
    chi_square = rng.chisquare(5, size=(DRAWS, 1))  # one per draw, shared by all factors
    return normal, normal * np.sqrt(3 / chi_square)  # t is normal * sqrt(5 / chi_square), and its variance is 5/3


def correlate(draws, vol, corr):
    """Give independent draws these volatilities and correlations."""
    # The symmetric square root exists for yields that move in lockstep, where Cholesky fails, and it changes smoothly
    # from day to day.
    values, vectors = np.linalg.eigh(corr)
    root = vectors * np.sqrt(values.clip(0)) @ vectors.T
    return draws @ root * vol


def delta_normal(par, option_vol, days, vol, corr):
    """The textbook formula: first-order sensitivities, normal moves, and the day's gain from time passing."""
    first, _ = _core.sensitivities(par, option_vol)
    exposure = first[:10] * vol
    exposure[1] *= option_vol  # the sensitivity is per change in volatility, the move is a log change
    sd = np.sqrt(exposure @ corr @ exposure)
    gain = first[10] * days / 365
    z99, z975 = norm.ppf([0.99, 0.975])
    return z99 * sd - gain, z975 * sd - gain, norm.pdf(z975) / 0.025 * sd - gain


# ---- GARCH(1,1), one factor at a time ----


def garch_variance(squares, alpha, beta):
    """Variance of each day and, last, of tomorrow. Everything is in units of the long-run variance.

    The recursion h[i+1] = (1 - alpha - beta) + alpha * squares[i] + beta * h[i] with h[0] = 1 is the same as
    h = 1 + alpha * u with u[i+1] = (squares[i] - 1) + beta * u[i] and u[0] = 0, which lfilter runs quickly.
    """
    return 1 + alpha * lfilter([0, 1], [1, -beta], np.append(squares - 1, 0))


def fit_garch(moves):
    """Alpha and beta of one factor by maximum likelihood, with the long-run variance set to the average square."""
    long_run = np.mean(moves**2)
    if long_run == 0:  # it never moved: nothing to fit, and the floor takes over
        return 0.0, 0.0
    squares = moves**2 / long_run

    def loss(guess):
        persistence, share = guess  # alpha + beta, and alpha's share of it, so that the limits are plain bounds
        variance = garch_variance(squares, persistence * share, persistence * (1 - share))[:-1]
        return np.mean(np.log(variance) + squares / variance)

    # The likelihood can have several peaks, some of them at a tiny share or at a share of 1. So climb from the twenty
    # best points of a grid that reaches both ends. The check in R showed that a narrower grid missed some.
    grid = [
        (p, s)
        for p in (0.05, 0.2, 0.4, 0.6, 0.75, 0.85, 0.92, 0.96, 0.98, 0.99, 0.996, 0.999)
        for s in (0.002, 0.005, 0.01, 0.02, 0.04, 0.07, 0.12, 0.2, 0.35, 0.6, 1)
    ]
    climbs = [
        minimize(loss, start, method="L-BFGS-B", bounds=[(0, MAX_PERSISTENCE), (0, 1)])
        for start in sorted(grid, key=loss)[:20]
    ]
    persistence, share = min(climbs, key=lambda climb: climb.fun).x
    return persistence * share, persistence * (1 - share)


def garch_vols(window, fits):
    """Floored volatility of every factor on each day of the window and, in the last row, tomorrow."""
    long_run = np.mean(window**2, axis=0)
    squares = window**2 / np.where(long_run > 0, long_run, 1)
    variance = [garch_variance(column, *fit) for column, fit in zip(squares.T, fits, strict=True)]
    return np.maximum(np.sqrt(long_run * np.transpose(variance)), FLOOR)


# ---- Machine learning ----


def ml_inputs(market, moves, profit):
    """Row t is what the trees may know about day t: ten numbers from evening t-1."""

    def rms(x, days):
        out = np.full(len(x), np.nan)
        out[days:] = np.sqrt(np.lib.stride_tricks.sliding_window_view(x[1:] ** 2, days).mean(axis=1))
        return out

    log_vol, y10, y3m = np.log(market["vol"]), market["y10"], market["y3m"]
    evening = np.column_stack(
        [market["vol"], log_vol.diff(), log_vol.diff(5)]
        + [rms(profit, days) for days in (5, 20, 60)]
        + [-profit, y10, y10 - y3m, rms(moves[:, 9], 20)]
    )
    return np.vstack([np.full(10, np.nan), evening[:-1]])


@threadpool_limits.wrap(limits=1)  # the refits already run side by side
def ml_block(inputs, losses, t):
    """Fit on every day before t and forecast t and the 20 days after it: 99% VaR, 97.5% VaR and 97.5% ES."""
    past, block = slice(ML_START, t), slice(t, t + REFIT)
    tree99, tree975 = (
        HistGradientBoostingRegressor(
            loss="quantile",
            quantile=level,
            max_iter=100,
            learning_rate=0.05,
            max_leaf_nodes=8,
            min_samples_leaf=50,
            early_stopping=False,
        ).fit(inputs[past], losses[past])
        for level in (0.99, 0.975)
    )
    fitted = tree975.predict(inputs[past])
    beaten = losses[past] > fitted
    es_ratio = np.mean(losses[past][beaten] / fitted[beaten])
    var975 = tree975.predict(inputs[block])
    # The two are fitted apart, so the 99% one can come out below the 97.5% one. It is then raised to it.
    var99 = np.maximum(tree99.predict(inputs[block]), var975)
    return np.column_stack([var99, var975, var975 * es_ratio])


# ---- All models, every day ----


def scenarios(past, ewma, fits, normal, student):
    """Tomorrow's possible moves for the six models that imagine them, and VC's and EWMA's (volatility, correlation)."""
    plain, ewma = split(np.cov(past[-SHORT:], rowvar=False)), split(ewma)
    window = past[-LONG:]
    vols = garch_vols(window, fits)
    scaled = window / vols[:-1]
    _, scaled_corr = split(np.cov(scaled, rowvar=False))
    moves = {
        "HS": past[-SHORT:],
        "VC": correlate(normal, *plain),
        "EWMA": correlate(normal, *ewma),
        "GARCH": correlate(normal, vols[-1], scaled_corr),
        "FHS": scaled * vols[-1],
        "MC": correlate(student, *plain),
    }
    return moves, {"VC": plain, "EWMA": ewma}


# One BLAS thread, because its sums can depend on the number of threads
@threadpool_limits.wrap(limits=1)
def run(market):
    """Forecasts of every model for every day from FIRST on, and the book's profit on every day that has one."""
    moves = factor_moves(market)
    par, option_vol = market[list(YIELD_COLS)].to_numpy(), market["vol"].to_numpy()
    days = np.diff(market.index).astype("timedelta64[D]").astype(int)
    days = np.insert(days, 0, 0)

    def value(pnl, t, moves):
        """Profit on day t of the book set the evening before, for each row of moves."""
        return pnl(par[t - 1], option_vol[t - 1], int(days[t]), moves, THREADS)

    profit = pd.DataFrame(
        {
            name: [np.nan] + [value(pnl, t, moves[t : t + 1])[0] for t in range(1, len(market))]
            for name, pnl in VALUATIONS.items()
        },
        index=market.index,
    )
    # Both versions of ML see the same inputs, from the book's real profit. Only the losses they learn differ.
    inputs = ml_inputs(market, moves, profit["full"].to_numpy())
    blocks = Parallel(n_jobs=THREADS)(
        delayed(ml_block)(inputs, -profit[name].to_numpy(), t)
        for name in VALUATIONS
        for t in range(FIRST, len(market), REFIT)
    )
    ml = dict(zip(VALUATIONS, np.split(np.vstack(blocks), len(VALUATIONS)), strict=True))

    ewma = ewma_covariances(moves)
    normal, student = random_draws()
    rows = []
    for t in range(FIRST, len(market)):
        past = moves[1:t]
        if (t - FIRST) % REFIT == 0:
            fits = [fit_garch(column) for column in past[-LONG:].T]
        imagined, normal_models = scenarios(past, ewma[t - 1], fits, normal, student)
        date = market.index[t]
        for name, pnl in VALUATIONS.items():
            for model, moves_tomorrow in imagined.items():
                try:
                    rows.append((date, model, name, *risk(-value(pnl, t, moves_tomorrow))))
                except ValueError as error:
                    raise ValueError(f"{model} {name} on {date.date()}: {error}") from error
            rows.append((date, "ML", name, *ml[name][t - FIRST]))
        for model, (vol, corr) in normal_models.items():
            rows.append((date, model, "delta", *delta_normal(par[t - 1], option_vol[t - 1], days[t], vol, corr)))

    forecasts = pd.DataFrame(rows, columns=["date", "model", "valuation", "var99", "var975", "es975"])
    if not np.isfinite(forecasts[["var99", "var975", "es975"]]).all(axis=None):
        raise ValueError("a forecast isn't a finite number")
    return forecasts, profit.iloc[1:]
