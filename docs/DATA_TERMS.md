# Data Terms and Regulatory Thresholds

Date read: 2026-12-28.

No market data files (CSV or ZIP) were downloaded, opened, or inspected while preparing this document. Every URL below was opened directly on 2026-12-28 unless marked otherwise.

---

## Summary Verdicts

| Source | (a) Scripted download | (b) Publish computed results | (c) Commit raw file to public repo | (d) Commit derived daily series | (e) Chart points on public web page |
|---|---|---|---|---|---|
| US Treasury daily par yield curve (`home.treasury.gov`) | Allowed | Allowed | Legally allowed (public domain), **blocked by repo rule** | Legally allowed; avoid to keep repo clean | Allowed |
| Cboe VIX daily history (`cdn.cboe.com` / `cdn-api.cboe.com`) | **Not allowed** without written consent | **Not allowed** without written consent (beyond narrow fair use) | **Not allowed** | **Not allowed** | **Not allowed** without signed license |
| Kenneth French daily factors (`mba.tuck.dartmouth.edu`) | Allowed (local user fetch) | Allowed (summary stats, charts, figures) | **Not allowed** | **Not allowed** (risks redistribution) | Allowed for summary/model charts; **not** raw daily factor series |
| Alternative: FRED `VIXCLS` (`fred.stlouisfed.org`) | Restricted (no scraping; API needs account; ML banned) | Ambiguous (Cboe copyright + ML ban) | **Not allowed** | **Not allowed** | Restricted (attribution + third-party copyright) |
| Alternative: Realized/filtered vol from French `Mkt-RF + RF` | Allowed (local user fetch) | Allowed | **Not allowed** | **Not allowed** | Allowed for summary/model charts |

**Key blocking finding:** Cboe's website terms and Use of Content policy prohibit storing, redistributing, creating derivative works from, or publishing Cboe index data without advance written approval and a signed license agreement. FRED's `VIXCLS` series does not solve this: it carries Cboe's third-party copyright notice, requires an account for API access, bans storing/caching/archiving, and explicitly bans using FRED content for machine learning. Late Alarm should **not** scrape or publish Cboe VIX data without a written Cboe license; use realized or filtered volatility computed from Kenneth French daily market returns instead (and label option prices clearly as model-priced using equity return volatility, not VIX).

---

## 1. US Treasury Daily Par Yield Curve Rates

- **Pages read (2026-12-28):**
  - Interest Rate Statistics: https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics
  - Yield Curve Methodology: https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology
  - Methodology Change Information Sheet: https://home.treasury.gov/policy-issues/financing-the-government/yield-curve-methodology-change-information-sheet
  - Interest Rates FAQs: https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/interest-rates-frequently-asked-questions
  - Developer Notice (XML and CSV changes): https://home.treasury.gov/developer-notice-xml-changes
  - Daily Treasury Rate Archives: https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/daily-treasury-rate-archives
  - Rates manifest JSON (metadata only, no rates): https://home.treasury.gov/api/rates/manifest.json
  - Site Policies and Notices: https://home.treasury.gov/subfooter/site-policies-and-notices
  - Privacy Policy: https://home.treasury.gov/subfooter/privacy-policy
  - `robots.txt`: https://home.treasury.gov/robots.txt
  - Federal Reserve H.15 footnotes (cross-check): https://www.federalreserve.gov/releases/h15/

### `robots.txt`
Exact contents of `https://home.treasury.gov/robots.txt`:
```text
User-agent: *
Allow: /

Sitemap: https://home.treasury.gov/sitemap.xml
```
All CSV, XML, and archive paths are allowed.

### Terms and Copyright
- `Site Policies and Notices` and `Privacy Policy` place no copyright or reuse restrictions on Treasury interest rate statistics.
- Under U.S. copyright law (17 U.S.C. § 105), works prepared by U.S. federal government employees as part of official duties are in the public domain in the United States. Do not imply Treasury endorsement (31 U.S.C. § 333).
- Quote from `treasury-yield-curve-methodology`:
  > "Treasury reserves the option to make changes to the yield curve as appropriate and in its sole discretion."
- Quote from `interest-rates-frequently-asked-questions`:
  > "Treasury recognizes that many researchers use the CMT rates to develop complex yield analyses and attempt to project these rates into the future."

