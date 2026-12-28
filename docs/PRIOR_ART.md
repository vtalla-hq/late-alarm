# Prior Art: VaR/ES Backtesting, Adaptation Lag, and Procyclicality

Date checked: 2026-12-28.

Every link below was opened directly on 2026-12-28 unless marked as blocked or paywalled.

---

## 1. Open Tools and Packages for Standard VaR/ES Backtesting

Standard coverage tests (Kupiec, Christoffersen, Basel traffic light, ES backtests) already exist in many open-source libraries. Late Alarm does not claim novelty for standard backtests and points readers to these tools.

| Tool / Repo | Language | Link | What it covers | How it differs from Late Alarm |
|---|---|---|---|---|
| **risk-lab** (`marketrisk-lab`) | Python | https://github.com/hossainyousuf751/risk-lab | Historical, normal, EWMA, FHS-GARCH, and DCC-GARCH t-copula VaR/ES; Kupiec, Christoffersen, Basel traffic light, Acerbi-Székely $Z_2$; static option-book delta-normal vs delta-gamma vs full revaluation; synthetic known-truth checks. | Closest in structure, but its rolling backtests run on linear equity/ETF returns (options study is static single-date, not a rolling crisis backtest), and it does not measure days-to-catch-up after shocks against calm-period capital. |
| **var-backtesting** (`tancredeg`) | Python | https://github.com/tancredeg/var-backtesting | Five 1-day VaR/ES models (historical, normal, Student-t, FHS-GARCH, copula Monte Carlo) backtested 2006–2025 with Kupiec, Christoffersen, Basel 1996 traffic light, Acerbi-Székely $Z_2$, average Basel 1996 capital charge, and peak-to-median procyclicality ratio. | Closest on procyclicality vs capital cost, but uses a linear 5-ETF portfolio (no bonds from yield curves, no options, no full-repricing vs delta-gamma test), uses Basel 1996 (3–4x) instead of FRTB MAR32 (1.5–2.0x), and does not measure days-to-catch-up per shock. |
| **quant-risk** (`QAM-ATC/Risk`) | Python | https://github.com/QAM-ATC/Risk/tree/package (docs: https://quant-risk.readthedocs.io/en/latest/) | Portfolio analytics, CVaR/VaR helper functions, mean-variance, risk parity, and regime signals. *(Note: PyPI name `quantrisk` without hyphen returned 404; `quant-risk` is the live package.)* | General portfolio helper library; no option-book repricing, no regulatory backtest suite, and no shock adaptation lag analysis. |
| **quant-risk-engine** (`Quant-Enthusiasts`) | Python | https://github.com/Quant-Enthusiasts/quant-risk-engine | Community risk and pricing engine with Monte Carlo simulations, VaR/CVaR, and stochastic models for portfolios and derivatives. | General pricing/simulation toolkit rather than a controlled crisis-lag vs calm-period capital evaluation with pre-registered shock rules. |
| **vartests** (`rafa-rod`) | Python | https://github.com/rafa-rod/vartests | Dedicated statistical tests for quantile risk models: Kupiec, exact/mid-p/Poisson-binomial coverage, Christoffersen-Pelletier duration independence, Berkowitz tail test. | Statistical test suite only; no pricing engine, no forecasting models, no lag or capital-cost trade-off. |
| **VaR** (`ibaris/VaR`) | Python | https://github.com/ibaris/VaR | Historical, parametric, Monte Carlo, and parametric GARCH VaR, ES, CDaR, PELVE, and basic backtesting on stock returns. | Linear equity returns only; no yield curve or option repricing, no post-shock catch-up measurement or calm-period cost frontier. |
| **arch** (`bashtage/arch`) | Python | https://github.com/bashtage/arch | Econometric volatility models (GARCH, EGARCH, GJR-GARCH, EWMA) and volatility forecasting in Python. | Volatility modeling building block; no option pricing, portfolio book, or shock-lag vs capital evaluation. |
| **Riskfolio-Lib** | Python | https://github.com/dcajasn/Riskfolio-Lib | CVXPY-based portfolio optimization under VaR, CVaR, EVaR, CDaR, and other convex risk measures. | Portfolio optimization library; does not run nonlinear option-book crisis backtests or measure days-to-catch-up. |
| **rugarch** | R (CRAN) | https://cran.r-project.org/web/packages/rugarch/index.html | Univariate GARCH family estimation, rolling forecasts, `VaRTest` (Kupiec/Christoffersen), and `ESTest` (McNeil-Frey exceedance residuals). | Univariate return-series GARCH and standard backtests only; no multi-asset option repricing or lag-vs-cost frontier. (Useful as an independent R cross-check in Phase 7.) |
| **GAS** | R (CRAN) | https://cran.r-project.org/web/packages/GAS/index.html | Generalized Autoregressive Score models with `BacktestVaR` (Kupiec, Christoffersen, Dynamic Quantile) and ES evaluation. | Score-driven univariate/multivariate return models; no nonlinear option book or explicit days-to-catch-up vs calm-period cost metric. |
| **esback** | R (CRAN) | https://cran.r-project.org/web/packages/esback/index.html | Expected Shortfall backtests, including Bayer & Dimitriadis (2022) ES regression tests, McNeil-Frey exceedance residuals, and Nolde-Ziegel calibration tests. | ES hypothesis-testing library only; no pricing engine, no options portfolio, no lag-vs-cost evaluation. |
| **quarks** | R (CRAN) | https://cran.r-project.org/web/packages/quarks/index.html | Plain, age-weighted, volatility-weighted (EWMA/GARCH), and filtered historical simulation VaR/ES plus traffic-light and coverage backtests. | Linear return series only; no options repricing, no ML quantile model, and no days-to-catch-up vs calm-period capital comparison. |
| **PerformanceAnalytics** | R (CRAN) | https://cran.r-project.org/web/packages/PerformanceAnalytics/index.html | Standard historical, Gaussian, and Cornish-Fisher modified VaR and ES functions for return series. | Portfolio performance toolkit without dynamic regime-lag evaluation or nonlinear option repricing. |
| **QuantLib** | C++ / Python | https://github.com/lballabio/QuantLib | Production C++ quantitative finance library for yield curves, bonds, options, and Greeks. | Industrial pricing library, not a VaR/ES backtest or shock-responsiveness study. Late Alarm builds a small, self-contained C++20 pricer tailored to its portfolio and benchmarks it against Python. |

