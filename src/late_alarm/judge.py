"""Judge the risk models: days late after a shock against cost in calm times. HYPOTHESES.md defines every measure.

Arrays have one entry per market day, and `t` is a position in them. Forecasts are NaN before the first forecast day.
A model is named with its valuation, for example "FHS full" or "VC delta".
"""

import numpy as np
import pandas as pd
from scipy.special import xlogy
from scipy.stats import chi2
from threadpoolctl import threadpool_limits

from late_alarm import later

SEED = 20261228
DRAWS = 10_000
HEADLINE = ["HS full", "VC delta", "EWMA full", "GARCH full", "FHS full", "MC full", "ML full"]


def rms(x):
    return np.sqrt(np.mean(np.square(x)))


# Shocks and turns


def find_shocks(ret):
    """Days with a return below -3 times the RMS of the 250 days before. Days 1 to 60 after a shock belong to it."""
    shocks = []
    for t in range(250, len(ret)):
        belongs_to_last = shocks and t - shocks[-1] <= 60
        if not belongs_to_last and ret[t] < -3 * rms(ret[t - 250 : t]):
            shocks.append(t)
    return shocks


def risk_ratio(profit, t):
    """How much bigger the book's daily profits and losses are in the 20 days after a shock than in the 250 before."""
    if t + 20 >= len(profit):
        return np.nan
    return rms(profit[t + 1 : t + 21]) / rms(profit[t - 250 : t])


def has_bigger_fall_later(ret, t):
    return bool(ret[t + 1 : t + 61].min() < ret[t])


def has_recent_turn(turns, t):
    return any(t - 250 <= turn < t for turn in turns)


# The yardstick


def yardstick(profit, first):
    """s(t): RMS profit over the 10 days before and the 10 after t, without t. NaN without 10 forecast days each side."""
    s = np.full(len(profit), np.nan)
    for t in range(first + 10, len(profit) - 10):
        s[t] = rms(np.concatenate([profit[t - 10 : t], profit[t + 1 : t + 11]]))
    return s


def yardstick_multiple(profit, s):
    """c: losses beat c times s(t) on 1% of days."""
    return float(np.nanquantile(-profit / s, 0.99))


def needed_level(profit, c, t):
    return c * rms(profit[t + 1 : t + 21])


# Days late


def days_late(var, needed, t, threshold=0.8):
    """First day (0 to 60) with VaR at the threshold, and whether it never got there, which counts as 60."""
    enough = var[t : t + 61] >= threshold * needed
    return (int(np.argmax(enough)), False) if enough.any() else (60, True)


def mean_range(values, level=0.95):
    """Range of the mean when turns are drawn again with replacement. The fixed seed keeps models paired."""
    drawn = np.random.default_rng(SEED).integers(len(values), size=(DRAWS, len(values)))
    return quantile_range(values[drawn].mean(axis=1), level)


def quantile_range(draws, level):
    return [float(q) for q in np.quantile(draws, [(1 - level) / 2, (1 + level) / 2])]


def sign_flip_p(differences):
    """Two-sided p-value: the share of all sign patterns whose total is at least as far from zero as the real one.

    Differences are whole days, so the chance of every total can be built up one turn at a time. chance[i] belongs to
    the total i - reach. For example, one turn with a difference of 2 gives totals -2 and 2, half each.
    """
    chance, reach = np.ones(1), 0
    for size in np.abs(differences).astype(int):
        chance = (np.pad(chance, (0, 2 * size)) + np.pad(chance, (2 * size, 0))) / 2
        reach += size
    totals = np.arange(-reach, reach + 1)
    return float(chance[np.abs(totals) >= abs(differences.sum())].sum())


def verdict(gap, is_clear, smallest_that_matters, above, below):
    if not is_clear:
        return "can't tell"
    if abs(gap) < smallest_that_matters:
        return "no difference that matters"
    return above if gap > 0 else below


def compare_late(late, reference):
    differences = late - reference
    gap = float(differences.mean())
    p = sign_flip_p(differences)
    return {
        "gap": gap,
        "range95": mean_range(differences),
        "p": p,
        "smallest_possible_p": sign_flip_p(np.abs(differences)),  # if every turn had pointed the same way
        "verdict": verdict(gap, p <= 0.01, 3, "slower", "faster"),
    }