### CSV URL Patterns and Earliest Year
- **Earliest year:** `1990` (confirmed in `developer-notice-xml-changes` Data Availability table and `manifest.json`).
- **Static yearly archive CSV pattern** (listed in `manifest.json` for 1990 through 2026; verified `HTTP 200` via `HEAD` on 1990 and 2025):
  `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-{YYYY}.csv`
- **Legacy yearly query CSV pattern** (verified `HTTP 200` via `HEAD` on 2025):
  `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{YYYY}/all?type=daily_treasury_yield_curve&field_tdr_date_value={YYYY}&page&_format=csv`
- Multi-year archive files also appear in `manifest.json` (for example `par-yield-curve-rates-1990-2023.csv` and `legacy-feeds/daily_treasury_yield_curve/csv/all/all.csv`).

### Columns and Maturity Start/Stop History
The nominal par yield curve publishes `Date` plus 14 constant-maturity tenors: `1 Mo`, `1.5 Mo`, `2 Mo`, `3 Mo`, `4 Mo`, `6 Mo`, `1 Yr`, `2 Yr`, `3 Yr`, `5 Yr`, `7 Yr`, `10 Yr`, `20 Yr`, and `30 Yr`. (Exact CSV header strings, such as `1.5 Mo` vs `1.5 Month`, were not inspected directly because CSV files were not opened; verify headers in the ingestion script once hypotheses are committed.)

| Maturity | Start / Stop Notes | Verification Status |
|---|---|---|
| `3 Mo`, `6 Mo`, `1 Yr`, `2 Yr`, `3 Yr`, `5 Yr`, `7 Yr`, `10 Yr` | Published from start of archive (January 1990) | Verified via Treasury Developer Notice / manifest (`1990` start) |
| `20 Yr` | Reinstated October 1, 1993; prior to May 20, 2020 re-introduction of the 20-year bond, Treasury used off-the-run bond composites as curve inputs | May 20, 2020 input note verified on `treasury-yield-curve-methodology`; Oct 1, 1993 inception from search result (verify in CSV after hypotheses) |
| `1 Mo` | Added July 31, 2001 | From search result; not directly verified in CSV (verify after hypotheses) |
| `30 Yr` | Discontinued February 18, 2002; resumed February 9, 2006 (gap of ~4 years; Treasury published 20-year extrapolation factors for that period) | Verified directly on `interest-rate-statistics` and Fed H.15 footnote 9 |
| `2 Mo` | Added October 16, 2018 (inaugural 8-week bill auction) | From Treasury note via search result; not directly verified in CSV (verify after hypotheses) |
| `4 Mo` | Added October 19, 2022 (inaugural 17-week bill auction; XML tag `BC_4MONTH`; CSV column appeared evening of Oct 18, 2022) | Verified directly on `developer-notice-xml-changes` |
| `1.5 Mo` | Added February 18, 2025 (inaugural 6-week bill auction; XML tag `BC_1_5MONTH`; CSV column appeared evening of Feb 14, 2025) | Verified directly on `developer-notice-xml-changes` |

### December 2021 Methodology Change
- On **December 6, 2021**, Treasury switched from a quasi-cubic Hermite spline (HS) to a monotone convex (MC) spline on bootstrapped instantaneous forward rates.
- Quote from `treasury-yield-curve-methodology`:
  > "The monotone convex method for deriving the official Treasury yield curve replaced the previous quasi-cubic hermite spline method as of December 6, 2021."
- Quote from `yield-curve-methodology-change-information-sheet`:
  > "All Treasury yield curve rates derived from yield curves that used the HS methodology - prior to implementation of the MC method in early December 2021 - remain official."
- Quote from `yield-curve-methodology-change-information-sheet`:
  > "The average differences between MC and HS CMT rates from October 1, 2020 to September 30, 2021 ranged from -0.1 to 0.5 basis points." (Standard deviations: 0.2 to 1.0 bps.)
- Historical pre-Dec 6, 2021 rates were **not** revised; series spanning December 2021 combine HS before Dec 6 and MC from Dec 6 onward.

### Bond-Equivalent Yields and Day Count
- **Yes — all rates are bond-equivalent yields.**
- Quote from `interest-rates-frequently-asked-questions`:
  > "CMT yields are read directly from the Treasury's daily par yield curve and represent 'bond equivalent yields' for securities that pay semiannual interest, which are expressed on a simple annualized basis."
