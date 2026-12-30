"""All of judge() once more, written from HYPOTHESES.md by a reviewer before reading judge.py, and compared field by field."""

import itertools
import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import chi2

from late_alarm import data, judge

FIRST, N = 1001, 7000
MODELS = ["HS", "VC", "EWMA", "GARCH", "FHS", "MC", "ML"]
NAMES = [f"{m} {v}" for m in MODELS for v in ("full", "shortcut")] + ["VC delta", "EWMA delta"]


# The second version


def size(x):
    return math.sqrt(np.mean(np.asarray(x) ** 2))


def events(ret, p, bar):
    found, last = [], -999
    for t in range(250, len(ret)):
        if ret[t] < -3 * size(ret[t - 250 : t]) and t - last > 60:
            found.append(t)
            last = t
    ratio = {t: size(p[t + 1 : t + 21]) / size(p[max(1, t - 250) : t]) for t in found if t + 20 < len(ret)}
    judged = [t for t in found if t > FIRST and t + 60 <= len(ret) - 1]
    return found, judged, [t for t in judged if ratio[t] >= bar], ratio


def late(v, need, share=0.8):
    for d in range(61):
        if v[d] >= share * need:
            return d
    return 60


def flips(differences):
    total = abs(sum(differences))
    signs = itertools.product((1, -1), repeat=len(differences))
    return np.mean([abs(np.dot(s, differences)) >= total for s in signs])


def spoken(gap, clear, least, above, below):
    if not clear:
        return "can't tell"
    return "no difference that matters" if abs(gap) < least else above if gap > 0 else below


def log_likelihood(hits, days, share):
    return (hits * math.log(share) if hits else 0) + ((days - hits) * math.log(1 - share) if days > hits else 0)


def coverage(beaten):
    days, hits = len(beaten), int(sum(beaten))
    kupiec = 2 * (log_likelihood(hits, days, hits / days) - log_likelihood(hits, days, 0.01))
    counts = np.zeros((2, 2), int)
    for a, b in itertools.pairwise(beaten.astype(int)):
        counts[a, b] += 1
    after = counts[:, 1].sum()
    apart = sum(log_likelihood(c[1], c.sum(), c[1] / c.sum()) for c in counts)
    cluster = 2 * (apart - log_likelihood(after, days - 1, after / (days - 1)))
    return {
        "kupiec": chi2.sf(kupiec, 1),
        "independence": chi2.sf(cluster, 1),
        "joint": chi2.sf(kupiec + cluster, 2),
    }


# A market, stand-in forecasts of many shapes, and both answers


