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

## In progress
- F2 C++ core: Opus agent, task ...59100434, owns `cpp/`, `tests/test_core.py`, `tests/test_book.py`, `docs/PRICING.md`, lane `f2`.
- F1 data: Neon agent, task ...95052f42, owns `scripts/download.py`, `sql/`, `src/late_alarm/data.py`, `tests/test_data.py`, lane `data`.

## Next
- Reviews: F2 by a new Opus agent and by Neon, F1 data by Opus or the head.
- F3 book and profit explained (Neon), F4 models (Opus, simulated market only), F5 judging (Opus, simulated market only). Then review, then the head makes the first real run and logs its commit.
- F6, F7 (R, must not read the Python models), site, P1.