- Quote from `interest-rates-frequently-asked-questions`:
  > "Yields on all Treasury securities are based on actual day counts on a 365- or 366-day year basis, not a 30/360 basis, and the yield curve is based on securities that pay semiannual interest."
- They are **not** effective annual yields (`APY = (1 + I/2)^2 - 1`) and **not** zero-coupon rates. Even tenors under 2 years are quoted on a semiannual bond-equivalent basis.

### Verdicts (US Treasury)
- **(a) Downloading by script:** Allowed. `robots.txt` permits `/`, and Treasury documents XML/CSV feeds for developers.
- **(b) Publishing results computed from it:** Allowed. Public domain federal data.
- **(c) Committing the raw file to a public repo:** Legally allowed, but **do not commit** under repo policy (`AGENT_RULES.md`: never commit raw data files). Download via script instead.
- **(d) Committing derived daily series:** Legally allowed; keep out of git to match repo policy unless needed for small reproducible test fixtures.
- **(e) Putting chart points on a public web page:** Allowed. Cite U.S. Department of the Treasury as source without implying endorsement.

---

## 2. Cboe VIX Daily History (`cdn.cboe.com` / `cdn-api.cboe.com`)

- **Pages read (2026-12-28):**
  - VIX Historical Data page: https://www.cboe.com/tradable-products/vix/vix-historical-data
  - Terms and Conditions for Use of Cboe Websites (Last Updated: November 16, 2022): https://www.cboe.com/terms
  - Use of Cboe Content: https://www.cboe.com/use-of-content
  - Global Disclaimers: https://www.cboe.com/global-disclaimers/
  - Copyright, Trademark & Patents: https://www.cboe.com/copyright
  - `robots.txt`: https://www.cboe.com/robots.txt (200), https://cdn.cboe.com/robots.txt (403), https://cdn-api.cboe.com/robots.txt (403)

### CSV URL Note
The VIX Historical Data page now links `https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv`. `HEAD` requests on `https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv` redirect to `cdn-api.cboe.com` and return `200`.

### `robots.txt`
- `https://www.cboe.com/robots.txt`:
  ```text
  User-Agent: *
  Disallow: /book/
  Disallow: /*market_statistics/volume_reports/
  ```
  Does not disallow `/tradable-products/vix/vix-historical-data`.
- `https://cdn.cboe.com/robots.txt`: `HTTP 403 Forbidden` (CloudFront/Cloudflare).
- `https://cdn-api.cboe.com/robots.txt`: `HTTP 403 Forbidden` (CloudFront/Cloudflare).

### Exact Quotes from Terms
- From `https://www.cboe.com/tradable-products/vix/vix-historical-data`:
  > "Cboe Volatility Index data is compiled for the convenience of site visitors and is furnished without responsibility for accuracy"
  > "© 2026 Cboe Exchange, Inc. All rights reserved."
- From `https://www.cboe.com/terms` (Section 2):
  > "You may view, print and download one copy of the Materials for your personal non-commercial use in connection with products and services offered by Cboe"
  > "You may not otherwise copy, reproduce, alter, store either in hard copy or in an electronic retrieval system, license, transmit, display, broadcast, create a derivative work"
  > "publish, rent, sublicense, distribute, or otherwise use in whole or in part in any other manner the Materials without Cboe's prior written consent except to the extent that such use constitutes 'fair use'"
- From `https://www.cboe.com/use-of-content`:
  > "In order to use any Cboe logo, data, photo/image or other content contained in Cboe websites (collectively 'Cboe Content'), you must receive approval in advance from Cboe."
  > "You are not approved to use Cboe Content until a license agreement has been signed by both you and Cboe."
- From `https://www.cboe.com/global-disclaimers/`:
  > "No data, values, or other content contained in this document ... may be modified, reverse-engineered, reproduced, or distributed in any form or by any means, or stored in a database or retrieval system, without the prior written permission of Cboe."

### What Cboe Allows
Only viewing, printing, and downloading **one copy** for personal non-commercial use in connection with Cboe products and services, with notices intact. Any broader storage, derivative work, display, publication, or distribution requires advance written approval (`permissions@cboe.com`) and a signed license agreement.