def reference_of(name):
    """HS is the reference. Shortcut versions are compared with the shortcut version of HS."""
    return "HS shortcut" if name.endswith("shortcut") else "HS full"


def late_table(var, events, needed, threshold=0.8):
    """Days late of every model over some shocks, each against its reference."""
    if not events:
        return {}
    days, stuck = {}, {}
    for name, forecast in var.items():
        results = [days_late(forecast, needed[t], t, threshold) for t in events]
        days[name] = np.array([d for d, _ in results])
        stuck[name] = float(np.mean([never for _, never in results]))
    table = {}
    for name, late in days.items():
        table[name] = {
            "mean": float(late.mean()),
            "median": float(np.median(late)),
            "range95": mean_range(late),
            "stuck": stuck[name],
            "each": late.tolist(),
        }
        if name != reference_of(name):
            table[name]["against_hs"] = compare_late(late, days[reference_of(name)])
    return table


def path_to_needed(var, events, needed):
    """Average over turns of VaR divided by the needed level, for days -5 to 60.

    With fewer than 5 turns the average could give away the daily moves of one crisis, so it is left out.
    """
    if len(events) < 5:
        return []
    return np.nanmean([var[t - 5 : t + 61] / needed[t] for t in events], axis=0).tolist()


# Cost


def calm_days(s, shocks):
    """Days with s(t) at or below its median that aren't within days 0 to 60 of any shock."""
    calm = s <= np.nanmedian(s)
    for t in shocks:
        calm[t : t + 61] = False
    if not calm.any():
        raise ValueError("this market has no calm days")
    return calm


def stationary_index(rng, n, mean_block=250):
    """Days of one bootstrap draw: blocks of random length that start anywhere and wrap around the end."""
    starts = rng.integers(n, size=n)
    is_new_block = rng.random(n) < 1 / mean_block
    is_new_block[0] = True
    position = np.arange(n)
    block_began = np.maximum.accumulate(np.where(is_new_block, position, 0))
    return (starts[block_began] + position - block_began) % n


def bootstrap_ratios(top, bottom):
    """Draws of sum(top) / sum(bottom), column by column, over whole blocks of days. All columns share the days."""
    rng = np.random.default_rng(SEED)
    n = len(top)
    draws = np.empty((DRAWS, top.shape[1]))
    for i in range(DRAWS):
        times_drawn = np.bincount(stationary_index(rng, n), minlength=n).astype(float)
        with np.errstate(invalid="ignore", divide="ignore"):
            draws[i] = (times_drawn @ top) / (times_drawn @ bottom)
    if not np.isfinite(draws).all():
        raise ValueError("a draw had no calm days, so the ranges can't be trusted")
    return draws


def compare_cost(gap, gap_draws, reference_cost):
    range99 = quantile_range(gap_draws, 0.99)
    is_clear = range99[0] > 0 or range99[1] < 0
    return {
        "gap": float(gap),
        "gap_share": float(gap / reference_cost),
        "range99": range99,
        "verdict": verdict(gap, is_clear, 0.05 * reference_cost, "dearer", "cheaper"),
    }


# Tests of the forecasts


def kupiec(beaten, rate=0.01):
    """Is the share of beaten days right? Returns the likelihood ratio and its p-value."""
    n, x = len(beaten), int(beaten.sum())
    expected = xlogy(n - x, 1 - rate) + xlogy(x, rate)
    seen = xlogy(n - x, 1 - x / n) + xlogy(x, x / n)
    ratio = max(0.0, 2 * (seen - expected))
    return ratio, float(chi2.sf(ratio, 1))


def christoffersen(beaten):
    """Is a beaten day as likely after a beaten day as after any other? Returns the likelihood ratio and its p-value.

    With no beaten days there is nothing to test: ratio 0 and p-value 1.
    """
    before, after = beaten[:-1], beaten[1:]
    seen = 0.0
    for state in (before, ~before):
        hits, days = (after & state).sum(), state.sum()
        if days:
            seen += xlogy(hits, hits / days) + xlogy(days - hits, 1 - hits / days)
    share = after.mean()
    same = xlogy(after.sum(), share) + xlogy((~after).sum(), 1 - share)
    ratio = max(0.0, 2 * float(seen - same))
    return ratio, float(chi2.sf(ratio, 1))


