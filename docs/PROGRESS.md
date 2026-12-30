# Progress

Read `~/portfolio/MASTER2.md` (Project F) first. This file says where the work stands.

## Rule that can't be undone
`HYPOTHESES.md` is committed and pushed before anyone runs a model on real market data. Later changes go under "Amendments" with a date and reason.

## How to run things here
- Windows has no C++ compiler. `scripts/wsl.sh <lane> <command>` copies the tree to WSL (`~/late-alarm-<lane>`) and runs there; uv is in `~/late-alarm-tools`.
- WSL has GCC with sanitizers but not clang's fuzzer runtime, so libFuzzer runs in CI.
- Keep each command to about a minute: split suites and run the parts together, no sleeps, no searches from `/` in WSL (it crawls the Windows drive).

## Done
- Repo created, private. Base (C++ module called from Python, lint, one test) is green in CI at a5d307b.
- `docs/CONTRACT.md`: how the parts fit together.

- F1 data terms and prior art (Neon), commits bb083f5 and f52bd90. **VIX is out**: Cboe's terms bar storing it and publishing work derived from it
  without a signed licence, and FRED's copy bars caching and machine learning. The head read both pages again through a second agent and they say so. Options are priced
  with a volatility worked out from past market returns instead. Kenneth French's data may be used for "summary statistics, charts, and figures" but
  not passed on in any form, so no daily series goes in git or on the site.

- `HYPOTHESES.md` attacked by a new Opus agent on simulated markets: 15 findings, 5 of them blockers, all accepted (yardstick leaves out its own day, 250-day blocks for
  costs, sign-flip test for lateness, exact GARCH and FHS recursion, H7 against smallest variance). The head then checked the new option volatility and strike rule on three simulated markets: needed level 0.90
  to 0.99 of the true risk, true model 0.8 to 2.3 days late on average, no advantage for EWMA. Frozen and pushed at 4aaf3d7; `raw/` did not exist yet.

- F1 data (Neon), commits fcf7e36 to 99ef203. 9,197 shared days, January 2, 1990 to October 30, 2026. The head rebuilt the table with separate pandas code: same dates, largest difference
  4e-16. No values are in git.
- F2 core pushed (e094292 to ca40bf0). References, 19 broken-on-purpose checks and speed are in `docs/PRICING.md`. The head read all of it; review by a new Opus agent still to come.

- F4 models and F5 judging, written by two Opus agents that a usage limit stopped before they could commit or report. On December 29, 2026 the head ran every test file in WSL: 596 passed, 2 skipped (they need
  QuantLib). **Neither part is reviewed yet**, their broken-on-purpose checks were never reported, and `scripts/check_method.py` has no saved result. Nothing has run on real data.

- F3 (`explain.py`) and F6 (`portfolio.py`), written by the head while both agent slots were busy. 9 tests pass, one of them a separate linear program that finds the same smallest ES. Not wired into
  `__main__.py` yet, because that file is under review. Broken on purpose in 15 ways: 13 caught at once, one changes nothing (holdings are zero on the first day), and one (wrong tail size) showed a
  weak test, now fixed and caught. **Not reviewed yet.**
- Full-length simulated run (`python -m late_alarm --simulated`, 9,197 days, commit ea162b8, December 29, 2026): 9 min 15 s on a heavily loaded computer, main process at most 262 MB.

- `scripts/check_method.py 60 300` at ea162b8, December 29, 2026, 8 min 41 s. Kupiec rejects the true model in 3% of 60 markets (standard error 2%) and one set 30% too low in all of them. The true model is
  0 or 1 days late in 81% of 902 turns, 1.95 days on average, so both bars in the plan are met. Needed level: 0.99 of the true VaR on average, 0.81 to 1.19 for the middle 80%. Two equal models were called
  faster or slower in 0.3% of 300 markets, dearer or cheaper in 6.7%. The 99% range of a cost difference held the truth in 89%, the 95% range of a single cost in only 68% to 75%.
  To run again once the judging code is final.
- **Found by that check:** the ES ratio gives 1.08 for a model 30% too low, so it hardly notices. The code divides by the ES of beaten days only. The plan says "what the ES forecasts said to expect", which is
  2.5% of the sum of all ES forecasts. To settle with the F5 review, before any real run.