### Verdicts (Cboe VIX — Strict)
- **(a) Downloading by script:** **Not allowed** for a public automated pipeline. Terms restrict use to one personal copy and forbid storing in an electronic retrieval system; both CDN `robots.txt` URLs return `403 Forbidden`.
- **(b) Publishing results computed from it:** **Not allowed** without prior written consent. Terms prohibit creating derivative works or publishing/using Materials in any other manner without written consent (relying on fair use for a public portfolio project is uncertain and violates our strict respect-terms rule).
- **(c) Committing the raw file to a public repo:** **Not allowed.** Explicitly prohibited.
- **(d) Committing derived daily series:** **Not allowed.** Explicitly prohibits derivative works, storage in retrieval systems, and distribution.
- **(e) Putting chart points on a public web page:** **Not allowed** without a signed Cboe license agreement.

### Free Alternatives to Cboe VIX

#### Alternative A: FRED `VIXCLS` (Not recommended for Late Alarm)
- **Pages read (2026-12-28):**
  - Series page: https://fred.stlouisfed.org/series/VIXCLS
  - Legal Notices & Terms of Use: https://fred.stlouisfed.org/legal/
  - `robots.txt`: https://fred.stlouisfed.org/robots.txt
- **`robots.txt`:** `Crawl-delay: 1`; disallows `/graph/graph-landing.php`, `/graph/image.php`, `/graph/fredgraph.png`, `/searchresults`, `/fred-glance-widget.php`, `/seriesBeta`.
- **Series copyright note (`VIXCLS`):** Tagged `Copyrighted: Citation Required`. Notes:
  > "Copyright, 2016, Chicago Board Options Exchange, Inc. Reprinted with permission."
- **Why FRED `VIXCLS` still blocks Late Alarm:**
  1. **Third-party copyright ambiguity:** FRED's Summarized Terms III state `Copyrighted: Citation required` series may be published with attribution if no prohibited use occurs, **but** FRED's Full Terms Summary and FAQ #3 state:
     > "A copyright notice on a FRED series indicates other parties may have ownership rights, and you must contact the data owner to obtain permission for any use other than your own personal use."
  2. **Explicit machine-learning ban:** Summarized Terms II and API Prohibitions (k) prohibit using FRED content:
     > "in connection with the development or training of any software program or system or machine learning, including, but not limited to, large language models, deep learning, generative artificial intelligence"
     Late Alarm includes a machine-learning quantile risk model (Phase 4), so FRED data cannot be fed into that model.
  3. **No caching/archiving/redistribution:** Prohibitions (p) and API Prohibitions (l) forbid:
     > "Store, cache, or archive any portion of the FRED® Services or FRED® Content; provide any stored, cached, or archived portion ... to any third party"
  4. **Account requirement for API:** Automated downloads without scraping require a FRED API key (account sign-up), which is not approved in this automated run.

#### Alternative B: Realized / Conditional Equity Volatility from Kenneth French Daily Returns (Recommended)
- Compute daily volatility $\hat{\sigma}_t$ directly from Kenneth French's `Mkt-RF + RF` daily return series (for example, trailing 21-day realized volatility or an EWMA/GARCH volatility proxy, using only evening-before data $t-1$).
- **Terms:** Governed solely by Kenneth French's academic-use guidelines (Section 3 below): no Cboe data, no FRED terms, no ML prohibition, no account required.
- **Trade-off to state prominently in Late Alarm:** This removes market-implied forward-looking volatility (VIX). Option prices remain **model-priced** under Black-Scholes using backward-looking equity return volatility rather than market option implied volatility, which hides both the variance risk premium and volatility skew/term structure.
- *(Note: The U.S. Treasury Office of Financial Research Financial Stress Index on `financialresearch.gov` is U.S. federal public domain, with `robots.txt` allowing data paths, but it is a standardized stress z-score rather than an annualized volatility input for Black-Scholes.)*

---

## 3. Kenneth R. French Data Library — Daily Factors (`Mkt-RF`, `RF`)

- **Pages read (2026-12-28):**
  - Data Library main page: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html
  - U.S. Factors Details: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_factors.html
  - Developed Factors Details (contains explicit daily T-bill compounding definition): https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_3developed.html
  - `robots.txt`: https://mba.tuck.dartmouth.edu/robots.txt