---

## 2. Papers and Regulatory Reports on Shock Responsiveness, Lag, and Procyclicality vs Capital Cost

### Margin Procyclicality, Responsiveness, and Calm-Period Cost

1. **CGFS Paper No. 36 (2010)** — *The role of margin requirements and haircuts in procyclicality*
   - Link: https://www.bis.org/publications/cgfs-paper-36-role-margin-requirements-and-haircuts-procyclicality
   - What it does: Reviews how margin and haircut models in secured lending and OTC derivatives amplify leverage in calm periods and force deleveraging in stress, and outlines countercyclical policy options.
   - How it differs: Policy study across market practices; no open-code model comparison or days-to-catch-up metric on a bank VaR/ES options book.

2. **Murphy, Vasios & Vause (2014)** — *An investigation into the procyclicality of risk-based initial margin models*, Bank of England Financial Stability Paper No. 29
   - Link: https://www.bankofengland.co.uk/financial-stability-paper/2014/an-investigation-into-the-procyclicality-of-risk-based-initial-margin-models
   - What it does: Defines quantitative measures of procyclicality (such as peak-to-trough margin ratios and short-horizon step changes) and shows how standard risk-based initial margin models spike in stress and fall in calm periods.
   - How it differs: Focuses on CCP initial margin procyclicality without publishing open code or evaluating days-to-catch-up vs calm-period capital on a bond-and-short-options book.

3. **Gurrola-Perez & Murphy (2015)** — *Filtered historical simulation Value-at-Risk models and their competitors*, Bank of England Working Paper No. 525
   - Link: https://www.bankofengland.co.uk/working-paper/2015/filtered-historical-simulation-value-at-risk-models-and-their-competitors
   - What it does: Analyses how EWMA/GARCH-filtered historical simulation transforms return distributions, improves conditional VaR responsiveness over unfiltered HS, and increases procyclicality.
   - How it differs: Conceptual and empirical central-bank working paper on linear series; no public code, no full-repricing options book, and no explicit days-to-catch-up vs calm-period capital trade-off chart.

