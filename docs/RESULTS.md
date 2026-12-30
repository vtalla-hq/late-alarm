# Results

One command makes every number in the first four sections, and the data behind the page's charts:

```
python -m late_alarm
```

Run on December 29, 2026 at commit `c053589`, on an AMD Ryzen 7 5800X (8 cores), Linux in WSL2, Python 3.13.18. It took 9 min 28 s and 348 MB. Sample: 9,197 market days from January 2, 1990 to October 30, 2026,
8,196 forecast days from January 3, 1994, 3,389 of them calm. The rules, and every change to them, were pushed before this run (`HYPOTHESES.md`, last amendment at `dd16860`).
Its output is in `results/`, unedited. This is the second real run. The first was at `890e9ce` (output committed at `1d97490`). The second adds only the measures under "Worked out after the results". Everything else came out identical, daily forecasts included.

All options are **model-priced** from past market returns. Amounts are per 100 of notional.

## The models

| Model | Days late, mean (95% range) | Median | Never caught up | Days late at equal cost | Calm cost (95% range) | Losses beat it | ES ratio | Faster than HS? | Cost against HS |
|---|---|---|---|---|---|---|---|---|---|
| HS full | 60.0 (60.0 to 60.0) | 60.0 | 10 of 10 | 60.0 | 1.81 (1.54 to 2.16) | 1.4% | 1.05 | reference | reference |
| VC delta | 60.0 (60.0 to 60.0) | 60.0 | 10 of 10 | 60.0 | 1.25 (1.11 to 1.42) | 2.8% | 2.05 | can't tell | cheaper |
| EWMA full | 36.2 (20.9 to 51.1) | 41.0 | 5 of 10 | 3.2 | 0.97 (0.91 to 1.03) | 2.5% | 1.79 | can't tell | cheaper |
| GARCH full | 19.5 (7.5 to 33.9) | 11.0 | 2 of 10 | 3.1 | 1.02 (0.97 to 1.09) | 2.3% | 1.73 | faster | cheaper |
| FHS full | 13.0 (4.5 to 24.9) | 6.0 | 1 of 10 | 2.4 | 1.29 (1.20 to 1.39) | 1.2% | 1.01 | faster | cheaper |
| MC full | 60.0 (60.0 to 60.0) | 60.0 | 10 of 10 | 60.0 | 1.65 (1.44 to 1.91) | 1.8% | 1.29 | can't tell | cheaper |
| ML full | 28.0 (10.7 to 45.5) | 17.0 | 4 of 10 | 6.5 | 1.28 (1.24 to 1.33) | 1.9% | 1.80 | can't tell | cheaper |

"60" means the model didn't catch up within 60 trading days, so means that include it are too low. "Can't tell" isn't "equal". Costs are average 99% VaR on calm days.
At equal cost, each model is scaled up or down to hold what HS holds in calm times. An ES ratio of 1 is right, and above 1 means expected shortfall was too small. A correct 99% VaR is beaten on 1% of days.

**Monte Carlo's "cheaper" is a coin toss.** Its 99% range ends just below zero. A reviewer drew the range again with 40 other seeds, and only 21 said "cheaper". The other cost verdicts held with all 8 seeds tried.

Beside the headline: "full" prices the whole book again, "shortcut" uses delta and gamma, "delta" is a straight line and a formula. Shortcut versions are compared with the shortcut version of HS.

