# Contract between the parts

`HYPOTHESES.md` says what is computed. This file says how the parts fit together. Where they differ, `HYPOTHESES.md` wins.

## Units and signs
- Yields and rates are decimals (0.0425), bond-equivalent, two coupons a year. `vol`, the option volatility, is a decimal per year (0.18). Times are calendar days / 365.
- Profit is positive when money is made. VaR and ES are positive numbers for losses. Amounts are per 100 of notional.
- Par yield order everywhere: 3m, 6m, 1y, 2y, 3y, 5y, 7y, 10y (0.25, 0.5, 1, 2, 3, 5, 7, 10).
- A move is 10 numbers in this order: index log return, option volatility log change, then the 8 par yield changes.

## C++ core, `late_alarm._core`
Header-only in `cpp/pricing.hpp`, bound in `cpp/bindings.cpp`. Arrays are float64, C order. Bad input raises `ValueError`, never a crash or a silent NaN.

| Function | Returns |
|---|---|
| `zero_curve(par[8])` | times and discount factors at every half year to 10 years, plus 3 months. Par yields between the given maturities are linear; discount factors between nodes are log-linear |
| `bond(par[8], coupon, maturity, age)` | price per 100 (with accrued interest), modified duration, convexity, DV01 for a parallel move of the par curve |
| `option(is_call, spot, strike, time, rate, vol)` | dict: price, delta, gamma, vega, theta, rho. Handles time 0 and vol 0 |
| `implied_vol(is_call, price, spot, strike, time, rate)` | vol, or `ValueError` if no vol gives that price |
| `sensitivities(par[8], vol)` | first and second derivatives of the book's value for the 10 factors and time |
| `pnl_full(par[8], vol, days, moves[n,10])` | n profits of the standard book after `days` calendar days and each move, by full repricing |
| `pnl_shortcut(par[8], vol, days, moves[n,10])` | the same with the delta-gamma shortcut: first and own second derivatives in the index's simple return, the change in volatility (not its log) and each yield, plus time; no cross terms |

The option's interest rate is `4 * ln(1 + y3m / 4)`. The index is reset to 100 every evening, so profit on
the index is `40 * (exp(move[0]) - 1)`. `bond` returns a dict (`price`, `duration`, `convexity`, `dv01`) and takes `age` in years. `sensitivities` returns two arrays of 11: the index's
simple return, the change in volatility, the 8 yields, and time in years. `pnl_*` take `threads` (1 to 4, default 4) and `days` from 0 to 30. They release the GIL and give the same bits whatever the number of threads.

## Data, `late_alarm.data`
- `scripts/download.py` fetches into `raw/` and checks checksums. `raw/` is never committed.
- `load(raw_dir) -> DataFrame` indexed by date: `ret` (simple total return of the market), `vol` (option volatility, worked out on every market day before any day is dropped), `y3m ... y10y`. SQL (DuckDB, `sql/market.sql`) does the joining. Days missing from either file are dropped and returns compounded over the gap.
- `simulate(seed, days) -> DataFrame` with the same columns, plus the true volatility state. Tests use only this.

## Models, `late_alarm.models`
- `run(market) -> (forecasts, profit)`. `forecasts` is in long form: `date, model, valuation (full, shortcut, delta), var99, var975, es975`. `profit` is the book's profit per date, by full repricing and by the shortcut.
- A forecast for day `t` may read rows up to `t-1` and the date of `t`, nothing else.

## Judging, `late_alarm.judge`
- Reads only what `run` returns, the market returns (for the shock rule) and `HYPOTHESES.md`'s constants.

## One command
`uv run python -m late_alarm` rebuilds every table and chart from `raw/` into `results/`. `--simulated` does it with a simulated market.
