# Defend it: questions about this project

For the owner. Practise aloud. Worked examples use a made-up market so you can check them by hand: every yield 4%, option volatility 16%, index at 100, book size 100.

## Options

**1. What is a put, and what does this book do with it?**
A put is the right to sell the index at a fixed price, the strike, on a set day. This book *sells* puts: it is paid a little today, and pays out if the index ends below the strike.
Every evening it sells a 30-day put whose strike sits one 30-day standard deviation below the index. In the example that is 100 × exp(-0.16 × √(30/365)) = **95.52**, and the put costs **0.32**.

**2. What is put-call parity?**
Buy a call and sell a put with the same strike K and day. If the index S ends above K you use the call and pay K. If it ends below, the put's buyer makes you pay K. Either way you end up owning the index and paying K.
So the pair must cost today what that costs today: **C - P = S - K × exp(-rT)**. Otherwise buying one side and selling the other is free money.
In the example: 5.120 - 0.325 = **4.795**, and 100 - 95.517 × exp(-0.0398 × 30/365) = **4.795** (with the strike to three decimals). It needs no model of how the index moves, which makes it a good test of the code.
It holds here because the index includes its dividends.

**3. What does each Greek mean?** The numbers are for the example's put, seen by its owner. The book has sold it, so flip every sign.

| Greek | Question it answers | Example |
|---|---|---|
| Delta | If the index rises by 1, how much does the option gain? | -0.137 |
| Gamma | How much does delta itself change when the index moves by 1? | 0.048 |
| Vega | How much does it gain if volatility goes up by 1.00? For one point, divide by 100 | 6.29, so 0.063 a point |
| Theta | How much does it gain per year of time passing? For one day, divide by 365 | -5.56, so -0.015 a day |
| Rho | How much does it gain if the interest rate goes up by 1.00? | -1.15 |

A seller of options has positive theta and negative gamma: a little income each day, and losses that speed up when the market moves.

**4. What does Black-Scholes assume, and where is that wrong?**
Prices move smoothly, volatility is constant and known, and you can trade all the time for free. Real markets jump, and volatility jumps with them. We use it as a price
formula, not as a forecast: the risk models then move the volatility too. I can use the formula and test it. I can't derive it.

**5. Why "model-priced"?**
We had no free history of real option prices, so every option here is priced from the volatility of past returns. That hides three things: sellers are usually paid more than past volatility suggests, low
strikes cost more than the formula says (skew), and real option prices can rise *before* a fall. So this says nothing about whether selling puts pays.

**6. Why not VIX? The first plan said so.**
Cboe's terms don't allow storing it or publishing work made from it without a signed licence, and FRED's copy has limits of its own. We read them before downloading. `docs/DATA_TERMS.md`

## Bonds

**7. What are duration and DV01?**
Duration is roughly the percentage a note loses when yields rise by 1 percentage point. DV01 is the money lost per 0.01 point. In the example the 10-year note has a duration of **8.18**
and a DV01 of **0.082** per 100. The whole book loses **0.029** when all yields rise by 0.01 point.

**8. Published yields are par yields. What is a curve for?**
A par yield is the coupon at which a note is worth exactly 100. To price anything else you need the value today of 1 paid on each date, the discount factor. We work those out one half-year at a time, each from the ones before.
The check: put the par yields back in and every note must cost 100.

## Risk

**9. What are value at risk and expected shortfall?**
A 99% VaR of 1.5 says: on 99 days in 100 we expect to lose less than 1.5. It doesn't say how bad the other day is. Expected shortfall (ES) does: the average loss on the worst days, here the worst 2.5%.

**10. Why does delta-normal fail for short options?**
It treats the book as a straight line: loss = delta × move. A sold put bends the wrong way. In the example, when the index falls 10% with volatility unchanged:

| Method | Loss |
|---|---|
| Straight line (delta and one day of time) | 5.35 |
| Adding the bend (delta-gamma shortcut) | 7.74 |
| Pricing everything again (full repricing) | **9.10** |

It also assumes a normal curve, which has too few big days, and an average over 500 days, which is slow. To see which of these matters, the same model is run with full repricing beside it.

**11. What is filtered historical simulation?**
Plain historical simulation asks: what would the last 500 days' moves do to today's book? A move from a calm year counts as it was, even if today is wild. The filtered version first divides each past move by how wild *its own* day was, then
multiplies by how wild *tomorrow* looks. The shape of real moves stays, big days included, and the size fits today. GARCH supplies the "how wild".