def joint_test(beaten, rate=0.01):
    """Kupiec and Christoffersen together: the two ratios add up, with 2 degrees of freedom."""
    ratio = kupiec(beaten, rate)[0] + christoffersen(beaten)[0]
    return ratio, float(chi2.sf(ratio, 2))


def basel_zones(beaten):
    """Share of trailing 250-day windows in each zone of MAR32: green to 4 beaten days, amber 5 to 9, red from 10."""
    counts = np.convolve(beaten, np.ones(250, dtype=int), mode="valid")
    return {
        "green": float(np.mean(counts <= 4)),
        "amber": float(np.mean((counts >= 5) & (counts <= 9))),
        "red": float(np.mean(counts >= 10)),
    }


def es_ratio(loss, var975, es975):
    """Total loss on days that beat the 97.5% VaR, divided by 2.5% of all ES forecasts. Above 1, ES is too small."""
    return float(loss[loss > var975].sum() / (0.025 * es975.sum()))


# Putting it together


def line_up(market, forecasts, profit):
    """Forecasts and profit on the market's days, as {name: array} per measure. Refuses gaps, which would shift days."""
    named = forecasts.assign(name=forecasts["model"] + " " + forecasts["valuation"])
    wide = named.pivot(index="date", columns="name", values=["var99", "var975", "es975"])
    first = len(market) - len(wide)
    if first < 1 or not wide.index.equals(market.index[first:]):
        raise ValueError("forecasts must cover every market day from the first forecast to the last")
    if not np.isfinite(wide.to_numpy()).all():
        raise ValueError("a forecast is missing or not finite")
    profit = profit.reindex(market.index).to_numpy()
    if not np.isfinite(profit[1:]).all():
        raise ValueError("profit is missing on a market day after the first")
    wide = wide.reindex(market.index)
    measures = [{name: wide[m][name].to_numpy() for name in wide[m]} for m in ("var99", "var975", "es975")]
    return first, profit, *measures


def forecast_tests(loss, var99, var975, es975):
    beaten = loss > var99
    tests = {"kupiec": kupiec(beaten), "independence": christoffersen(beaten), "joint": joint_test(beaten)}
    return {
        "days_beaten": int(beaten.sum()),
        "share_beaten": float(beaten.mean()),
        **{name: {"ratio": ratio, "p": p, "rejected": p < 0.05} for name, (ratio, p) in tests.items()},
        "basel": basel_zones(beaten),
        "es_ratio": es_ratio(loss, var975, es975),
    }


def cost_table(loss, calm, var99, var975, es975):
    """Calm cost, share of beaten days and ES ratio of every model, with ranges from one shared bootstrap."""
    names = list(var99)
    var, tail_var, es = (np.column_stack([m[name] for name in names]) for m in (var99, var975, es975))
    is_calm = np.repeat(calm[:, None], len(names), axis=1).astype(float)
    in_tail = loss[:, None] > tail_var
    pairs = {
        "calm_cost": (var * is_calm, is_calm),
        "calm_cost_es": (es * is_calm, is_calm),
        "share_beaten": (loss[:, None] > var, np.ones_like(var)),
        "es_ratio": (loss[:, None] * in_tail, 0.025 * es),
    }
    all_draws = bootstrap_ratios(*(np.hstack([pair[side] for pair in pairs.values()]).astype(float) for side in (0, 1)))
    draws = dict(zip(pairs, np.split(all_draws, len(pairs), axis=1), strict=True))

    cost = dict(zip(names, var[calm].mean(axis=0), strict=True))
    cost_es = dict(zip(names, es[calm].mean(axis=0), strict=True))
    table = {}
    for i, name in enumerate(names):
        table[name] = {
            "calm_cost": float(cost[name]),
            "calm_cost_es": float(cost_es[name]),
            "calm_share_beaten": float(np.mean(loss[calm] > var[calm, i])),
            "range95": {measure: quantile_range(d[:, i], 0.95) for measure, d in draws.items()},
        }
        reference = reference_of(name)
        if name != reference:
            j = names.index(reference)
            for measure, costs in (("calm_cost", cost), ("calm_cost_es", cost_es)):
                gap_draws = draws[measure][:, i] - draws[measure][:, j]
                table[name][f"{measure}_against_hs"] = compare_cost(
                    costs[name] - costs[reference], gap_draws, costs[reference]
                )
    return table


