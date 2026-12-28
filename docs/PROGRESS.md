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

## In progress
- F1 prior art and data terms: Neon agent, writes `docs/PRIOR_ART.md` and `docs/DATA_TERMS.md`.
- Review of the draft `HYPOTHESES.md` (not committed yet) by a new Opus agent, simulated data only.

## Next
- Head: fix the draft, check it against the data terms, commit and push it. Only then may anything run on real data.
- F2 C++ core (Opus), F1 download script and F3 book (Neon), F4 models (Opus), F5 judging (Opus), F6, F7, site, P1.
