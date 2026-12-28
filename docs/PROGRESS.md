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

## In progress
- Review of the draft `HYPOTHESES.md` (not committed yet) by a new Opus agent, simulated data only.
- F2 C++ core: Opus agent, owns `cpp/`, `tests/test_core.py`, `tests/test_book.py`, `docs/PRICING.md`, lane `f2` in WSL.

## Next
- Head: fix the draft, commit and push it. Only then may anything run on real data.
- F1 download script and F3 book (Neon), F4 models (Opus), F5 judging (Opus), F6, F7, site, P1.
