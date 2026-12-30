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

## In progress
- Two new Opus reviewers since December 29, 2026: F2, F3 and F6 (task `late-alarm-f2-review-2`, lane `r2`), and the re-check of F4 and F5 (task `late-alarm-f4f5-recheck-1`, lane `r45`).
- A lead from the interrupted F2 review, confirmed by reading: a NaN volatility move gives a finite, wrong profit. To fix once the reviewer has reported.

## Next
- Fix what the reviews find, then second reviews by Neon.
- Run `scripts/check_method.py` on the final code and save it in `results/`.
- Then the head makes the first real run and logs its commit.
- F7 (R, must not read the Python models), site, P1.
