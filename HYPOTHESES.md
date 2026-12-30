# Hypotheses and rules, fixed before the results

Written December 28, 2026, before any risk model, profit or loss, or shock rule was run on real market data.
After this file is pushed, every change goes under "Amendments" at the end, with a date and a reason.

**What we already knew.** This isn't blind. We know the famous crises (1998, 2001, 2008, 2011, 2018, 2020, 2025) and the
published view that plain historical simulation reacts slowly. The numbers below were chosen from convention and simulated
markets, not from trying them on the data. A reviewer attacked a draft with simulated markets before this was committed, and its fixes are included.

## The question

After a shock, how many trading days pass before a risk model's estimate reaches the level the market then needed? And how
much capital does each model hold in calm times?

## Data

- US Treasury daily par yields at 3 months, 6 months, 1, 2, 3, 5, 7 and 10 years.
- US stock market daily return from the Kenneth French library (market excess return plus the risk-free rate, dividends included).
- **Not VIX.** The plan was to price options with it, but Cboe's terms don't allow storing it or publishing work derived from it without a signed licence, and
  FRED's copy has the same problem (`docs/DATA_TERMS.md`). So the volatility of every option is worked out from past market returns: the **option volatility**
  is the square root of 252 times an average of squared daily returns whose weights fall by 0.97 a day (the RiskMetrics setting for a one-month
  horizon), started from the average of 1989. It uses returns up to that evening only.

The options are therefore **model-priced**: no real option prices are used. That hides the extra that sellers are paid above realised volatility, the higher price of
low strikes (skew), and any warning the option market gives before a fall. It also makes volatility rise as much after a jump up as after a fall.

Only days found in both files are kept. When a day is dropped, returns are compounded over it, and the merged move counts as one day everywhere. The option volatility is
worked out before any day is dropped. The sample starts on the first
shared day of 1990 and ends on October 30, 2026, the last trading day the French file covers today.

## The book

All amounts are per 100 of notional. Every evening the book is rolled back to the same shape:

| Holding | Size |
|---|---|
| Treasury notes of 2, 5 and 10 years, bought at par | +20 each |
| Stock index | +40 |
| Put options on the index, 30 calendar days, strike one 30-day standard deviation below the index: `S × exp(-v × sqrt(30/365))` | short, on 100 of index |

Day `t`'s profit is the change in value of the book set on evening `t-1`, with nothing traded in between. That is what
regulators call hypothetical profit and loss. Rolling every evening keeps the book's shape the same, so a change in a risk estimate comes
from the model or the market, not from an option getting older. Rolling costs and funding costs are left out.

Par yields between the published ones are read off straight lines, and discount factors come from half-yearly coupons. Options use Black-Scholes with calendar days / 365, the
3-month yield `y` as a continuous rate, `4 × ln(1 + y/4)`, and no dividends, because the index includes them.

The factors are the log return of the index, the log change of the option volatility, and the change in each of the eight par yields. Calendar days
between `t-1` and `t` are known in advance and count as time passing in every model.

## The models

Every forecast for day `t` uses only data up to evening `t-1`. The first forecast comes after 1,000 days of moves. The normal and t models have a mean of zero. HS and FHS use past moves as they are.
Models refitted "every 21 days" are refitted every 21 trading days and updated with new data daily.

