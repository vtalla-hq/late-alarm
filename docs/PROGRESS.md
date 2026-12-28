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

## In progress
- F4 models: Opus agent, task ...69f575b4, owns `src/late_alarm/models.py`, `tests/test_models.py`, `tests/test_lookahead.py`, lane `f4`. Simulated markets only.
- F5 judging: Opus agent, task ...9b704d5c, owns `judge.py`, `__main__.py`, `tests/test_judge.py`, `tests/test_known_answer.py`, `scripts/check_method.py`, `results/`, lane `f5`. Simulated markets only.

## Next
- When a slot is free: F2 review by a new Opus agent, then F4 and F5 reviews by new Opus agents, second reviews by Neon.
- F3 profit explained (Neon).
- Then the head makes the first real run and logs its commit.
- F6, F7 (R, must not read the Python models), site, P1.