@pytest.fixture(scope="module")
def case():
    market = data.simulate(11, N)
    # Shocks too early or too late to be judged, two of them by a single day. They still keep the days after them out of
    # the calm ones.
    market.iloc[N - 62, 0] = 0  # a shock that would keep the last one from starting
    market.iloc[[940, FIRST, 1150, N - 60], 0] = -0.15
    market.iloc[941:961, 0] *= 4  # the first of them is a turn, and the third comes within 250 days of it
    r = 100 * market["ret"]
    profit = 0.4 * r - 0.03 * r.clip(upper=0) ** 2 + 0.02
    loss = -profit
    slow = loss.rolling(500).quantile(0.99).shift(1)
    quick = 2.6 * np.sqrt((loss**2).ewm(alpha=0.06).mean()).shift(1)
    middle = 2.4 * np.sqrt((loss**2).ewm(alpha=0.02).mean()).shift(1)
    shapes = {"HS": slow, "VC": 0.8 * slow, "EWMA": quick, "GARCH": 0.9 * quick, "FHS": 1.1 * quick}
    shapes |= {"MC": 1.2 * slow, "ML": middle}
    version = {"full": 1.0, "shortcut": 0.93, "delta": 0.85}
    # The shortcut isn't a fixed share of full repricing, so H5 changes with the turns it is worked out on
    extra = {"full": 0.0, "shortcut": 0.05, "delta": 0.0}
    var = {name: shapes[name.split()[0]] * version[name.split()[1]] + extra[name.split()[1]] for name in NAMES}
    # The 97.5% VaR and the ES aren't fixed shares of the 99% VaR, so mixing them up shows
    var975 = {name: 0.7 * v + 0.05 for name, v in var.items()}
    es = {name: 0.95 * v + 0.10 for name, v in var.items()}
    forecasts = pd.concat(
        [
            pd.DataFrame(
                {"model": n.split()[0], "valuation": n.split()[1], "var99": var[n], "var975": var975[n], "es975": es[n]}
            )[FIRST:].reset_index()
            for n in NAMES
        ],
        ignore_index=True,
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(judge, "DRAWS", 300)
        result = judge.judge(market, forecasts, profit)
        yield {
            "market": market,
            "ret": market["ret"].to_numpy(),
            "p": profit.to_numpy(),
            **{key: {n: v.to_numpy() for n, v in m.items()} for key, m in (("var", var), ("var975", var975), ("es", es))},
            "result": result,
        }


@pytest.fixture(scope="module")
def mine(case):
    p = case["p"]
    found, judged, turns, ratio = events(case["ret"], p, 1.5)
    s = np.full(N, np.nan)
    for t in range(FIRST + 10, N - 10):
        s[t] = size([p[u] for u in range(t - 10, t + 11) if u != t])
    counted = ~np.isnan(s)
    c = np.quantile(-p[counted] / s[counted], 0.99)
    calm = np.array([counted[t] and s[t] <= np.median(s[counted]) for t in range(N)])
    for t, shock in itertools.product(range(N), found):
        if 0 <= t - shock <= 60:
            calm[t] = False
    need = {t: c * size(p[t + 1 : t + 21]) for t in judged}
    return {"found": found, "judged": judged, "turns": turns, "ratio": ratio, "c": c, "calm": calm, "need": need}


def reference(name):
    return "HS shortcut" if "shortcut" in name else "HS full"


def scaled(case, mine, name):
    v, hs = case["var"][name], case["var"][reference(name)]
    return v * hs[mine["calm"]].mean() / v[mine["calm"]].mean()


def range_of_mean(values):
    """Turns drawn again with replacement: the same 300 sets of turns for every model."""
    drawn = np.random.default_rng(20261228).integers(len(values), size=(300, len(values)))
    return np.quantile([np.mean([values[i] for i in turns]) for turns in drawn], [0.025, 0.975])


def check_late_table(table, var, need, turns, share=0.8):
    for name in NAMES:
        days = [late(var[name][t:], need[t], share) for t in turns]
        row = table[name]
        assert row["each"] == days
        assert row["mean"] == pytest.approx(np.mean(days)) and row["median"] == np.median(days)
        assert row["range95"] == pytest.approx(range_of_mean(days))
        assert row["stuck"] == np.mean([max(var[name][t : t + 61]) < share * need[t] for t in turns])
        if name != reference(name):
            gaps = [d - late(var[reference(name)][t:], need[t], share) for d, t in zip(days, turns, strict=True)]
            against, p = row["against_hs"], flips(gaps)
            assert against["range95"] == pytest.approx(range_of_mean(gaps))
            assert against["p"] == pytest.approx(p)
            assert against["smallest_possible_p"] == pytest.approx(flips([abs(g) for g in gaps]))
            assert against["verdict"] == spoken(np.mean(gaps), p <= 0.01, 3, "slower", "faster")


def test_sample_and_shocks(case, mine):
    result = case["result"]
    assert 8 <= len(mine["turns"]) <= 18 and len(mine["judged"]) > len(mine["turns"])
    assert {940, FIRST, N - 60} <= set(mine["found"]) - set(mine["judged"])
    assert 1150 in mine["judged"]
    sample = result["sample"]
    assert (sample["shocks"], sample["turns"]) == (len(mine["judged"]), len(mine["turns"]))
    assert sample["calm_days"] == mine["calm"].sum()
    assert sample["yardstick_multiple"] == pytest.approx(mine["c"])
    equal = {name: scaled(case, mine, name) for name in NAMES}
    all_turns = [t for t, ratio in mine["ratio"].items() if ratio >= 1.5]
    for t, shock in zip(mine["judged"], result["shocks"], strict=True):
        assert shock["date"] == str(case["market"].index[t].date())
        assert shock["is_turn"] is (mine["ratio"][t] >= 1.5)
        assert shock["risk_ratio"] == pytest.approx(mine["ratio"][t])
        assert shock["needed_level"] == pytest.approx(mine["need"][t])
        assert shock["bigger_fall_later"] is bool(min(case["ret"][t + 1 : t + 61]) < case["ret"][t])
        assert shock["turn_in_250_days_before"] is any(0 < t - u <= 250 for u in all_turns)
        for name in NAMES:
            assert shock["days_late"][name] == late(case["var"][name][t:], mine["need"][t])
            assert shock["days_late_equal_cost"][name] == late(equal[name][t:], mine["need"][t])
            never = max(case["var"][name][t : t + 61]) < 0.8 * mine["need"][t]
            assert (name in shock["never_caught_up"]) is bool(never)


def test_days_late_in_every_version(case, mine):
    result, need, turns = case["result"], mine["need"], mine["turns"]
    equal = {name: scaled(case, mine, name) for name in NAMES}
    for var, key in ((case["var"], "late"), (equal, "late_equal_cost")):
        check_late_table({name: result["models"][name][key] for name in NAMES}, var, need, turns)
    also = result["also_reported"]
    for share in (70, 90, 100):
        check_late_table(also[f"threshold_{share}"], case["var"], need, turns, share / 100)
    for bar in (1.25, 2):
        some = events(case["ret"], case["p"], bar)[2]
        assert some != turns
        check_late_table(also[f"turns_of_{bar}"], case["var"], need, some)
    shocks = also["all_shocks"]
    assert shocks["FHS full"]["each"] == [late(case["var"]["FHS full"][t:], need[t]) for t in mine["judged"]]


def test_each_turn_left_out(case, mine):
    equal = {name: scaled(case, mine, name) for name in NAMES}
    for t, left in zip(mine["turns"], case["result"]["each_turn_left_out"], strict=True):
        others = [u for u in mine["turns"] if u != t]
        assert left["turn"] == str(case["market"].index[t].date())
        for var, key in ((case["var"], "late"), (equal, "late_equal_cost")):
            for name in ("FHS full", "HS shortcut"):
                assert left[key][name]["each"] == [late(var[name][u:], mine["need"][u]) for u in others]
        found = {name: h["found"] for name, h in left["hypotheses"].items()}
        assert found["H1"]["EWMA full"] == left["late"]["EWMA full"]["against_hs"]["verdict"]
        assert found["H3"] == left["late_equal_cost"]["FHS full"]["against_hs"] != left["late"]["FHS full"]["against_hs"]
        after = [day for u in others for day in range(u + 1, u + 21)]
        change = case["var"]["FHS shortcut"][after].sum() / case["var"]["FHS full"][after].sum() - 1
        assert found["H5"] == pytest.approx(change, rel=1e-12)
        gaps = np.subtract(left["late"]["ML full"]["each"], left["late"]["FHS full"]["each"])
        assert found["H6"]["gap"] == pytest.approx(gaps.mean())


def test_costs_tests_and_zones(case, mine):
    p, calm = case["p"], mine["calm"]
    for name in NAMES:
        row, v, v975, es = case["result"]["models"][name], case["var"][name], case["var975"][name], case["es"][name]
        beaten = -p[FIRST:] > v[FIRST:]
        assert row["cost"]["calm_cost"] == pytest.approx(v[calm].mean())
        assert row["cost"]["calm_cost_es"] == pytest.approx(es[calm].mean())
        assert row["cost"]["calm_share_beaten"] == pytest.approx(np.mean(-p[calm] > v[calm]))
        tests = row["tests"]
        assert (tests["days_beaten"], tests["share_beaten"]) == (beaten.sum(), pytest.approx(beaten.mean()))
        for test, chance in coverage(beaten).items():
            assert tests[test]["p"] == pytest.approx(chance, abs=1e-9)
            assert tests[test]["rejected"] is bool(chance < 0.05)
        windows = np.array([beaten[i - 250 : i].sum() for i in range(250, len(beaten) + 1)])
        zones = [np.mean(windows < 5), np.mean((windows > 4) & (windows < 10)), np.mean(windows > 9)]
        assert list(tests["basel"].values()) == pytest.approx(zones)
        worst = sum(-p[t] for t in range(FIRST, N) if -p[t] > v975[t])
        assert tests["es_ratio"] == pytest.approx(worst / (0.025 * sum(es[FIRST:])))
        after = [u for t in mine["turns"] for u in range(t + 1, t + 21)]
        assert row["days_beaten_after_turns"] == sum(-p[u] > v[u] for u in after)
        path = [np.mean([v[t + d] / mine["need"][t] for t in mine["turns"]]) for d in range(-5, 61)]
        assert row["share_of_needed_days_-5_to_60"] == pytest.approx(path)


def test_the_table_shows_each_number_in_its_own_column(case):
    table = judge.model_table(case["result"]).set_index("model")
    assert set(table.index[:7]) == set(judge.HEADLINE) == set(table.index[table["headline"]])
    for name, m in case["result"]["models"].items():
        tests, cost, plain, equal = m["tests"], m["cost"], m["late"], m["late_equal_cost"]
        numbers = [plain["mean"], *plain["range95"], plain["median"], plain["stuck"], equal["mean"]]
        numbers += [cost["calm_cost"], *cost["range95"]["calm_cost"], tests["share_beaten"]]
        numbers += [tests[test]["p"] for test in ("kupiec", "independence", "joint")]
        numbers += [tests["basel"][zone] for zone in ("green", "amber", "red")] + [tests["es_ratio"]]
        assert list(table.loc[name].iloc[1:18]) == numbers
        if name != reference(name):
            compared = [plain["against_hs"], equal["against_hs"], cost["calm_cost_against_hs"]]
            assert list(table.loc[name].iloc[18:]) == [c["verdict"] for c in compared]
    assert (table["speed_against_hs"] != table["speed_equal_cost"]).any()  # or a mix-up wouldn't show


def test_ranges_are_those_of_the_days_drawn(case, mine):
    """Draw the same days as judge() does, and work every measure out from scratch on them."""
    rng = np.random.default_rng(judge.SEED)
    draws = [FIRST + judge.stationary_index(rng, N - FIRST) for _ in range(300)]
    p, calm = case["p"], mine["calm"]
    measured = {}
    for name in ("HS full", "EWMA full", "FHS shortcut", "HS shortcut", "VC delta"):
        v, v975, es = case["var"][name], case["var975"][name], case["es"][name]
        measured[name] = {
            "calm_cost": np.array([v[d[calm[d]]].mean() for d in draws]),
            "calm_cost_es": np.array([es[d[calm[d]]].mean() for d in draws]),
            "share_beaten": np.array([np.mean(-p[d] > v[d]) for d in draws]),
            "es_ratio": np.array([(-p[d][-p[d] > v975[d]]).sum() / (0.025 * es[d].sum()) for d in draws]),
        }
    for name, values in measured.items():
        cost = case["result"]["models"][name]["cost"]
        for measure, x in values.items():
            assert cost["range95"][measure] == pytest.approx(np.quantile(x, [0.025, 0.975]))
        if name == reference(name):
            continue
        for measure, x in (("calm_cost", case["var"]), ("calm_cost_es", case["es"])):
            against = cost[f"{measure}_against_hs"]
            low, high = np.quantile(values[measure] - measured[reference(name)][measure], [0.005, 0.995])
            hs = x[reference(name)][calm].mean()
            gap = x[name][calm].mean() - hs
            assert against["range99"] == pytest.approx([low, high])
            assert against["verdict"] == spoken(gap, low > 0 or high < 0, 0.05 * hs, "dearer", "cheaper")


def test_hypotheses_follow_from_the_tables(case, mine):
    result = case["result"]
    models, held = result["models"], {name: h["held"] for name, h in result["hypotheses"].items()}
    fast = [models[f"{m} full"] for m in ("EWMA", "GARCH", "FHS")]
    assert held["H1"] is all(m["late"]["against_hs"]["verdict"] == "faster" for m in fast)
    assert held["H2"] is all(m["cost"]["calm_cost_against_hs"]["verdict"] == "dearer" for m in fast)
    assert held["H3"] is (fast[2]["late_equal_cost"]["against_hs"]["verdict"] == "faster")
    after = [u for t in mine["turns"] for u in range(t + 1, t + 21)]
    change = case["var"]["FHS shortcut"][after].sum() / case["var"]["FHS full"][after].sum() - 1
    assert result["hypotheses"]["H5"]["found"] == pytest.approx(change)
    for found, v in ((result["hypotheses"]["H6"]["found"], "full"), (result["also_reported"]["ml_against_fhs_shortcut"], "shortcut")):
        gaps = np.subtract(models[f"ML {v}"]["late"]["each"], models[f"FHS {v}"]["late"]["each"])
        assert found["gap"] == pytest.approx(gaps.mean()) and found["p"] == pytest.approx(flips(gaps))


def test_h1_to_h3_need_every_fast_model():
    """Each comes out both ways, and one model out of step is enough to fail H1 or H2."""
    fast = ["EWMA full", "GARCH full", "FHS full"]
    tests = {"VC delta": {"share_beaten": 0.03, "kupiec": {"rejected": True, "p": 0.0}}}

    def held(speed, price, equal):
        late = {n: {"against_hs": {"verdict": v}} for n, v in zip(fast, speed, strict=True)}
        cost = {n: {"calm_cost_against_hs": {"verdict": v}} for n, v in zip(fast, price, strict=True)}
        late_equal = {"FHS full": {"against_hs": {"verdict": equal}}}
        found = judge.check_hypotheses(late, late_equal, cost, tests, {"verdict": "slower"}, 0.1)
        return tuple(found[h]["held"] for h in ("H1", "H2", "H3"))

    assert held(["faster"] * 3, ["dearer"] * 3, "faster") == (True, True, True)
    assert held(["faster", "faster", "can't tell"], ["dearer", "cheaper", "dearer"], "faster") == (False, False, True)
    assert held(["faster"] * 3, ["dearer"] * 3, "can't tell") == (True, True, False)


def test_a_path_over_fewer_than_five_turns_is_left_out():
    var, need = np.ones(500), {t: 2.0 for t in (100, 150, 200, 250, 300)}
    assert judge.path_to_needed(var, list(need), need) == [0.5] * 66
    assert judge.path_to_needed(var, list(need)[:4], need) == []


def test_no_calm_days_is_refused():
    with pytest.raises(ValueError, match="no calm days"):
        judge.calm_days(np.ones(50), [0])
    top = np.zeros((2000, 1))
    top[5] = 1  # one calm day in 2,000 is missing from many draws
    with pytest.raises(ValueError, match="no calm days"):
        judge.bootstrap_ratios(top, top)