| Name | How it imagines tomorrow |
|---|---|
| **HS**, historical simulation | The last 500 days' moves, equally likely |
| **VC**, variance-covariance | Normal, plain covariance of the last 500 days |
| **EWMA** | Normal, covariance with weights falling by 0.94 a day |
| **GARCH** | Normal, a GARCH(1,1) volatility for each factor (long-run variance set to the window's average square, fitted on 1,000 days every 21 days), with the correlation of the last 1,000 days' scaled moves |
| **FHS**, filtered historical simulation | The last 1,000 days' moves, each divided by its own day's GARCH volatility and multiplied by tomorrow's |
| **MC**, Monte Carlo | Student t with 5 degrees of freedom, plain covariance of the last 500 days |
| **ML**, machine learning | Gradient-boosted trees (scikit-learn, quantile loss) that predict the book's loss from data known the evening before, on all past days, refitted every 21 days |

- **GARCH and FHS:** each evening the recursion is rerun over the last 1,000 days with the latest fitted parameters, starting from that window's average square, which is
  also its long-run variance. FHS divides by these in-window volatilities and keeps all factors of a day together.
- Volatilities of yield changes never go below 1 basis point, the rounding of the published yields. In GARCH and FHS the floor applies when dividing and when forecasting,
  not inside the recursion. In VC, EWMA and MC it raises the volatility and keeps the correlations. HS has no floor.
- EWMA starts from the average of the first 250 days.
- Normal and t models use the same 5,000 random draws every day (seed 20261228). A t draw shares one chi-square across all factors, and is scaled so that its
  covariance equals the sample covariance.
- A loss beats VaR when it is strictly larger. VaR is NumPy's default quantile, and ES is the mean of losses at or above that quantile. Delta-normal VaR is
  the normal quantile times the standard deviation, minus the day's gain from time passing.
- ML inputs: the option volatility, its 1-day and 5-day log change, the root mean square of the book's profit over 5, 20 and 60 days, the last
  day's loss, the 10-year yield, the 10-year minus 3-month yield, and the root mean square of the 10-year yield change over 20 days.
  `HistGradientBoostingRegressor` with 100 trees, learning rate 0.05, at most 8 leaves, at least 50 days per leaf, no early stopping, no tuning afterwards.
- Each model gives a 99% value at risk (VaR), a 97.5% VaR and a 97.5% expected shortfall (ES). ML's ES is its 97.5% VaR times the
  average ratio of loss to that VaR on the training days that beat it.
- Each model is run with **full repricing** and with the **delta-gamma shortcut** (delta and gamma of the index, first and second order in volatility and in each yield,
  and time; no cross terms, and the change in volatility is used, not its log). For ML the shortcut version is trained on shortcut losses.
- The headline uses full repricing, except for VC. VC in textbooks is **delta-normal**: only first-order sensitivities and a formula. That is its headline
  version. Its two repriced versions are shown beside it, and EWMA gets a delta-normal version too.

## Shocks and turns

- A **shock** is a day when the stock market's return is below -3 times its root mean square over the 250 days before it. Days are checked in
  order. Another such day within the 60 trading days after a shock belongs to that shock and doesn't restart the count.
- A shock is a **turn** if risk stayed up: the root mean square of the book's profit over days 1 to 20 after it is at least 1.5
  times that of the 250 days before it.
- A shock counts only if the first forecast comes before it and 60 days follow it.

The headline uses turns. Shocks that weren't turns are listed too, with the same measures. We flag turns that have a bigger one-day fall inside their 60 days, or
another turn in the 250 days before, which raises the bar for them.

## The yardstick

It is used only for judging, looks both ways in time, and comes from the book's own profit and loss, not from any model.

- `s(t)` is the root mean square of the book's profit over the 10 days before and the 10 days after `t`, leaving out `t` itself. Days without 10 forecast days on both
  sides are left out of `c` and of the calm days.
- `c` is the one number for which losses beat `c × s(t)` on 1% of those days.
- The **needed level** of a turn is `c` times the root mean square of profit over days 1 to 20 after it.

## Days late

A model has **caught up** on the first day `d` (0 to 60) when its 99% VaR for day `d` is at least 80% of the needed level. Day `d` is the `d`-th kept trading day after the shock, and its VaR was made the
evening before. Day 0 is the shock itself, so 0 means the model was already high enough. A model that reacts to the shock can do no better than 1.

If it hasn't caught up by day 60 it counts as 60, and we also report how often that happens. The headline is the mean over turns, with the median beside it.

## Cost

**Calm** days have `s(t)` at or below its median over all forecast days, and aren't within days 0 to 60 of any shock. The cost is the average 99% VaR on calm days, per 100 of notional. A model that is
simply too low looks cheap, so every cost is shown with the share of days its VaR was beaten.

**At equal cost:** each model's VaR is multiplied by HS's calm cost divided by its own, worked out once on all calm days and held fixed when turns are resampled. Days late
at equal cost are shown for every model beside the headline.

## Ranges, and what counts as no difference

- Days late: 95% ranges from resampling turns with replacement, keeping models paired. Costs, exceedance rates and ES ratios: stationary bootstrap of all forecast days in
  blocks averaging 250 days, because HS moves on a 500-day window, with models and calm flags kept together. 10,000 draws, seed 20261228.
- HS is the reference, so there are six comparisons, and each must pass at 1%, which is close to correcting for six tests.
  - **Faster or slower than HS:** a two-sided sign-flip test on the paired differences (10,000 random flips, same seed) gives p of 0.01 or less.
  - **Dearer or cheaper than HS:** the 99% range of the paired difference leaves out zero.
- Even then, it is **no difference that matters** if the gap is under 3 days late, or under 5% of HS's calm cost.
- Otherwise the answer is "can't tell". Two models that can't be told apart aren't called equal.
- In simulation the 99% cost ranges held the truth about 85% to 90% of the time, and with 12 turns the sign-flip test caught a real gap between FHS and HS in only about a third of
  markets. So the ranges are too narrow, and "can't tell" is likely with few turns. We also show the result with each turn left out.

## What we expect

| | Claim | It fails if |
|---|---|---|
| H1 | EWMA, GARCH and FHS each catch up sooner than HS | the rule above doesn't call them faster |
| H2 | They pay for it: each has a higher calm cost than HS. This is the common view. In our simulated markets they were cheaper, because HS stays high long after a crisis, so we expect it to fail | the rule doesn't call them dearer |
| H3 | At equal cost FHS is still sooner than HS | the rule doesn't call it faster |
| H4 | Delta-normal VC is beaten on more than 1% of days | Kupiec's test doesn't reject at 5%, or it is beaten less often |
| H5 | The delta-gamma shortcut changes FHS's VaR after turns by at least 5%, up or down: the sum of shortcut VaR over days 1 to 20 of all turns, divided by the same sum with full repricing, minus 1 | the change is smaller |
| H6 | ML is later than FHS, because trees can't predict a loss bigger than those they have seen | the sign-flip rule, applied to ML against FHS, doesn't call it later |
| H7 | The smallest-ES portfolio doesn't have a lower out-of-sample ES than the smallest-variance portfolio, after costs | its ES is lower and the 95% range of the difference leaves out zero |

H4 is close to certain. Repriced VC is shown beside it so that the formula isn't blamed for what the normal curve or the window causes.

## Tests of the forecasts

- Kupiec (is the exceedance rate right?) and Christoffersen (do exceedances come in clusters? both together?) at 5%, on the 99% VaR.
- Basel traffic-light zones from the text of MAR32, counted over every trailing 250 days. We report the share of days in each zone.
- ES: total loss on days that beat the 97.5% VaR, divided by what the ES forecasts said to expect. 1 is right, above 1 means ES is too small.

## Checks on the method itself

In simulated markets where the true risk is known, before the real run: the true model should pass the tests at about their stated rate, and a model set 30% too low should be caught.
The true model should score 0 or 1 days late in at least 70% of turns and average under 3 days, and we report how far the needed level is from the truth.

## Also reported, whatever they say

Days late with thresholds of 70%, 90% and 100%, with turns of 1.25 and 2 times, and for all shocks. Exceedances in days 1 to 20 after turns. Cost measured with ES. The
delta-gamma version of everything.

## Portfolio choice

Five assets: the index, Treasury notes of 2, 5 and 10 years, and a put writer (100 of cash earning the 3-month yield, and the book's short put on 100 of index). On the first trading day of each month, using the last 1,000 days:

- smallest 97.5% ES, against smallest variance, against equal weights
- weights add up to 1, each from 0% to 40%
- costs of 0.10% of the amount traded for the index and the put writer, and 0.02% for the notes. These are assumptions, not measurements

The measure is 97.5% ES of daily returns after costs, out of sample. Average return and volatility are reported beside it. Equal weights hold a lot of shares and will almost surely have the
higher ES, so the test in H7 is against smallest variance. If equal weights win on return for the risk taken, we say so.

## Amendments

No model, profit or shock rule had run on real market data when these were made: only the loader had, to check its table of dates, yields and returns. The rules above stay as they were written.

1. **December 29, 2026, the ES measure.** "What the ES forecasts said to expect" can be read two ways. We now fix it: the total loss on days that beat the 97.5% VaR, divided by 2.5% of
   the sum of the ES forecasts over all forecast days. Reason: the other reading, dividing by the ES of the beaten days only, gave 1.07 to 1.10 in simulated markets for a model set
   30% too low, so it hardly notices. This one gave 2.66 to 2.97, and 0.95 to 1.08 for the true model.
2. **December 29, 2026, the sign-flip test.** Every pattern of signs is counted exactly instead of drawing 10,000 random ones. Reason: with random flips, the verdict near p = 0.01 depended on the seed in 11 of 1,500
   made-up cases. The test and its limit stay the same. With 7 turns or fewer p can't go below 0.0156, so the smallest possible p is shown beside every result.
3. **December 29, 2026, 50,000 random draws instead of 5,000** for VC, EWMA, GARCH and MC, same seed. Reason: every day uses the same draws, so their luck doesn't average out. In simulated markets the 5,000 draws of
   this seed put MC's 99% VaR 5.9% too low on average, more than the 5% that counts as a difference in cost. The seed was not chosen by its result and stays the same.
4. **December 29, 2026, ML's two VaRs.** They are fitted apart, and in simulated markets the 99% VaR came out below the 97.5% VaR on 10% to 16% of days. A 99% VaR can't be the smaller
   one, so it is raised to the 97.5% VaR on those days.
5. **December 29, 2026, details the plan left open**, written down as the code has them, before any real run. None was chosen by a result.
   - Shortcut versions are compared with the shortcut version of HS, and scaled to its cost. All others use HS with full repricing.
   - GARCH's alpha + beta is at most 0.999.
   - Covariances in VC, MC and GARCH subtract the window's average move. EWMA's doesn't.
   - The 60 days after any shock are left out of the calm days, also when the shock itself comes too early or too late to be counted. The flag for a turn in the 250 days before works the same way.
   - The average path of VaR around turns is left out if there are fewer than 5 turns, and published results are rounded to 4 digits, so that daily market data can't be worked back from them.
   - The ranges in amendment 1 came from a few markets. `scripts/check_method.py` measures the same thing on many.

## Added after the results

The first real run was on December 29, 2026, at commit 890e9ce. Everything below was written after it. None of it changes a rule, a forecast or a verdict above.

- **A detail the plan didn't state:** discount factors between half-year dates follow straight lines in their logarithm. The code has done this from the start. A reviewer who used straight lines in the zero rates instead got VaR up to 0.11% different.
- **More measures**, asked for by a reviewer who had seen the results, in `src/late_alarm/later.py` and under `worked_out_later` in `results/results.json`:
  - days late without the 60-day cap, searched to the end of the data
  - the share of days 1 to 20 and 1 to 60 after turns with VaR at 80% of the needed level or more
  - average VaR on all forecast days and on days that aren't calm, with the same ranges as for calm cost
  - calm cost split by whether a turn lies 1 to 500 trading days earlier
  - calm cost and days late when each model is multiplied by the one number that makes losses beat it on 1% of days, which is only known in hindsight
  - the average absolute daily change of the logarithm of VaR