- **F5 review** (new Opus agent): "ready after fixes 1 and 2". Its own version of the judging agreed with `judge.py` on about 590 numbers in each of three simulated markets, but the tests caught only 7 of 30 breaks.
  Fixed: the ES measure, an exact sign-flip test, shocks before the first forecast, smaller points. `tests/test_judge_again.py` is a full second version of the judging, compared field by field.
- **F4 review** (new Opus agent): "ready for real data after fixes 1 to 3", no look-ahead found, but the tests caught only 15 of 28 breaks. Fixed: GARCH climbs from five starting points instead of one (one start
  stopped at the wrong peak in 3.1% of crash windows), 50,000 draws, ML's two VaRs can't cross, an error names its model and day, tests rebuild the exact draws, a 7-day gap is tested.
- **Four amendments** in `HYPOTHESES.md`, dated December 29, 2026, committed before any real run. How that was checked: no session's commands ran `python -m late_alarm` without `--simulated`, no copy of the
  tree holds a real `results/` file, and real data was opened only by the loader and the head's check of it.

- Broken on purpose again after those fixes. Judging and method check: 34 of 34 breaks caught. Models: 27 of 31. The four left: three switch off a safeguard (a finite-number check, exact ones on a diagonal, one
  thread for the matrix library), and one picks the last of the five GARCH climbs instead of the best.
- `__main__.py` now also writes the profit split, the three portfolios and H7. Daily values go to `daily/`, which git ignores, for the check in R.

- **F2, F3 and F6 review** (new Opus agent, on simulated data): no blockers. Its own pricing agrees with the core within 4e-11 for everything over 2,000 cases, and its own backtest within 6e-11 a day. Fixed: `pnl_full` took a NaN
  volatility move as volatility 0, turnover counted the first purchase, notes with negative coupons stopped the portfolio part, and 18 of its 47 breaks survived the tests. Replayed after the fixes with 4 more: one
  survives, a price check that later checks repeat.
- Simulated run at 0dac518 with 50,000 draws (`python -m late_alarm --simulated`, 9,197 days, December 29, 2026): 8 min 33 s with other work running, 272 MB.
- CI had failed once by 1.02e-8 against 1e-8: the test fitted GARCH a second time, and the last digits depend on the processor. It now uses the run's own fits.

- **F4 and F5 re-check** (second new Opus agent, on simulated data): no blocker and no wrong number. Its own version of the judging agreed on real model output from two markets, its own GARCH search never beat ours on
  112 windows, and with 50,000 draws VC, EWMA and GARCH are within 1.3% of the truth on average, MC within 1.6%. 17 of its 45 breaks weren't noticed by the tests. All are now. Daily values are saved right after the
  models run, so a later crash can't lose a real run. Details the plan left open are written down as amendment 5.

- **F7, the check in R** (Neon agent, wrote it from `HYPOTHESES.md` alone). On the simulated run all 48 test verdicts and every number agree to the 4 digits we publish. Its 3,910 GARCH fits found a fault in ours: in some
  windows of the option volatility our five starts missed the best peak (15 of 391 against a wide search, 47 of 391 against the best of all methods tried). Fixed with twenty starts on a wider grid, which missed none of 894
  windows. R's own six starts still miss some, so the two can differ there. `scripts/compare_r.py` compares them.
- `scripts/check_method.py 60 300` on the final judging code (94bec09, December 29, 2026, 8 min 22 s, four processes): all four bars met. Saved in `results/method_check.json`. The true model is 0 or 1 days late in 81% of 902 turns, 1.95 days on
  average. ES ratio 0.99 for the true model and 2.71 for one 30% too low. 95% ranges for one model's cost hold the truth in 68% to 75% of 300 markets, the 99% range of a difference in 89%.

- **First real run**: December 29, 2026, 19:46 local time, commit 890e9ce, by the head, `python -m late_alarm` in WSL lane `real`, 10 min 20 s, 339 MB. All five amendments were pushed before it (the last is dd16860). 35 shocks, 10 of them turns.
  H3, H4, H5 and H7 held. H1, H2 and H6 failed. The files in `results/` and `site/data.json` are its output, unedited. Daily values are in WSL in `~/late-alarm-r-check/real`, not in git.