def shortcut_change(full, shortcut, turns):
    """How far the shortcut moves VaR over days 1 to 20 after turns, as a share of full repricing."""
    days = np.concatenate([np.arange(t + 1, t + 21) for t in turns])
    return float(shortcut[days].sum() / full[days].sum() - 1)


def check_hypotheses(late, late_equal_cost, cost, tests, ml_against_fhs, shortcut_effect):
    """H1 to H6. H7 belongs to the portfolio choice."""
    fast = ["EWMA full", "GARCH full", "FHS full"]
    speed = {name: late[name]["against_hs"]["verdict"] for name in fast}
    price = {name: cost[name]["calm_cost_against_hs"]["verdict"] for name in fast}
    fhs = late_equal_cost["FHS full"]["against_hs"]
    vc = tests["VC delta"]
    return {
        "H1": {"held": all(v == "faster" for v in speed.values()), "found": speed},
        "H2": {"held": all(v == "dearer" for v in price.values()), "found": price},
        "H3": {"held": fhs["verdict"] == "faster", "found": fhs},
        "H4": {
            "held": vc["kupiec"]["rejected"] and vc["share_beaten"] > 0.01,
            "found": {"share_beaten": vc["share_beaten"], "kupiec_p": vc["kupiec"]["p"]},
        },
        "H5": {"held": abs(shortcut_effect) >= 0.05, "found": shortcut_effect},
        "H6": {"held": ml_against_fhs["verdict"] == "slower", "found": ml_against_fhs},
    }