**12. What is GARCH(1,1)?**
A rule for tomorrow's variance: a bit of the long-run average, a bit (alpha) of today's squared move, and most (beta) of today's variance. So a shock lifts it at once and it fades slowly. We fix the long-run
part at the window's average and choose alpha and beta to make the past 1,000 days most likely.

**13. What does the Kupiec test do?**
If a 99% VaR is right, losses beat it on about 1 day in 100. Kupiec asks whether the count we saw is too far from that to be luck. In 1,000 days we expect 10. With 15, the p-value is **0.14**: could be luck. With 20 it is **0.005**: reject.
On one year of 250 days it is weak: 4 beats, against 2.5 expected, gives **0.38**. It only counts. Christoffersen's test asks if the beats come in clusters, which a slow model's do.

**14. What are the Basel zones?**
A regulator counts beats over 250 days: 0 to 4 is green, 5 to 9 amber, 10 or more red. The thresholds come from the text of MAR32. A correct model stays green **89%** of the time.

## The method

**15. How do you measure "days late"?**
After a shock, we look at how much the book really moved over the next 20 days, and turn that into the VaR a model would have needed. A model has caught up on the first day its VaR reaches 80% of that. It counts as 60
if it takes longer. The needed level looks ahead in time, which is fine for a judge. No model sees it.

**16. How do you know no model cheats by looking ahead?**
A test changes all data from day *t* on and checks that no forecast for day *t* or earlier moves by a single bit, apart from the date itself. A second test breaks each model on purpose, letting it see day *t*, and checks that the first test notices.

**17. Couldn't you have picked rules that gave a nice answer?**
The rules were committed and pushed before any model saw real data, and git shows the order. Five later changes are dated in `HYPOTHESES.md` with reasons. They were also made before any real result, using simulated markets.

**18. How do you know the judging itself works?**
We made up markets where the true risk is known. The correct model should pass and a model set 30% too low should be caught. `scripts/check_method.py`

**19. What is the weakest part?**
There are few crises. The ranges are too narrow: in simulation a 95% range for one model's cost held the truth only about 70% of the time. The book is one book, its options are model-priced, and trading and funding costs are left out.

## The results

**20. What did you find?**
In ten shocks where risk stayed high, plain historical simulation never reached 80% of the needed level within 60 days. The filtered version took 13 days on average, with a 95% range of 4 to 25. On calm days it held **1.29** per 100 against **1.81**, 29% less.

**21. So is the filtered version simply better?**
No. It holds more when markets are rough, and over all days the two can't be told apart. Its number moves 6.6% on an average day against 2.0%, which is hard to run a desk on: limits and margin would jump with it. It also fails two of the three
forecast tests, because its bad days come in clusters.

**22. Why is the slow model the dear one on calm days?**
It weighs the last 500 days equally, so its estimate barely falls when markets calm down. That is also why it is slow: one new wild day is 1 in 500.

**23. EWMA is cheaper still. Why not use it?**
It is too low. Losses beat it on 2.5% of days instead of 1%. Scale it up until that is fixed and it costs about the same as the filtered version. It reacts at once, but a normal curve has too few big losses.

**24. Which predictions were wrong?**
Three of seven failed. EWMA wasn't clearly faster than plain historical simulation. The faster models weren't dearer on calm days, though we had written that we expected that. And we couldn't tell whether machine learning is later than the filtered version.

**25. How sure are you?**
Not very, with ten shocks. Dropping any one of them keeps the filtered version faster by our rule. But with only the seven largest, the test can't decide anything. "Can't tell" never means "the same".

**26. Isn't the 60-day rule made to make the slow model look bad?**
The plan already asked for other bars. At 70% it still missed 9 of 10. But the ten are picked because risk rose and stayed high, which is where a slow model does worst. Over all 35 shocks it caught up in 17.

## The build

**27. Why C++?**
Each forecast prices the book up to 50,000 times. Against plain Python, C++ is about 17 to 19 times faster on one thread. Against NumPy written with care it is about the same on one thread. The rest of the gain comes from using four threads. `docs/PRICING.md`

**28. What does "smallest expected shortfall" mean in the portfolio part?**
Choose weights so that the average of the worst 2.5% of past days is as small as possible. Rockafellar and Uryasev showed that this can be written as a problem a standard solver handles exactly. We compare it with smallest variance and with equal weights,
after costs, on days the choice hadn't seen.

**29. What did you do, and what did the agents do?**
Claude Code agents wrote nearly all of it, including the tests and reviews. Say so. Then show that you can work out questions 2, 10 and 13 on paper.
