# Late Alarm

After a market shock, how many trading days late is each risk model, and what does a faster one cost in calm times?

**The slow model never got there. The faster one held less on calm days, but its number jumps about.** In the ten shocks since 1994 where risk stayed high, plain historical simulation never reached 80% of the level the next
20 days needed, not even within 60 trading days. Filtered historical simulation, which rescales past moves to today's volatility, got there after 13 days on average (95% range 4 to 25) and held 29% less on calm days.
The price is a restless estimate: it moves 6.6% on an average day, against 2.0%. Ten shocks is thin evidence, and this is one made-up book.

**See it:** https://late-alarm-pearl.vercel.app

## Results

The book holds Treasury notes, a stock index and short index puts. The puts are model-priced, not real option prices. Days late counts from the shock until a model's 99% value at risk reaches 80% of the level that the next 20
days turned out to need. It stops at 60, which means "not within 60 days".

| Model | Days late, average (95% range) | Never caught up | Held in calm times, per 100 | Losses beat it (1% is right) |
|---|---|---|---|---|
| Historical simulation, last 500 days | 60+ | 10 of 10 | 1.81 | 1.4% |
| Variance-covariance, the textbook formula | 60+ | 10 of 10 | 1.25 | 2.8% |
| Monte Carlo | 60+ | 10 of 10 | 1.65 | 1.8% |
| EWMA | 36 (21 to 51) | 5 of 10 | 0.97 | 2.5% |
| Machine learning (boosted trees) | 28 (11 to 46) | 4 of 10 | 1.28 | 1.9% |
| GARCH | 20 (8 to 34) | 2 of 10 | 1.02 | 2.3% |
| Filtered historical simulation | **13 (4 to 25)** | 1 of 10 | 1.29 | 1.2% |

- By the rule we fixed beforehand, filtered historical simulation and GARCH are faster than plain historical simulation. For EWMA and machine learning the answer is "can't tell".
- On calm days every other model held less than plain historical simulation, because its estimate barely falls when markets calm down. For Monte Carlo the gap is too small to be sure.
- That is about calm days. Over all days, filtered and plain historical simulation can't be told apart (1.79 against 1.92), because the filtered one holds more when markets are rough.
- EWMA, GARCH and machine learning look cheap mostly because they are too low: losses beat them about twice as often as they should. Scaled up until losses beat each on 1% of days, EWMA and GARCH cost about the same as filtered historical simulation.
- The ten are shocks where risk stayed high. Over all 35 shocks, plain historical simulation caught up in 17.
- We wrote down seven predictions before the run. Four held and three failed.

Every number, with command, machine and date: [docs/RESULTS.md](docs/RESULTS.md).

## How it works

```
Treasury yields, US stock returns --> SQL checks --> one book, rolled every evening
                                                              |
                         C++ prices it under up to 50,000 imagined tomorrows
                                                              |
          7 risk models, each using only the evening before --> judged by rules fixed in advance
                                                              |
                                            R repeats the tests and the GARCH fits
```

1. The [rules](HYPOTHESES.md) were pushed before any model ran on real data: the models, what counts as a shock, "caught up", the cost, and what counts as no difference. Later changes are listed there, with dates and reasons.
2. A shock is a day when stocks fall more than three times their usual daily move. There were 35. The ten where risk then stayed up are the ones counted here.
3. The judging was tried on made-up markets where the true risk is known. It passes the true model and catches one set 30% too low.
4. An agent that hadn't seen the Python wrote the check in R from the rules. All 48 test verdicts agree.

## Run it

Needs git, [uv](https://docs.astral.sh/uv/) and a C++20 compiler, on Linux or WSL. In a clone of this repo, this runs the tests:

```
uv run pytest
```

To rebuild every table and the page's data, about 10 minutes on 8 cores:

```
uv run python scripts/download.py
uv run python -m late_alarm
```

The first command fetches the data from the US Treasury and the Kenneth French library and checks it against checksums. No market data is in git: the library's terms don't let us pass it on.

## Limits

- **Ten shocks.** The average moves a lot with each one. Leaving out any one of them, filtered historical simulation is still called faster. GARCH is in only 2 of the 10 cases.
- **The ranges are too narrow.** In made-up markets our 95% range for a model's cost held the truth only 68% to 75% of the time.
- **The bar matters.** At 70% of the needed level EWMA is 9 days late, at 80% it is 36, and at 90% it is 59.
- The options are priced from past stock returns. That hides the extra that real sellers are paid, the higher price of low strikes, and any warning from the options market. We wanted to use VIX, but its [terms](docs/DATA_TERMS.md) don't allow it.
- One book, one country, no trading or funding costs. "Held" means the size of the model's estimate, not a bank's actual capital.
- Counting stops at 60 days, so averages that include a miss are too low. "Caught up" is the first day at the level. Filtered historical simulation stood high enough on only 43% of days 1 to 20.
- The jumpiness, the all-days cost, the scaled costs and that 43% were worked out after we had seen the results. They decide no verdict.
- No model passes all three forecast tests. Filtered historical simulation comes closest, but its bad days still come in clusters.
- The portfolio part found nothing for the clever method: equal weights had the best return for the risk taken.
- We knew the famous crises when we wrote the rules.

Not investment advice.

## How this was made

Claude Code agents did most of the work: the C++ and Python, the tests, the page and these documents. The owner chose the question and directed them. Agents that hadn't seen the work attacked the rules before they were
fixed, rebuilt the judging and the pricing on their own, and broke the code on purpose to see whether the tests noticed. That found real mistakes, such as GARCH fits that stopped at the wrong answer. All of that was fixed before the
run on real data.

Standard tests for risk models exist in many packages, and others have studied how slow and costly such models are: [prior art](docs/PRIOR_ART.md).

## More

[Questions and answers](docs/DEFEND.md), a [walkthrough](docs/OWNER_TASK.md), the [pricing core](docs/PRICING.md), [how the parts fit](docs/CONTRACT.md), [data terms](docs/DATA_TERMS.md), the [check in R](r/README.md) and the
[progress log](docs/PROGRESS.md).

Built with C++20, Python, SQL (DuckDB), R, CVXPY and scikit-learn.