### Exact Zip URLs
- **CSV zip** (verified `HTTP 200` via `HEAD`, 178,487 bytes):
  `https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip`
- **TXT zip** (linked on `data_library.html`):
  `https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_TXT.zip`

### `robots.txt`
`https://mba.tuck.dartmouth.edu/robots.txt` (`User-agent: *`) disallows `/mbapo/`, `/fao/`, `/campaign/`, `/pages/t98/` through `/pages/t05/`, `/pages/courses/feldberg/`, `/pages/faculty/Ron.Adner/`, and `/pages/faculty/Punam.Keller/`. It does **not** disallow `/pages/faculty/ken.french/`.

### Exact Quotes from Copyright and Use Policy
- From `https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html`:
  > "Gene Fama and I provide the data on this site for our academic colleagues. Since it is available, we allow others to use it as academics would, to produce summary statistics, charts, and figures."
  > "We do not allow redistribution of the data in any form, including in software that is distributed."
  > "You may use the data if your use is consistent with these guidelines. Please be forewarned that this permission may be rescinded in the future."
- Footer copyright notice on `data_library.html`: `Copyright 2026 Eugene F. Fama and Kenneth R. French`.

### Citation Note
No mandatory citation wording appears on `data_library.html`. `f-f_factors.html` cites:
> "See Fama and French, 1993, 'Common Risk Factors in the Returns on Stocks and Bonds,' Journal of Financial Economics, for a complete description of the factor returns."
Late Alarm should credit the Kenneth R. French Data Library (with URL) and cite Fama and French (1993).

### Units and Daily `RF` Definition
- **Coverage (`f-f_factors.html`):** Daily returns span July 1, 1926 through October 31, 2026 (updated monthly).
- **Columns:** `Date` (`YYYYMMDD`), `Mkt-RF`, `SMB`, `HML`, `RF` (with descriptive text header lines before the CSV table).
- **Units:** Expressed in **percentage points**, not decimals (e.g., `1.00` means 1.00% = `0.01`; divide by 100 before decimal math). *(Confirmed from secondary documentation; not directly opened in the ZIP file — verify on first scripted fetch after hypotheses are committed.)*
- **How `RF` daily is defined (`f-f_3developed.html`):**
  > "The daily T-bill return is the simple daily rate that, over the number of trading days compounds to 1-month T-bill rate."
  Equivalently, $(1 + r_{\text{day}})^N = 1 + r_{\text{month}}$ for $N$ trading days in that month (not linear division $r_{\text{month}}/N$).
- **Underlying `RF` source (`f-f_factors.html`):** One-month Treasury bill rate from Ibbotson Associates through May 2024, and from ICE BofA US 1-Month Treasury Bill Index starting June 2024.
- **CRSP format note (`data_library.html`):** Starting with the January 2025 data release, French switched from CRSP Legacy Format (FIZ) to Flat File Format 2.0 (CIZ).

### Verdicts (Kenneth French Data Library)
- **(a) Downloading by script:** **Allowed** for local research/reproduction runs. `robots.txt` permits `/pages/faculty/ken.french/`, and the download script lets each user pull directly from Dartmouth rather than redistributing data with the software.
- **(b) Publishing results computed from it:** **Allowed.** Terms explicitly permit producing `"summary statistics, charts, and figures"`.
- **(c) Committing the raw file to a public repo:** **Not allowed.** Explicitly prohibited (`"redistribution of the data in any form, including in software that is distributed"`).
- **(d) Committing derived daily series:** **Not allowed.** Publishing daily derived series that expose or let a reader reconstruct `Mkt-RF` or `RF` risks violating `"redistribution of the data in any form"`. Commit only code and aggregate summary tables.
- **(e) Putting chart points on a public web page:** **Allowed for summary and model-comparison charts; not for raw daily factor series.** Embed aggregate metrics (such as days-to-catch-up vs calm-period capital per model, or crisis-period summary comparisons), not the underlying daily factor values.

---

## 4. Basel Framework: MAR32 Backtesting Zones and MAR33 Expected Shortfall

Both official BIS pages opened cleanly on 2026-12-28 (no block).