| Model | Days late, mean (95% range) | Median | Never caught up | Days late at equal cost | Calm cost (95% range) | Losses beat it | ES ratio | Faster than HS? | Cost against HS |
|---|---|---|---|---|---|---|---|---|---|
| EWMA delta | 59.2 (57.6 to 60.0) | 60.0 | 9 of 10 | 5.5 | 0.89 (0.84 to 0.95) | 3.0% | 2.16 | can't tell | cheaper |
| EWMA shortcut | 45.9 (31.1 to 60.0) | 60.0 | 7 of 10 | 5.7 | 0.96 (0.90 to 1.03) | 2.5% | 1.86 | can't tell | cheaper |
| FHS shortcut | 18.3 (6.0 to 33.1) | 8.0 | 2 of 10 | 2.6 | 1.24 (1.16 to 1.33) | 1.4% | 1.08 | faster | cheaper |
| GARCH shortcut | 24.7 (10.8 to 40.6) | 17.0 | 3 of 10 | 3.8 | 1.01 (0.95 to 1.08) | 2.4% | 1.78 | can't tell | cheaper |
| HS shortcut | 60.0 (60.0 to 60.0) | 60.0 | 10 of 10 | 60.0 | 1.71 (1.47 to 2.03) | 1.5% | 1.15 | reference | reference |
| MC shortcut | 60.0 (60.0 to 60.0) | 60.0 | 10 of 10 | 60.0 | 1.59 (1.39 to 1.83) | 1.9% | 1.38 | can't tell | can't tell |
| ML shortcut | 25.0 (7.5 to 42.6) | 2.5 | 4 of 10 | 9.9 | 1.23 (1.19 to 1.28) | 2.1% | 1.92 | can't tell | cheaper |
| VC full | 60.0 (60.0 to 60.0) | 60.0 | 10 of 10 | 60.0 | 1.45 (1.26 to 1.67) | 2.3% | 1.62 | can't tell | cheaper |
| VC shortcut | 60.0 (60.0 to 60.0) | 60.0 | 10 of 10 | 60.0 | 1.41 (1.24 to 1.62) | 2.4% | 1.67 | can't tell | cheaper |

## Every turn

Days late, by the date of the shock.

| Shock | HS | VC | EWMA | GARCH | FHS | MC | ML |
|---|---|---|---|---|---|---|---|
| 1996-07-05* | 60+ | 60+ | 60+ | 60+ | 7 | 60+ | 60+ |
| 1998-08-04* | 60+ | 60+ | 20 | 20 | 20 | 60+ | 60+ |
| 2007-07-24* | 60+ | 60+ | 60+ | 60+ | 60+ | 60+ | 3 |
| 2008-09-15* | 60+ | 60+ | 22 | 23 | 21 | 60+ | 31 |
| 2011-08-02* | 60+ | 60+ | 60+ | 8 | 5 | 60+ | 60+ |
| 2015-08-21* | 60+ | 60+ | 4 | 2 | 1 | 60+ | 1 |
| 2018-02-02* | 60+ | 60+ | 60+ | 2 | 2 | 60+ | 2 |
| 2018-10-10*† | 60+ | 60+ | 11 | 1 | 1 | 60+ | 1 |
| 2020-02-24* | 60+ | 60+ | 60+ | 14 | 11 | 60+ | 60+ |
| 2025-04-03* | 60+ | 60+ | 5 | 5 | 2 | 60+ | 2 |

\* A bigger one-day fall came within the 60 days. That is true of all ten, so models were often catching up with new falls, not only with the shock itself. † Another turn in the 250 days before.

The other 25 shocks are in `results/shocks.csv`.

## The predictions

| | Prediction, short | Result |
|---|---|---|
| H1 | EWMA, GARCH and FHS each catch up sooner than HS | **Failed.** GARCH and FHS are faster. For EWMA the rule says "can't tell": it and HS both missed the window in 5 turns, and with the 5 left the test can't reach its limit |
| H2 | Each of the three has a higher calm cost than HS (we wrote that we expected this to fail) | **Failed.** All three are cheaper |
| H3 | At equal cost FHS is still sooner than HS | **Held.** 57.6 days sooner (95% range 55.5 to 59.0), p = 0.002 |
| H4 | Delta-normal VC is beaten on more than 1% of days | **Held.** 2.8% |
| H5 | The delta-gamma shortcut changes FHS's VaR after turns by at least 5% | **Held.** It is 6.6% lower |
| H6 | ML is later than FHS | **Failed: can't tell.** 15 days later on average (95% range 6 sooner to 35 later), p = 0.25. Four turns were ties, so p couldn't go below 0.03 and the rule's limit of 0.01 was out of reach |
| H7 | The smallest-ES portfolio doesn't have a lower out-of-sample ES than the smallest-variance one | **Held.** 0.3745% against 0.3748% a day; the 95% range of the gap includes zero |

