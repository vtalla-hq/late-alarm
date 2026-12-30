# Walkthrough: from a shock to "11 days late"

Claude Code agents wrote this. This page is for the owner, to be able to explain it. It follows one answer, filtered historical simulation (FHS) after February 24, 2020, through every part of the project.

## 1. The market data

`scripts/download.py` fetches Treasury yields and daily stock returns and checks them against checksums. `sql/market.sql` joins them on days found in both files. `data.load` adds the option volatility: an average of past squared
returns, with recent days counting most. It uses nothing after that evening.

## 2. The book

Every evening it has the same shape: 20 each of the 2, 5 and 10-year Treasury notes, 40 of the stock index, and a sold, model-priced put on 100 of the index. `cpp/pricing.hpp`, function `pnl_full`, says what that book gains or loses if
tomorrow brings a given move in stocks, volatility and yields. It prices everything again rather than using a formula for small moves.

## 3. The forecast

FHS takes the last 1,000 days' moves. It divides each by how wild its own day was, multiplies by how wild tomorrow looks, and prices the book under all 1,000. The loss beaten by only 1% of them is its 99% VaR. Code: `scenarios` and
`run` in `src/late_alarm/models.py`.

## 4. The shock

Stocks fell on February 24, 2020 by more than three times their usual daily move over the 250 days before. Risk then stayed up: the book's usual daily profit or loss went from 0.41 to 3.38, more than 8 times as much. So this shock is a
turn. Code: `find_shocks` and `risk_ratio` in `src/late_alarm/judge.py`.

## 5. By hand

1. Over days 1 to 20 the book's usual daily profit or loss was **3.38**.
2. Over the whole sample, the multiple that is beaten on 1% of days is **2.99**.
3. So the needed level is 3.38 × 2.99 = **10.1**, and 80% of it is **8.1**.
4. (The daily forecasts in steps 4 and 5 are in `daily/forecasts.csv`, which the main command writes on your computer. They aren't in git.) FHS said 5.3 on day 1, 6.1 on day 10 and 13.2 on day 11. Day 11 is when it passed 8.1: **11 days late**.
5. Historical simulation said 1.8 on day 1 and 3.3 on day 60. It never got there, so it counts as **60**.

Then average over the ten turns: 7, 20, 60, 21, 5, 1, 2, 1, 11 and 2 give **13.0**.

## 6. What it cost

On calm days, away from shocks, FHS's VaR averaged **1.29** and historical simulation's **1.81**. 1.29 / 1.81 is 0.71, so FHS held 29% less. That is on calm days: over all days the two can't be told apart.

## 7. The second opinion

`tests/test_judge_again.py` is a second version of the judging by a different agent. `r/check.R` repeats the forecast tests and the GARCH fits in R, by an agent that never saw the Python.

## 8. Try to break it

- In `src/late_alarm/models.py`, function `run`, change `past = moves[1:t]` to `past = moves[1 : t + 1]` and run `uv run pytest tests/test_lookahead.py`. The model now sees the day it forecasts, and the test should fail.
- In `cpp/pricing.hpp`, flip a sign in `d2` and run `uv run pytest tests/test_core.py`. When we did, 249 tests failed.

Change them back with `git checkout -- src cpp`.

## What's left for you

Answer the questions in [DEFEND.md](DEFEND.md) aloud. Numbers 2, 10 and 13 on paper.