4. **Murphy, Vasios & Vause (2016)** — *A comparative analysis of tools to limit the procyclicality of initial margin requirements*, Bank of England Staff Working Paper No. 597
   - Link: https://www.bankofengland.co.uk/working-paper/2016/a-comparative-analysis-of-tools-to-limit-the-procyclicality-of-initial-margin-requirements
   - What it does: Directly evaluates the trade-off between mitigating procyclicality and the cost of unnecessary overmargining during low-volatility periods across five anti-procyclicality tools in a simulation framework.
   - How it differs: Closest academic framing of the responsiveness-vs-calm-period-cost trade-off, but studies CCP anti-procyclicality overlays in a closed simulation rather than open-code VaR/ES model families on an options portfolio with rule-chosen historical shocks.

5. **Glasserman & Wu (2017 / 2018)** — *Persistence and Procyclicality in Margin Requirements*, OFR Working Paper 17-01 (*Management Science*, 2018)
   - Link: https://ideas.repec.org/p/ofr/wpaper/17-01.html *(Note: direct OFR PDF URL returned 404; verified via IDEAS/RePEc abstract.)*
   - What it does: Uses GARCH models and tail-decay analysis to quantify how much higher calm-period margin buffers must be to avoid procyclical spikes while preserving counterparty default protection when volatility is persistent and bursty.
   - How it differs: Theoretical/empirical margin-buffer paper on GARCH dynamics; no open-source code, no options repricing, and no multi-model days-to-catch-up comparison.

6. **ESMA (2018)** — *Guidelines on EMIR Anti-Procyclicality Margin Measures for Central Counterparties* (ESMA70-151-1496)
   - Link: https://www.esma.europa.eu/sites/default/files/library/esma70-151-1496_guidelines_on_ccp_apc_margin_measures.pdf *(Verified HTTP 200 PDF header.)*
   - What it does: Sets European supervisory standards for CCPs to monitor margin procyclicality and calibrate anti-procyclicality tools (25% buffer, 25% stressed-period weight, or 10-year lookback floor).
   - How it differs: Regulatory guideline for CCPs, not an empirical risk-model benchmark with code.

7. **BCBS, CPMI & IOSCO (2022)** — *Review of margining practices*
   - Link: https://www.bis.org/publications/review-margining-practices
   - What it does: Reviews initial and variation margin spikes during the March–April 2020 market turmoil, measuring margin model responsiveness, predictability, and liquidity strain across jurisdictions.
   - How it differs: Regulatory post-mortem using confidential supervisory survey data, not reproducible open code.

8. **BCBS, CPMI & IOSCO (2025)** — *Transparency and responsiveness of initial margin in centrally cleared markets – review and policy proposals*
   - Link: https://www.bis.org/publications/transparency-and-responsiveness-initial-margin-centrally-cleared-markets-review-and-policy-proposals
   - What it does: Sets ten final policy proposals (Jan 2025) on CCP initial margin responsiveness, procyclicality monitoring metrics, and transparency.
   - How it differs: Policy standard rather than an open empirical study comparing VaR/ES models on an options book.

### Filtered Historical Simulation, Model Lag, and Tail Backtesting

9. **Hull & White (1998)** — *Incorporating Volatility Updating into the Historical Simulation Method for Value-at-Risk*, *The Journal of Risk*, 1(1), 5–19
   - Link: https://doi.org/10.21314/JOR.1998.001 *(Metadata verified via Crossref API; publisher page on `risk.net` was blocked by a JavaScript bot challenge and could not be opened directly.)*
   - What it does: Introduces volatility-updated historical simulation by rescaling past returns using the ratio of current EWMA/GARCH volatility to past volatility, fixing historical simulation's slow reaction to volatility shifts.
   - How it differs: Introduces the method on FX and equity indices; does not measure days-to-catch-up vs calm-period capital on a rolling options portfolio or ship open code.

10. **Barone-Adesi, Giannopoulos & Vosper (1999)** — *VaR without correlations for portfolios of derivative securities*, *Journal of Futures Markets*, 19(5), 583–602
    - Link: https://ideas.repec.org/a/wly/jfutmk/v19y1999i5p583-602.html
    - What it does: Proposes GARCH-Filtered Historical Simulation with full option revaluation so nonlinear derivative portfolios are valued without linearization or explicit correlation matrices.
    - How it differs: Foundational FHS-for-options paper, but does not quantify adaptation lag (days to catch up) against calm-period capital across seven model families with open reproducible code.

