"""The checks on the method itself in HYPOTHESES.md, in simulated markets where the true risk is known.

    python scripts/check_method.py [markets with true risk] [markets for the rules]

The first kind prices 5,000 draws from the true distribution every day, about 25 seconds a market. The second kind only needs
the book's profit and simple stand-in models, so it can use many more markets.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from late_alarm import _core, data, judge

DAYS = 9197  # as many as the real sample has
FIRST = 1001  # the first forecast comes after 1,000 days of moves
DRAWS_PER_DAY = 5_000


def book_profit(market):
    """The standard book's profit on every day after the first, by full repricing."""
    par, vol = market[list(data.YIELD_COLS)].to_numpy(), market["vol"].to_numpy()
    moves = np.column_stack(
        [np.log1p(market["ret"]), np.log(market["vol"]).diff(), np.diff(par, axis=0, prepend=par[:1])]
    )
    gaps = np.diff(market.index).astype("timedelta64[D]").astype(int)
    profit = [
        _core.pnl_full(par[t - 1], vol[t - 1], int(gaps[t - 1]), moves[t : t + 1], 1)[0] for t in range(1, len(par))
    ]
    return np.array([np.nan, *profit])


def true_risk(market, seed, first, draws):
    """True 99% VaR, 97.5% VaR and 97.5% ES of every day: a different set of draws each day, fully repriced."""
    par, vol = market[list(data.YIELD_COLS)].to_numpy(), market["vol"].to_numpy()
    states = market[list(data.STATE_COLS)].to_dict("records")
    gaps = np.diff(market.index).astype("timedelta64[D]").astype(int)
    risk = np.full((3, len(market)), np.nan)
    for t in range(first, len(market)):
        moves = data.true_moves(states[t], vol[t - 1], draws, seed * 100_000 + t)
        losses = -_core.pnl_full(par[t - 1], vol[t - 1], int(gaps[t - 1]), moves, 1)
        var99, var975 = np.quantile(losses, [0.99, 0.975])
        risk[:, t] = var99, var975, losses[losses >= var975].mean()
    return risk


def events(market, profit, first):
    """Turns, needed levels and calm days, exactly as judge() finds them."""
    shocks = judge.find_shocks(market["ret"].to_numpy())
    turns = [t for t in shocks if first < t < len(market) - 60 and judge.risk_ratio(profit, t) >= 1.5]
    s = judge.yardstick(profit, first)
    c = judge.yardstick_multiple(profit, s)
    return turns, {t: judge.needed_level(profit, c, t) for t in turns}, judge.calm_days(s, shocks)


def check_true_model(seed, days=DAYS, first=FIRST, draws=DRAWS_PER_DAY):
    """One market: do the tests pass the true model and catch one that is 30% too low, and is the true model on time?"""
    market = data.simulate(seed, days)
    profit = book_profit(market)
    var99, var975, es975 = true_risk(market, seed, first, draws)
    turns, needed, _ = events(market, profit, first)
    loss = -profit[first:]
    tests = {
        name: judge.forecast_tests(loss, *(size * x[first:] for x in (var99, var975, es975)))
        for name, size in (("true", 1.0), ("too_low", 0.7))
    }
    return {
        "tests": tests,
        "late": [judge.days_late(var99, needed[t], t)[0] for t in turns],
        "needed_against_true": [needed[t] / var99[t + 1 : t + 21].mean() for t in turns],
    }


def stand_ins(profit, seed):
    """Four quick 99% VaR forecasts from the book's past profits, each known the evening before."""
    loss = pd.Series(-profit)
    heads = np.random.default_rng(seed).random(len(loss)) < 0.5
    var = {
        "HS": loss.rolling(500).quantile(0.99),
        "EWMA": 2.326 * np.sqrt((loss**2).ewm(alpha=0.06).mean()),
        "half A": loss.where(heads).rolling(500, min_periods=100).quantile(0.99),
        "half B": loss.where(~heads).rolling(500, min_periods=100).quantile(0.99),
    }
    return {name: v.shift(1).to_numpy() for name, v in var.items()}


def check_rules(seed):
    """One market: do the rules call a difference between two equally good models, and what do calm costs come to?

    The two equal models are historical VaR on two random halves of the last 500 days. Which half a day falls in is a coin
    flip, so neither can be better. "HS" and "EWMA" are quick versions made from the book's past profits.
    """
    market = data.simulate(seed, DAYS)
    profit = book_profit(market)
    turns, needed, calm = events(market, profit, FIRST)
    var = stand_ins(profit, seed)
    late = {name: np.array([judge.days_late(v, needed[t], t)[0] for t in turns]) for name, v in var.items()}

    is_calm = np.repeat(calm[FIRST:, None], len(var), axis=1).astype(float)
    values = np.column_stack([v[FIRST:] for v in var.values()])
    draws = judge.bootstrap_ratios(values * is_calm, is_calm)
    hs, ewma, a, b = (values * is_calm).sum(axis=0) / is_calm.sum(axis=0)
    return {
        "turns": len(turns),
        "equal": judge.compare_late(late["half A"], late["half B"]) if turns else None,
        "ewma": judge.compare_late(late["EWMA"], late["HS"]) if turns else None,
        "cost": {"HS": hs, "EWMA": ewma, "EWMA minus HS": ewma - hs},
        "range95": {"HS": judge.quantile_range(draws[:, 0], 0.95), "EWMA": judge.quantile_range(draws[:, 1], 0.95)},
        "range99": {"EWMA minus HS": judge.quantile_range(draws[:, 1] - draws[:, 0], 0.99)},
        "equal_cost": judge.compare_cost(a - b, draws[:, 2] - draws[:, 3], b),
    }