# One BLAS thread, as in models.run
@threadpool_limits.wrap(limits=1)
def judge(market, forecasts, profit):
    """Every measure in HYPOTHESES.md except the portfolio choice, as one dictionary of summary statistics."""
    first, profit, var99, var975, es975 = line_up(market, forecasts, profit)
    ret = market["ret"].to_numpy()

    shocks = find_shocks(ret)
    ratio = {t: risk_ratio(profit, t) for t in shocks}
    counted = [t for t in shocks if first < t and t + 60 < len(ret)]

    def turns_at(size):
        return [t for t in counted if ratio[t] >= size]

    turns = turns_at(1.5)
    if not turns:
        raise ValueError("this market has no turns, so there is nothing to judge")
    s = yardstick(profit, first)
    c = yardstick_multiple(profit, s)
    needed = {t: needed_level(profit, c, t) for t in counted}
    calm = calm_days(s, shocks)

    # From here on, tests and costs use forecast days only
    loss = -profit[first:]
    on_forecast_days = [{name: x[first:] for name, x in measure.items()} for measure in (var99, var975, es975)]
    tests = {name: forecast_tests(loss, *(m[name] for m in on_forecast_days)) for name in var99}
    cost = cost_table(loss, calm[first:], *on_forecast_days)

    scale = {name: cost[reference_of(name)]["calm_cost"] / cost[name]["calm_cost"] for name in var99}
    var_equal_cost = {name: var99[name] * scale[name] for name in var99}
    late = late_table(var99, turns, needed)
    late_equal_cost = late_table(var_equal_cost, turns, needed)
    late_all_shocks = late_table(var99, counted, needed)
    late_all_shocks_equal_cost = late_table(var_equal_cost, counted, needed)

    def ml_against_fhs(table, valuation="full"):
        return compare_late(*(np.array(table[f"{model} {valuation}"]["each"]) for model in ("ML", "FHS")))

    def h1_to_h6(late, late_equal_cost, turns):
        change = shortcut_change(var99["FHS full"], var99["FHS shortcut"], turns)
        return check_hypotheses(late, late_equal_cost, cost, tests, ml_against_fhs(late), change)

    left_out = []
    for t in turns if len(turns) > 1 else []:
        others = [turn for turn in turns if turn != t]
        tables = [late_table(var, others, needed) for var in (var99, var_equal_cost)]
        left_out.append(
            {
                "turn": str(market.index[t].date()),
                "late": tables[0],
                "late_equal_cost": tables[1],
                "hypotheses": h1_to_h6(*tables, others),
            }
        )

    after_turns = np.concatenate([np.arange(t + 1, t + 21) for t in turns])
    all_turns = [t for t in shocks if ratio[t] >= 1.5]
    return {
        "sample": {
            "market_days": len(ret),
            "forecast_days": len(loss),
            "first_forecast": str(market.index[first].date()),
            "data_end": str(market.index[-1].date()),
            "shocks": len(counted),
            "turns": len(turns),
            "calm_days": int(calm.sum()),
            "yardstick_multiple": c,
        },
        "headline_models": HEADLINE,
        "hypotheses": h1_to_h6(late, late_equal_cost, turns),
        "models": {
            name: {
                "late": late[name],
                "late_equal_cost": late_equal_cost[name],
                "equal_cost_scale": float(scale[name]),
                "cost": cost[name],
                "tests": tests[name],
                "days_beaten_after_turns": int(np.sum(-profit[after_turns] > var99[name][after_turns])),
                "days_after_turns": len(after_turns),
                "share_of_needed_days_-5_to_60": path_to_needed(var99[name], turns, needed),
            }
            for name in var99
        },
        "shocks": [
            {
                "date": str(market.index[t].date()),
                "is_turn": bool(ratio[t] >= 1.5),
                "risk_ratio": float(ratio[t]),
                "bigger_fall_later": has_bigger_fall_later(ret, t),
                "turn_in_250_days_before": has_recent_turn(all_turns, t),
                "needed_level": float(needed[t]),
                "days_late": {name: late_all_shocks[name]["each"][i] for name in var99},
                "days_late_equal_cost": {name: late_all_shocks_equal_cost[name]["each"][i] for name in var99},
                "never_caught_up": [name for name in var99 if days_late(var99[name], needed[t], t)[1]],
            }
            for i, t in enumerate(counted)
        ],
        "each_turn_left_out": left_out,
        "also_reported": {
            "threshold_70": late_table(var99, turns, needed, 0.7),
            "threshold_90": late_table(var99, turns, needed, 0.9),
            "threshold_100": late_table(var99, turns, needed, 1.0),
            "turns_of_1.25": late_table(var99, turns_at(1.25), needed),
            "turns_of_2": late_table(var99, turns_at(2), needed),
            "all_shocks": late_all_shocks,
            "ml_against_fhs_shortcut": ml_against_fhs(late, "shortcut"),
        },
        "worked_out_later": later.measure(var99, profit, first, calm, turns, needed),
    }


def model_table(results):
    """One readable row per model, headline versions first."""
    rows = []
    for name, m in results["models"].items():
        rows.append(
            {
                "model": name,
                "headline": name in HEADLINE,
                "days_late": m["late"]["mean"],
                "days_late_low": m["late"]["range95"][0],
                "days_late_high": m["late"]["range95"][1],
                "days_late_median": m["late"]["median"],
                "never_caught_up": m["late"]["stuck"],
                "days_late_equal_cost": m["late_equal_cost"]["mean"],
                "calm_cost": m["cost"]["calm_cost"],
                "calm_cost_low": m["cost"]["range95"]["calm_cost"][0],
                "calm_cost_high": m["cost"]["range95"]["calm_cost"][1],
                "share_beaten": m["tests"]["share_beaten"],
                "kupiec_p": m["tests"]["kupiec"]["p"],
                "independence_p": m["tests"]["independence"]["p"],
                "joint_p": m["tests"]["joint"]["p"],
                "green": m["tests"]["basel"]["green"],
                "amber": m["tests"]["basel"]["amber"],
                "red": m["tests"]["basel"]["red"],
                "es_ratio": m["tests"]["es_ratio"],
                "speed_against_hs": m["late"].get("against_hs", {}).get("verdict", "reference"),
                "speed_equal_cost": m["late_equal_cost"].get("against_hs", {}).get("verdict", "reference"),
                "cost_against_hs": m["cost"].get("calm_cost_against_hs", {}).get("verdict", "reference"),
            }
        )
    return pd.DataFrame(rows).sort_values("headline", ascending=False, kind="stable")
