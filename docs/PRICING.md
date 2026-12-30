# The pricing core

`cpp/pricing.hpp`, called from Python as `late_alarm._core`. `docs/CONTRACT.md` lists the functions. The options are **model-priced** (Black-Scholes); no real option prices are used.

## Choices the contract leaves open

- The 3-month yield is a simple rate: its discount factor is `1 / (1 + y/4)`. That is the same rate as the option's `4 × ln(1 + y/4)`.
- A note's duration and convexity are with respect to its own yield, compounded twice a year. DV01 is what 100 of face loses when all par yields rise by 1 basis point.
- `age` is in years. A coupon due exactly today counts as paid.
- `vega` and `rho` are per 1.00 of volatility or rate, and `theta` is per year of time passing.
- With time 0 or volatility 0 the price has a kink at the strike. There delta is the average of both sides and gamma, which is infinite in the limit, is given as 0.
- `implied_vol` returns 0 when the price is exactly the zero-volatility price. Deep in the money many volatilities give the same price to the last digit, and it returns one of them.
- `sensitivities` returns two arrays of 11: the index's simple return, the change in volatility, the 8 yields, and time in years.
- `pnl_full` and `pnl_shortcut` take `threads`, 1 to 4 (4 if left out), and `days` from 0 to 30, the life of the put.
- Sensitivities come from running the same pricing code on numbers that carry their first and second derivative, so they can't drift apart from full repricing.

## Checked against

Sources opened on December 28, 2026.

| What | Source | Printed | Test allows |
|---|---|---|---|
| Call and put | Hull, *Options, Futures, and Other Derivatives*, 9th ed., example 15.6, p. 339, as quoted in the [QFRM package's manual](https://search.r-project.org/CRAN/refmans/QFRM/html/BS_Simple.html). We didn't open the book itself | 4.759422 and 0.8085994 | half the last digit |
| Implied volatility, price, vega | R. Kohn, NYU, [Derivative Securities, fall 2012, section 5](https://math.nyu.edu/~kohn/derivative.securities/2012/section5.pdf), corrected example | 0.2760, 5.9664, 21.7290 | half the last digit |
| Price between coupon dates, accrued interest | [31 CFR part 356, appendix B](https://www.law.cornell.edu/cfr/text/31/appendix-B_to_part_356), section II.D, 9½% 10-year note | 100.098321 with accrued interest, 99.730918 without | 0.01. Treasury uses simple interest up to the first coupon, we use the curve |
| Price, duration, convexity of a 10-year zero at 6% | J. Carpenter, NYU Stern, [Convexity](https://pages.stern.nyu.edu/~jcarpen0/courses/b403333/06convexity.pdf), p. 8 | 0.553676, 9.70874, 98.9726 | half the last digit |
| Duration, convexity, DV01 of coupon notes | P. Ritchken, Case Western, [chapter 9](https://faculty.weatherhead.case.edu/ritchken/documents/Chap_9.pdf), sections 9.3 to 9.6 | 3.297, 20.18, 0.0386 | 0.0015, 0.01, 0.00005. The source rounds on the way |
| Bootstrapping | Wikipedia, [Bootstrapping (finance)](https://en.wikipedia.org/wiki/Bootstrapping_(finance)), analytic example, version of December 16, 2026 | 4.51% at 18 months | half the last digit |

**QuantLib 1.44.1**, a separate implementation, installed for the tests only:

- 500 random options, price and all five Greeks: within 1e-9
- the bootstrapped curve at every node: within 1e-9
- 12 notes of different ages: price and duration within 1e-7, convexity within 1e-6

Without QuantLib those tests are skipped. CI always installs it.

**Own rules:**

- par notes reprice to 100 within 1e-10, on rising, flat, zero and negative curves
- put-call parity within 1e-11, and Greeks against numerical derivatives
- implied volatility there and back: price within 1e-12
- the book's profit against the same profit put together from `bond` and `option`: within 1e-11
- sensitivities against differences of full repricing
- the shortcut's error shrinks about 8 times when a move is halved, as a second-order formula's should
- the same bits with 1, 2, 3 and 4 threads

## Broken on purpose

Each line was changed in a copy of the core, built, and run against the 444 tests with QuantLib installed. The unbroken copy passes all of them. December 28, 2026.

| Change | Tests failed |
|---|---|
| Sign in `d2` | 249 |
| Gamma and vega swapped | 115 |
| Accrued interest left out of the price | 7 |
| 360-day year | 8 |
| Last thread's share dropped | 3 |
| Coupons in the book paid once a year | 5 |
| Option rate is the plain 3-month yield | 6 |
| Shortcut uses the index's log return | 2 |
| Shortcut uses the log change of volatility | 2 |
| No ½ in the second-order term | 5 |
| Second derivative loses the inner curvature | 3 |
| Par yields stepped instead of linear | 4 |
| 3-month node ignored when pricing notes | 1 (needs QuantLib) |
| Convexity from `t²` instead of `t(t + ½)` | 3 |
| Macaulay instead of modified duration | 3 |
| Strike uses 252 days | 6 |
| Book long the put | 7 |
| Moved volatility ignored | 5 |
| No check for a move with no curve | 3 |

## Odd inputs

`cpp/fuzz.cpp` turns any bytes into inputs for every function. Each must give finite numbers or refuse with `ValueError`, and an implied volatility must give its price back. CI runs it for 60 seconds under libFuzzer, and a
self-check with 50,000 random inputs, both with the address and undefined-behaviour sanitizers. The first CI run tried 617,536 inputs and found nothing.
The self-check's thread test was also run once by hand with GCC's thread sanitizer, which found no data races.

## Speed

`uv run --no-sync python scripts/bench_pricing.py`, December 28, 2026. AMD Ryzen 7 5800X, WSL2, Python 3.13.18. One book, 25,000 made-up moves. The versions agree within 4.3e-14 (the script stops above 1e-10). NumPy uses one thread.

| Version | Median | Lowest to highest | Runs | Against Python | Against NumPy |
|---|---|---|---|---|---|
| Plain Python | 170.67 ms | 167.79 to 195.88 | 7 | 1.0x | |
| NumPy | 10.29 ms | 10.03 to 16.82 | 51 | 16.6x | 1.0x |
| C++, 1 thread | 9.24 ms | 7.99 to 9.80 | 51 | 18.5x | 1.1x |
| C++, 4 threads | 2.87 ms | 2.45 to 4.88 | 51 | 59.6x | 3.6x |

A second run right after gave 17.4x and 47.2x against Python, and 1.4x and 3.7x against NumPy. The fair one-thread claim is **17 to 19 times plain Python and about the same as well-tuned NumPy**. Most of C++'s lead over NumPy comes from the
threads. The computer was also doing other work. A reviewer's own NumPy version, tuned to work in chunks of 2,500 rows, took 8.42 ms against 8.55 ms for C++ on one thread.

8,000 different books with 25,000 moves each took 25.5 seconds with 4 threads.

`implied_vol` and a note's duration, convexity and DV01 are part of the pricing library and its tests. The risk run itself doesn't use them.

## Not checked

- Speed on any other computer
- Real market yields, on purpose
