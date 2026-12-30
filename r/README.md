# Independent R check

Re-implements the backtests and GARCH(1,1) fits from `HYPOTHESES.md` in R without reading `src/`, `tests/`, `scripts/` (other than `scripts/wsl.sh`), `cpp/`, `docs/CONTRACT.md`, `docs/PROGRESS.md`, `raw/`, or their git history.

## What it checks

- `check.R`: Kupiec, Christoffersen independence and joint tests (5% level, 99% VaR), trailing 250-day Basel MAR32 zone shares (green 0-4, amber 5-9, red 10+), Amendment 1 ES ratio, and rolling 1,000-day zero-mean variance-targeted GARCH(1,1) fits every 21 trading days across all 10 factors (1 bp floor on yield volatility forecasts).
- Compares 30 GARCH windows against `rugarch` (1.5-3) as a third opinion, and compares `r_tests.csv` against `results.json` (4 significant digits).
- `test.R`: checks formulas against hand calculations, Kupiec (1995) Table 2, `rugarch::VaRTest`, a simulated GARCH series with known parameters, and 8 deliberate formula breaks.

## How to run

```sh
flock /tmp/heavy.lock docker build --memory 2g -t late-alarm-r:local r
flock /tmp/heavy.lock docker run --rm --cpus 2 --memory 2g \
  -v "$(pwd)/r:/r:ro" late-alarm-r:local Rscript /r/test.R
flock /tmp/heavy.lock docker run --rm --cpus 2 --memory 2g \
  -v "$(pwd)/r:/r:ro" -v /path/to/data:/data:ro -v /tmp/r-out:/out \
  late-alarm-r:local Rscript /r/check.R /data /out
```

## Independence

Base R handles all backtests and GARCH fits (`stats::filter`, `optim`, `parallel`). `rugarch` is used only as a third opinion and `jsonlite` only to read `results.json` after all formulas were fixed.