### MAR32 — Backtesting Zones and Exceptions
- **Exact URL:** https://www.bis.org/committees/bcbs/basel-framework/standard/mar/32/inforce/2023-01-01/published/2020-03-27
- **Version effective date:** `01 Jan 2023` (Last update: `27 Mar 2020`, Status: `Current`)
- **`robots.txt` (`https://www.bis.org/robots.txt`):** Allows chapter pages under `/committees/bcbs/basel-framework/standard/mar/32/...` (only disallows `/committees/bcbs/basel-framework/standard/*/$` index routes and `/p/`, `/sites/default/files/`).

#### What Counts as an Exception / Outlier (`MAR32.3`–`MAR32.6`)
- `MAR32.3`: Evaluation covers 12 months (`"ie 250 trading days"`).
- `MAR32.4`–`MAR32.5`: Compares one-day VaR calibrated at the **99th percentile** against both actual P&L (APL) and hypothetical P&L (HPL).
- Quote from `MAR32.5`:
  > "An exception or an outlier occurs when either the actual loss or the hypothetical loss of the bank-wide trading book registered in a day of the backtesting period exceeds the corresponding daily VaR measure given by the model."
- Quote from `MAR32.5`:
  > "As per MAR99.8, exceptions for actual losses are counted separately from exceptions for hypothetical losses; the overall number of exceptions is the greater of these two amounts."
- Quote from `MAR32.5`:
  > "In the event either the P&L or the daily VaR measure is not available or impossible to compute, it will count as an outlier."
- `MAR32.6`: An outlier caused by a non-modellable risk factor (NMRF) may be disregarded only if the NMRF capital charge exceeds the full daily loss (not just loss minus VaR) and the supervisor does not object.

#### Backtesting Zones Table (`MAR32.8`–`MAR32.9`, Table 1)
Sample: **250 observations** at **99% one-day VaR**. Verbatim column header on the BIS page: `Backtesting dependent multiplier (to be added to any qualitative add-on per MAR33.44)`. *(Note: the BIS table cites `MAR33.44`, whereas the multiplier paragraph in current MAR33 is `MAR33.42`.)*

| Backtesting zone | Number of exceptions | Backtesting dependent multiplier | Implied backtesting add-on (multiplier - 1.50) |
|---|---:|---:|---:|
| Green | 0 | 1.50 | 0.00 |
| Green | 1 | 1.50 | 0.00 |
| Green | 2 | 1.50 | 0.00 |
| Green | 3 | 1.50 | 0.00 |
| Green | 4 | 1.50 | 0.00 |
| Amber | 5 | 1.70 | 0.20 |
| Amber | 6 | 1.76 | 0.26 |
| Amber | 7 | 1.83 | 0.33 |
| Amber | 8 | 1.88 | 0.38 |
| Amber | 9 | 1.92 | 0.42 |
| Red | 10 or more | 2.00 | 0.50 |

- `MAR32.10`–`MAR32.15`: Green zone generally triggers no backtesting add-on; Amber zone imposes the backtesting add-on from Table 1 (and may lead to model disallowance if severe integrity issues exist); Red zone automatically increases the multiplier or may disallow IMA use.
- **Trading desk level (`MAR32.18`–`MAR32.19`):** Desk-level one-day VaR is backtested at both 97.5% and 99%; a desk is moved to the standardised approach if it exceeds **12 exceptions at 99%** or **30 exceptions at 97.5%** over the most recent 12 months.

### MAR33 — Expected Shortfall at 97.5% and Multiplier
- **Exact URL:** https://www.bis.org/committees/bcbs/basel-framework/standard/mar/33/inforce/2023-01-01/published/2020-06-05
- **Version effective date:** `01 Jan 2023` (Last update: `05 Jun 2020`, Status: `Current`)
- **`MAR33.3`** (97.5% ES requirement, exact quote):
  > "In calculating ES, a bank must use a 97.5th percentile, one-tailed confidence level."
- **`MAR33.11`** (options non-linearity, exact quote):
  > "Banks' models must capture the non-linear price characteristics of options positions."
- **`MAR33.42`** (multiplier definition): Fixes base multiplication factor $m_c = 1.5$, plus a backtesting `"plus"` ranging from `0` to `0.5` determined by the maximum of APL and HPL exceptions at 99% daily VaR per `MAR32` (yielding total `1.50` to `2.00` before any qualitative add-on).