- **R check on the real output**: `results/r_check.json`. All 48 test verdicts and all counts of beaten days agree. 17 of 3,910 GARCH volatilities are more than 1% apart, all for the option volatility in 2007 to 2010, where R's search stopped at
  alpha = beta = 0 and ours found a likelier fit.
- Drafts of `README.md`, `docs/RESULTS.md` and `docs/OWNER_TASK.md`, written from `results/`. The break suggested in OWNER_TASK (`past = moves[1 : t + 1]`) was tried: the look-ahead test fails, as it should.

- **Review of the real results** (new Opus agent, own code from `HYPOTHESES.md` before opening ours): no blocker. 10,715 of 10,716 fields agree, the largest gap is rounding. Its own HS and FHS forecasts agree on 9 and 8 dates. It asked for
  fairer wording (the saving is on calm days only, EWMA and GARCH are cheap because they are low, MC's "cheaper" is a coin toss) and six more measures. They are in `later.py`, 17 of 17 breaks caught, listed in `HYPOTHESES.md` as added after the results.
- **Second real run** at c053589, December 29, 2026, 9 min 28 s, 348 MB: same daily values to the last bit, same results, plus `worked_out_later`.
- **Site** (Neon agent, 123957b), then text and label fixes by the head. No overflow at 360, 390, 768 and 1440 px, no console errors, no outside requests; the agent measured contrast of at least 6.55:1 and no axe-core violations.
- **Release scan** of all 125 file versions in the history: no market data rows, no email but Cboe's, one author (the noreply address), gitleaks finds nothing.

- **Fresh clone** of b64c688 in WSL: `uv sync --locked`, all 11 test files, 672 passed, 2 skipped (they need QuantLib, which CI installs). `scripts/download.py` from an empty folder fetched and verified all 38 files in 14 seconds.

- **Last read** (new Neon agent): it said what the page is about and what it found from one look at the screenshot. 1,404 number checks, no blocker. All nine findings fixed: lines you couldn't tell apart in "Show all 7 models", one hand calculation
  that needed another decimal, a wrong "after the fact" in DEFEND, missing labels, the lock in the R commands.

## For the write-up (from the reviews)
- FHS can imagine a very large volatility move after a crash, and one such scenario can rule the shortcut's ES. Say so beside shortcut ES. The 99% VaR, which H5 uses, hardly moves.
- FHS also imagines very large short-yield moves after years near zero.
- The put and the notes are rolled every night at no cost, and the 40% limit nearly fixes the weights, so "H7 held" says little.
- MC is still 1.3% to 1.6% low with 50,000 draws. ML's typical ES is below its typical 99% VaR, which follows from the plan's rule for its ES.
- With 7 turns or fewer, H1, H3 and H6 can't hold whatever the data say.
- C++ on one thread is about as fast as well-tuned NumPy. The lead comes from threads.

## Next
- Vercel project created from `site/`. The address is https://late-alarm-pearl.vercel.app: the shorter name without "-pearl" belongs to someone else.
- For the owner: `docs/OWNER_TASK.md` and `docs/DEFEND.md`.
- Not done: Firefox, Safari and screen readers weren't tried. The R check ran on the first real run, whose daily values and results are identical to the published one.
- **Site redesign (quant risk workbench)**, commit `7e1def4` (December 30, 2026): upgraded `site/` (`index.html`, `styles.css`, `app.js`, `favicon.svg`; `site/data.json` untouched) to a dark institutional quant workbench with IBM Plex Sans/Mono, interactive Shock Replay Console (10-turn average + all 10 real crisis turns, day scrubber, replay animation with `prefers-reduced-motion`, 7-model toggles), Latency vs. Calm-Time Capital Frontier (equal-cost rescaling toggle, 95% whiskers, Basel MAR32 bar + Kupiec/Christoffersen p-values), interactive 10-turn matrix, sortable full telemetry table, and a 4-panel C++20/repricing/R/lookahead architecture strip. Playwright Chromium checks at 360, 390, 768, and 1440 px: 0 px overflow, 0 console/page errors, min contrast 6.70:1 across 21 selectors, `site/screenshots/1440.png` and `site/screenshots/390.png` updated and visually inspected. WSL `uv run --no-sync pytest -q`: 672 passed, 2 skipped (QuantLib).
