"""Compare the GARCH fits and the coverage tests that r/check.R worked out on its own with ours.

    python scripts/compare_r.py <daily folder> <results.json> <R's output folder> <file to write>
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from late_alarm import models

daily, results, from_r, out = map(Path, sys.argv[1:])
market = pd.read_csv(daily / "market.csv", index_col="date", parse_dates=True)
r_garch = pd.read_csv(from_r / "r_garch.csv", parse_dates=["date"])
r_tests = pd.read_csv(from_r / "r_tests.csv")
moves = models.factor_moves(market)
names = ["index", "vol", *market.loc[:, "y3m":"y10"].columns]

rows = []
for day, theirs in r_garch.groupby("date"):
    t = market.index.get_loc(day)
    if (t - models.FIRST) % models.REFIT:
        raise ValueError(f"{day.date()} isn't one of our refit days")
    window = moves[t - models.LONG : t]
    ours = [models.fit_garch(column) for column in window.T]
    vols = models.garch_vols(window, ours)[-1]
    theirs = theirs.set_index("factor").loc[names]
    long_run = np.mean(window**2, axis=0)
    for k, (alpha, beta) in enumerate(ours):
        if long_run[k] == 0:  # a yield that never moved: there is no likelihood
            continue
        squares = window[:, k] ** 2 / long_run[k]
        variance = models.garch_variance(squares, alpha, beta)[:-1]
        likelihood = -0.5 * (np.log(2 * np.pi * long_run[k]) + np.mean(np.log(variance) + squares / variance))
        r = theirs.iloc[k]
        rows.append((vols[k] / r["vol_forecast"] - 1, likelihood - r["avg_ll"], alpha - r["alpha"], beta - r["beta"]))
vol_gap, likelihood_gap, alpha_gap, beta_gap = np.array(rows).T

tests = {name: m["tests"] for name, m in json.loads(results.read_text())["models"].items()}
r_tests.index = r_tests["model"] + " " + r_tests["valuation"]
if set(r_tests.index) != set(tests):
    raise ValueError("R and Python tested different models")
columns = {"kupiec": "kupiec_p", "independence": "ind_p", "joint": "cc_p"}
report = {
    "garch": {
        "fits": len(rows),
        "expected_fits": len(range(models.FIRST, len(market), models.REFIT)) * len(names),
        "largest_volatility_gap_percent": 100 * np.abs(vol_gap).max(),
        "fits_with_volatility_over_1_percent_apart": int(np.sum(np.abs(vol_gap) > 0.01)),
        "largest_likelihood_lead_of_ours": likelihood_gap.max(),
        "largest_likelihood_lead_of_r": -likelihood_gap.min(),
        "largest_alpha_gap": np.abs(alpha_gap).max(),
        "largest_beta_gap": np.abs(beta_gap).max(),
    },
    "tests": {
        "models": len(tests),
        "days_beaten_that_differ": sum(tests[n]["days_beaten"] != r_tests.loc[n, "beaten"] for n in tests),
        "verdicts": 3 * len(tests),
        "verdicts_that_differ": sum(
            tests[n][test]["rejected"] != (r_tests.loc[n, column] < 0.05) for n in tests for test, column in columns.items()
        ),
        "largest_p_gap": max(abs(tests[n][test]["p"] - r_tests.loc[n, c]) for n in tests for test, c in columns.items()),
        "largest_zone_gap": max(abs(tests[n]["basel"][z] - r_tests.loc[n, f"basel_{z}"]) for n in tests for z in ("green", "amber", "red")),
        "largest_es_ratio_gap": max(abs(tests[n]["es_ratio"] - r_tests.loc[n, "es_ratio"]) for n in tests),
    },
}
text = json.dumps(report, indent=1, default=lambda x: x.item())
out.write_text(text + "\n", encoding="utf-8", newline="\n")
print(text)