11. **Pritsker (2001 / 2006)** — *The Hidden Dangers of Historical Simulation*, Federal Reserve FEDS 2001-27 and *Journal of Banking & Finance*, 30(2), 561–582
    - Links: https://www.federalreserve.gov/pubs/feds/2001/200127/200127abs.html and https://ideas.repec.org/a/eee/jbfina/v30y2006i2p561-582.html
    - What it does: Shows theoretically and empirically that standard historical simulation and age-weighted BRW are under-responsive to increases in conditional risk and react asymmetrically (jumping after losses, not after gains), while FHS responds faster.
    - How it differs: Directly motivates Late Alarm's shock-lag question, but uses closed research code and does not pair days-to-catch-up with calm-period capital cost across a bond-and-short-options book or ML quantile models.

12. **Engle & Manganelli (1999 / 2004)** — *CAViaR: Conditional Autoregressive Value at Risk by Regression Quantiles*, NBER Working Paper 7341 (*Journal of Business & Economic Statistics*, 22(4), 367–381)
    - Link: https://www.nber.org/papers/w7341
    - What it does: Models conditional quantiles directly via quantile regression rather than assuming a return distribution, enabling direct adaptive VaR dynamics.
    - How it differs: Econometric quantile-model paper on equity returns; no options repricing or lag-vs-calm-capital frontier.

13. **Bayer & Dimitriadis (2022)** — *Regression-Based Expected Shortfall Backtesting*, *Journal of Financial Econometrics* (arXiv:1801.04112)
    - Link: https://arxiv.org/abs/1801.04112 *(Oxford Academic DOI page returned 403; verified via arXiv preprint.)*
    - What it does: Develops Mincer-Zarnowitz-style regression backtests for Expected Shortfall (implemented in CRAN `esback`).
    - How it differs: Statistical test methodology for ES calibration, not a crisis-lag vs capital-cost benchmark.

14. **Acerbi & Székely (2014)** — *Back-Testing Expected Shortfall*, *Risk*, 27(12), 76–81
    - Link: *(MSCI document link could not be opened directly due to bot challenge validation; cited here for completeness because `risk-lab` and `tancredeg/var-backtesting` implement its $Z_2$ test.)*
    - What it does: Introduces model-free Expected Shortfall backtests ($Z_1, Z_2, Z_3$) to evaluate tail severity beyond VaR exception counts.
    - How it differs: Tail calibration test, not a shock-adaptation speed or calm-period cost benchmark.

---

## 3. Core Verdict: Does Something Already Do Late Alarm's Core Job?

**Core job of Late Alarm:** Measure how many days each risk model (HS, variance-covariance, EWMA, GARCH, FHS, Monte Carlo, and ML quantile) takes to catch up after rule-chosen market shocks, plot that lag against calm-period capital cost (with block-bootstrap uncertainty), evaluate both full repricing and delta-gamma on a rolling multi-asset portfolio with Treasuries and short index options, and cross-check in R — all in reproducible open code.

**Verdict:** **I couldn't find another** open-code project that does this full combination.

- The **closest open-code repos** are `tancredeg/var-backtesting` (measures crisis survival, Basel 1996 average capital charge, and peak-to-median procyclicality, but only on a linear 5-ETF book with no options, no FRTB MAR32/33, and no explicit days-to-catch-up metric) and `hossainyousuf751/risk-lab` (has both VaR/ES backtests and a static single-date option-book full-revaluation study, but no rolling options crisis backtest and no lag-vs-calm-period-capital trade-off).
- The **closest papers** are Murphy, Vasios & Vause (2016) on the procyclicality-vs-overmargining trade-off, Gurrola-Perez & Murphy (2015) on FHS responsiveness vs procyclicality, and Pritsker (2006) on historical simulation's under-responsiveness — none of which ship an open-source multi-model options-book benchmark with days-to-catch-up against calm-period capital.
- **Implication for Late Alarm:** Do not frame the project around Kupiec/Christoffersen/Basel backtests (many packages already do those). Keep the headline squarely on **days-to-catch-up after shocks vs calm-period capital cost on a rolling portfolio with short options (full repricing vs delta-gamma)**, and link `risk-lab`, `tancredeg/var-backtesting`, `vartests`, `rugarch`, `GAS`, and `esback` in the README.