## If the rules had been different

F: faster than HS by the same rule. S: slower. No letter: can't tell, or HS itself. The number of shocks is in brackets.

| Mean days late | HS | VC | EWMA | GARCH | FHS | MC | ML |
|---|---|---|---|---|---|---|---|
| Caught up at 70% (10) | 57.8 | 60.0 | 9.3 F | 18.7 F | 5.1 F | 60.0 | 10.5 F |
| Caught up at 90% (10) | 60.0 | 60.0 | 59.2 | 28.7 | 18.5 F | 60.0 | 30.9 |
| Caught up at 100% (10) | 60.0 | 60.0 | 59.2 | 38.6 | 18.9 F | 60.0 | 31.0 |
| Turns of 1.25 times (21) | 43.7 | 54.3 | 20.2 F | 13.4 F | 6.4 F | 51.4 | 13.9 F |
| Turns of 2 times (7) | 60.0 | 60.0 | 33.0 | 10.6 | 8.9 | 60.0 | 30.9 |
| All 35 shocks (35) | 32.9 | 48.1 S | 12.6 F | 8.6 F | 4.0 F | 37.7 | 8.5 F |

- FHS is called faster in every row except turns of 2 times. There are 7 of those, too few for the test to call anything.
- **EWMA depends on the bar.** 9 days late at 70%, 36 at 80%, 59 at 90%. It reacts at once but stops short of the level.
- Leaving out one turn at a time: FHS stays faster in all 10 cases. GARCH stays faster in only 2, and in the other 8 the rule says "can't tell".

## Worked out after the results

A reviewer who had seen the results asked for these. They weren't in the plan and decide no verdict. Same command, `worked_out_later` in `results/results.json`.

| Model | Average VaR, calm days | Other days | All days | All days against HS (99% range) | Average daily change | Calm cost if beaten on 1% | Days late if beaten on 1% |
|---|---|---|---|---|---|---|---|
| HS full | 1.81 | 2.00 | 1.92 | reference | 2.0% | 2.04 | 57.9 |
| VC delta | 1.25 | 1.43 | 1.35 | -0.57 (-0.82 to -0.36) | 1.7% | 1.92 | 60.0 |
| EWMA full | 0.97 | 1.68 | 1.39 | -0.53 (-0.89 to -0.25) | 4.5% | 1.32 | 6.9 |
| GARCH full | 1.02 | 1.67 | 1.40 | -0.52 (-0.88 to -0.23) | 6.5% | 1.30 | 13.4 |
| FHS full | 1.29 | 2.15 | 1.79 | -0.13 (-0.46 to +0.15) | 6.6% | 1.37 | 7.7 |
| MC full | 1.65 | 1.81 | 1.74 | -0.18 (-0.37 to -0.01) | 1.9% | 2.10 | 60.0 |
| ML full | 1.28 | 1.64 | 1.49 | -0.43 (-0.76 to -0.17) | 13.0% | 1.57 | 10.4 |

- **The faster model isn't cheaper overall.** FHS holds 29% less than HS on calm days, but more on the rest. Over all days the gap is 0.13 less, with a 99% range from 0.46 less to 0.15 more: can't tell.
- **HS is dear in calm times mainly because it barely falls.** Its average on calm days is 91% of its average on other days. For FHS it is 60%. The memory of crises explains part: FHS holds 36% less than HS on calm days within 500 days after a turn, and
  still 21% less on the others.
- **Speed is paid for with a jumpy number.** FHS's VaR moves 6.6% on an average day, HS's 2.0%.
- **EWMA and GARCH are cheap because they are low.** Multiplied by the one number that makes losses beat each model on 1% of days, they cost about what FHS does. That number is only known in hindsight. EWMA is then as quick as FHS, so EWMA reacts
  fast enough; its level is the problem.
- **Reaching the level isn't staying there.** FHS was at 80% of the needed level on 43% of days 1 to 20, HS on none.
- Without the 60-day cap FHS took 14.5 days on average, with 75 in 2007. HS took 204 to 2,567 days in six turns, and in the other four it hadn't got there by October 2026. By then the shock was long over, so read this as "never", not as a delay.
- Over all 35 shocks HS caught up within 60 days in 17.