def share(flags):
    """A share with its standard error, treating markets as independent."""
    p = float(np.mean(flags))
    return {"share": p, "standard_error": float(np.sqrt(p * (1 - p) / len(flags))), "of": len(flags)}


def covered(rows, level, name, truth):
    return share([low <= truth <= high for low, high in (r[level][name] for r in rows)])


def summarise_true_model(rows):
    late = np.concatenate([r["late"] for r in rows])
    distance = np.concatenate([r["needed_against_true"] for r in rows])
    rejected = {
        model: {
            test: share([r["tests"][model][test]["rejected"] for r in rows])
            for test in ("kupiec", "independence", "joint")
        }
        for model in ("true", "too_low")
    }
    return {
        "markets": len(rows),
        "turns": len(late),
        "rejected_at_5_percent": rejected,
        "share_beaten": {m: float(np.mean([r["tests"][m]["share_beaten"] for r in rows])) for m in rejected},
        "es_ratio": {m: float(np.mean([r["tests"][m]["es_ratio"] for r in rows])) for m in rejected},
        "true_model_days_late": {
            "mean": float(late.mean()),
            "median": float(np.median(late)),
            "share_0_or_1": float(np.mean(late <= 1)),
            "share_at_60": float(np.mean(late == 60)),
        },
        "needed_level_divided_by_true_var": {
            "mean": float(distance.mean()),
            "median": float(np.median(distance)),
            "middle_80_percent": judge.quantile_range(distance, 0.8),
        },
        "passes": {
            # 5% is the stated rate. Two standard errors above it allow for the number of markets
            "tests reject the true model no more than about 5% of the time": all(
                r["share"] <= 0.05 + 2 * np.sqrt(0.05 * 0.95 / len(rows)) for r in rejected["true"].values()
            ),
            "Kupiec catches 30% too low in every market": rejected["too_low"]["kupiec"]["share"] == 1,
            "true model 0 or 1 days late in at least 70% of turns": bool(np.mean(late <= 1) >= 0.7),
            "true model under 3 days late on average": bool(late.mean() < 3),
        },
    }


def summarise_rules(rows):
    with_turns = [r for r in rows if r["turns"]]
    truth = {name: float(np.mean([r["cost"][name] for r in rows])) for name in rows[0]["cost"]}
    turns = [r["turns"] for r in rows]
    return {
        "markets": len(rows),
        "turns_per_market": {"mean": float(np.mean(turns)), "least": min(turns), "most": max(turns)},
        # With fewer than 8 turns even a perfect run gives a two-sided p of at least 2 / 2**7, above 0.01
        "markets_under_8_turns": share([n < 8 for n in turns]),
        "two_equal_models": {
            "sign_flip_p_at_most_0.01": share([r["equal"]["p"] <= 0.01 for r in with_turns]),
            "called_faster_or_slower": share([r["equal"]["verdict"] in ("faster", "slower") for r in with_turns]),
            "called_dearer_or_cheaper": share([r["equal_cost"]["verdict"] in ("dearer", "cheaper") for r in rows]),
            "99%_range_leaves_out_zero": share([r["equal_cost"]["verdict"] != "can't tell" for r in rows]),
        },
        "ewma_called_faster_than_hs": share([r["ewma"]["verdict"] == "faster" for r in with_turns]),
        "calm_cost_ranges_hold_the_truth": {
            "95%, HS": covered(rows, "range95", "HS", truth["HS"]),
            "95%, EWMA": covered(rows, "range95", "EWMA", truth["EWMA"]),
            "99%, EWMA minus HS": covered(rows, "range99", "EWMA minus HS", truth["EWMA minus HS"]),
        },
        "average_calm_cost": truth,
    }


def main():
    true_markets, rule_markets = (int(a) for a in sys.argv[1:3]) if len(sys.argv) > 2 else (120, 600)
    with ProcessPoolExecutor(4) as pool:
        rules = list(pool.map(check_rules, range(1, rule_markets + 1)))
        true = list(pool.map(check_true_model, range(1, true_markets + 1)))
    report = {
        "days_per_market": DAYS,
        "draws_per_day": DRAWS_PER_DAY,
        "true_model": summarise_true_model(true),
        "rules": summarise_rules(rules),
    }
    Path("results").mkdir(exist_ok=True)
    text = json.dumps(report, indent=1, allow_nan=False)
    Path("results/method_check.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