## Tests of the forecasts

p-values under 0.05 reject a model. Zones follow Basel's MAR32, counted over every trailing 250 days.

| Model | Kupiec p | Independence p | Joint p | Green | Amber | Red | Beaten in days 1 to 20 after turns, of 200 |
|---|---|---|---|---|---|---|---|
| HS full | under 0.001 | 0.001 | under 0.001 | 71% | 23% | 6% | 29 |
| VC delta | under 0.001 | under 0.001 | under 0.001 | 43% | 30% | 27% | 39 |
| EWMA full | under 0.001 | 0.109 | under 0.001 | 25% | 67% | 8% | 19 |
| GARCH full | under 0.001 | 0.018 | under 0.001 | 35% | 57% | 8% | 19 |
| FHS full | 0.053 | 0.043 | 0.020 | 78% | 22% | 0% | 13 |
| MC full | under 0.001 | under 0.001 | under 0.001 | 62% | 24% | 14% | 34 |
| ML full | under 0.001 | 0.114 | under 0.001 | 53% | 37% | 10% | 20 |

No model passes all three tests. FHS comes closest: its number of beaten days is acceptable, though barely (p = 0.053), but they come in clusters.

## The book's profit

Average daily size (root mean square) of each part of the book's profit, all days: index 0.63, rates 0.17, time 0.04, volatility 0.04, unexplained 0.03, against 0.64 for the whole. In days 1 to 20 after turns: unexplained 0.14 against 1.73 for the whole.
The largest unexplained amount on one day is 1.13. The split uses first and second order sensitivities, so what is left is mostly the option's bend on very large moves.

## The portfolios

8,195 days from January 4, 1994, chosen on the first trading day of each month, after assumed costs.

| Portfolio | 97.5% ES, a day | Return a year | Volatility a year | Return above cash, per unit of volatility |
|---|---|---|---|---|
| Smallest ES | 0.37% | 3.4% | 1.9% | 0.41 |
| Smallest variance | 0.37% | 3.4% | 1.8% | 0.42 |
| Equal weights | 0.83% | 5.5% | 4.5% | **0.65** |

**Equal weights win on return for the risk taken.** Smallest ES gave nothing over smallest variance. Both hold the 40% limit in 2-year notes and nearly the rest in 5-year notes and the put writer, so the limits decide most of
the answer. The put writer is model-priced, so its return says nothing about real put selling.

## Checks

| Check | Command | Result |
|---|---|---|
| Does the judging work where the truth is known? | `python scripts/check_method.py 60 300`, code at `94bec09`, 8 min 22 s | All four bars met. Kupiec rejects the true model in 3% of 60 markets and one set 30% too low in all of them. The true model is 0 or 1 days late in 81% of 902 turns, 1.95 days on average. Two equal models are called faster or slower in 0.3% of 300 markets, dearer or cheaper in 6.7% |
| How wide should the ranges be? | the same | **Wider.** The 95% range of one model's cost held the truth in 75% (HS) and 68% (EWMA) of markets, the 99% range of the difference in 89% |
| R, written from the plan alone | `r/check.R`, then `scripts/compare_r.py` | On this run: all 48 test verdicts agree, and the number of beaten days for all 16 models. Of 3,910 GARCH fits, 17 give volatilities more than 1% apart, the largest 34%. All 17 are the option volatility's between 2007 and 2010. There R's search stopped at "no pattern at all" (alpha and beta 0), while ours, which starts from more places, found a likelier answer. R never found a likelier one than ours |
| Pricing against published examples and QuantLib | `pytest tests/test_core.py` | Within the tolerances in `docs/PRICING.md`: 1e-9 for 500 options against QuantLib |
| No look-ahead | `pytest tests/test_lookahead.py` | Changing all data from a day on changes no earlier forecast. Letting a model see one day ahead makes the test fail |
| Speed of the C++ core | `python scripts/bench_pricing.py`, December 28, 2026 | 17 to 19 times plain Python on one thread, 47 to 60 times on four. About the same as well-tuned NumPy on one thread |
