#!/usr/bin/env Rscript
# Known-answer checks and deliberate formula-break checks for check.R.
# Usage: Rscript test.R

script_dir <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1L])))
source(file.path(script_dir, "check.R"))

assert_true <- function(cond, msg) {
  if (!isTRUE(cond)) stop(paste("FAIL:", msg), call. = FALSE)
}

assert_near <- function(actual, expected, tol = 1e-10, msg = "") {
  if (!is.finite(actual) || abs(actual - expected) > tol) {
    stop(sprintf("FAIL: %s (got %.12g, expected %.12g, tol %.3g)", msg, actual, expected, tol), call. = FALSE)
  }
}

# 1. Kupiec worked out by hand + Kupiec (1995) Table 2 non-rejection regions.
test_kupiec <- function(fn = kupiec_test) {
  # Hand calculation: T = 250, x = 10, p = 0.01 => phat = 0.04
  # LR = -2 * (240 * ln(0.99 / 0.96) + 10 * ln(0.01 / 0.04)) = 12.955490562359648
  hits <- c(rep(1L, 10L), rep(0L, 240L))
  res <- fn(hits, p = 0.01)
  hand_lr <- -2 * (240 * log(0.99 / 0.96) + 10 * log(0.01 / 0.04))
  hand_p <- pchisq(hand_lr, df = 1, lower.tail = FALSE)
  assert_near(res$lr, hand_lr, 1e-12, "Kupiec hand LR (T=250, x=10)")
  assert_near(res$p, hand_p, 1e-12, "Kupiec hand p-value (T=250, x=10)")
  assert_true(res$p < 0.05, "Kupiec T=250 x=10 should reject at 5%")

  # Edge case x = 0: T = 255, p = 0.01 => LR = -2 * 255 * ln(0.99)
  res0 <- fn(rep(0L, 255L), p = 0.01)
  assert_near(res0$lr, -2 * 255 * log(0.99), 1e-12, "Kupiec x=0 edge case")

  # Published example: Kupiec (1995), J. Derivatives 3(2), Table 2 (p = 0.01, 5% level):
  # T=255 accepts 1..6 (rejects 0, 7); T=510 accepts 2..10 (rejects 1, 11);
  # T=1000 accepts 5..16 (rejects 4, 17).
  check_bounds <- function(n, lo, hi) {
    assert_true(fn(c(rep(1L, lo - 1L), rep(0L, n - lo + 1L)), 0.01)$p < 0.05, sprintf("T=%d x=%d reject", n, lo - 1L))
    assert_true(fn(c(rep(1L, lo), rep(0L, n - lo)), 0.01)$p >= 0.05, sprintf("T=%d x=%d accept", n, lo))
    assert_true(fn(c(rep(1L, hi), rep(0L, n - hi)), 0.01)$p >= 0.05, sprintf("T=%d x=%d accept", n, hi))
    assert_true(fn(c(rep(1L, hi + 1L), rep(0L, n - hi - 1L)), 0.01)$p < 0.05, sprintf("T=%d x=%d reject", n, hi + 1L))
  }
  check_bounds(255L, 1L, 6L)
  check_bounds(510L, 2L, 10L)
  check_bounds(1000L, 5L, 16L)
}

# 2. Christoffersen (1998) independence & joint conditional coverage vs hand + rugarch::VaRTest.
test_christoffersen <- function(ind_fn = christoffersen_ind, cc_fn = christoffersen_cc) {
  # Construct T = 250 hit sequence with exact transition counts:
  # 4 pairs of consecutive hits separated by zeros -> x = 8, n11 = 4, n10 = 4, n01 = 4, n00 = 237.
  hits <- rep(0L, 250L)
  hits[c(10, 11, 50, 51, 100, 101, 200, 201)] <- 1L

  # Hand calculation on transitions: n00=237, n01=4, n10=4, n11=4 (N=249)
  pi_all <- 8 / 249
  pi0 <- 4 / 241
  pi1 <- 4 / 8
  ll0 <- 241 * log(1 - pi_all) + 8 * log(pi_all)
  ll1 <- 237 * log(1 - pi0) + 4 * log(pi0) + 4 * log(1 - pi1) + 4 * log(pi1)
  hand_ind_lr <- -2 * (ll0 - ll1)
  hand_uc_lr <- -2 * (242 * log(0.99 / (242 / 250)) + 8 * log(0.01 / (8 / 250)))
  hand_cc_lr <- hand_uc_lr + hand_ind_lr
  hand_cc_p <- pchisq(hand_cc_lr, df = 2, lower.tail = FALSE)

  ind <- ind_fn(hits)
  cc <- cc_fn(hits, p = 0.01)
  assert_near(ind$lr, hand_ind_lr, 1e-12, "Christoffersen LR_ind hand")
  assert_near(cc$cc_lr, hand_cc_lr, 1e-12, "Christoffersen LR_cc hand")
  assert_near(cc$cc_p, hand_cc_p, 1e-12, "Christoffersen p_cc hand")

  # Independent package cross-check: rugarch::VaRTest (implements Christoffersen 1998).
  suppressPackageStartupMessages(library(rugarch))
  actual <- ifelse(hits == 1L, -2, 0)
  var_line <- rep(-1, length(hits))
  vt <- rugarch::VaRTest(alpha = 0.01, actual = actual, VaR = var_line)
  assert_near(cc$uc_lr, vt$uc.LRstat, 1e-10, "Kupiec LR vs rugarch::VaRTest")
  assert_near(cc$cc_lr, vt$cc.LRstat, 1e-10, "Christoffersen LR_cc vs rugarch::VaRTest")
  assert_near(cc$cc_p, vt$cc.LRp, 1e-10, "Christoffersen p_cc vs rugarch::VaRTest")
}

# 3. Basel MAR32 zones: green 0-4, amber 5-9, red 10+ over trailing 250 days.
test_basel <- function(fn = basel_zones) {
  # Construct 253 days => 4 trailing 250-day windows with exact sums: 4, 5, 9, 10.
  # Start with 250 days having 4 hits at positions 5..8, then append:
  # day 251: +1 (sum=5), day 252: doesn't work with +4 in one day, so use 4 separate series.
  z4 <- fn(c(rep(1L, 4L), rep(0L, 246L)))
  z5 <- fn(c(rep(1L, 5L), rep(0L, 245L)))
  z9 <- fn(c(rep(1L, 9L), rep(0L, 241L)))
  z10 <- fn(c(rep(1L, 10L), rep(0L, 240L)))
  assert_near(z4["green"], 1, 1e-12, "4 exceptions is green")
  assert_near(z5["amber"], 1, 1e-12, "5 exceptions is amber")
  assert_near(z9["amber"], 1, 1e-12, "9 exceptions is amber")
  assert_near(z10["red"], 1, 1e-12, "10 exceptions is red")

  # Rolling window check: 251 days, day 1=0, days 2..5=1 (4 hits), day 251=1
  # Window 1 (1..250) has 4 hits (green), window 2 (2..251) has 5 hits (amber).
  h <- rep(0L, 251L)
  h[c(2, 3, 4, 5, 251)] <- 1L
  zr <- fn(h)
  assert_near(zr["green"], 0.5, 1e-12, "rolling green share")
  assert_near(zr["amber"], 0.5, 1e-12, "rolling amber share")
  assert_near(zr["red"], 0.0, 1e-12, "rolling red share")
}

# 4. Amendment 1 ES ratio, including strict inequality (loss == var975 is not beaten).
test_es_ratio <- function(fn = es_ratio) {
  loss <- c(2.0, 1.5, 1.0, 0.5, rep(0.0, 36L))
  var975 <- rep(1.0, 40L)
  es975 <- rep(1.75, 40L)
  # Only days 1 and 2 have loss > 1.0 (day 3 has loss == 1.0, NOT strictly larger).
  # Expected: (2.0 + 1.5) / (0.025 * 40 * 1.75) = 3.5 / 1.75 = 2.0.
  assert_near(fn(loss, var975, es975), 2.0, 1e-12, "ES ratio hand calculation")
}

# 5. GARCH(1,1) recursion equivalence, parameter recovery on known alpha/beta, and 1 bp floor.
test_garch <- function(filter_fn = garch11_filter, fit_fn = fit_garch11) {
  set.seed(20261228)
  n <- 5000L
  true_a <- 0.08
  true_b <- 0.88
  true_vbar <- 1e-4
  true_w <- true_vbar * (1 - true_a - true_b)

  eps <- rnorm(n)
  r <- numeric(n)
  h_true <- numeric(n)
  h_true[1L] <- true_vbar
  r[1L] <- sqrt(h_true[1L]) * eps[1L]
  for (t in 2:n) {
    h_true[t] <- true_w + true_a * r[t - 1L]^2 + true_b * h_true[t - 1L]
    r[t] <- sqrt(h_true[t]) * eps[t]
  }

  # Verify vectorised stats::filter matches explicit scalar loop on r[1:1000].
  r_win <- r[1:1000]
  v_bar <- mean(r_win^2)
  z2 <- r_win^2 / v_bar
  filt <- filter_fn(z2, true_a, true_b)
  h_loop <- numeric(1001L)
  h_loop[1L] <- 1
  for (k in 2:1001L) {
    h_loop[k] <- (1 - true_a - true_b) + true_a * z2[k - 1L] + true_b * h_loop[k - 1L]
  }
  assert_near(max(abs(filt$h - h_loop[1:1000])), 0, 1e-13, "filter vs loop h")
  assert_near(filt$h_fc, h_loop[1001L], 1e-13, "filter vs loop h_fc")

  # Recover known alpha and beta on simulated series.
  fit <- fit_fn(r, is_yield = FALSE)
  assert_true(abs(fit$alpha - true_a) < 0.025, sprintf("alpha recovery (got %.4f vs %.4f)", fit$alpha, true_a))
  assert_true(abs(fit$beta - true_b) < 0.025, sprintf("beta recovery (got %.4f vs %.4f)", fit$beta, true_b))
  assert_true(fit$alpha >= 0 && fit$beta >= 0 && fit$alpha + fit$beta <= 0.999 + 1e-12, "GARCH bounds")

  # Yield 1 bp floor applies to yield forecast only, not non-yield.
  tiny <- r_win * 1e-3 # sd ~ 1e-5 << 1e-4
  f_yld <- fit_fn(tiny, is_yield = TRUE)
  f_eq <- fit_fn(tiny, is_yield = FALSE)
  assert_near(f_yld$vol_forecast, 1e-4, 1e-15, "yield 1 bp floor applied")
  assert_true(f_eq$vol_forecast < 1e-4, "non-yield not floored")
}

expect_fail <- function(label, expr) {
  caught <- tryCatch(
    {
      force(expr)
      FALSE
    },
    error = function(e) TRUE
  )
  if (!caught) stop(sprintf("MUTATION ESCAPED: %s was not caught!", label), call. = FALSE)
  cat(sprintf("  [caught] %s\n", label))
}

cat("Running known-answer tests...\n")
test_kupiec()
test_christoffersen()
test_basel()
test_es_ratio()
test_garch()
cat("All known-answer tests passed.\n\nRunning deliberate formula-break checks...\n")

# Break 1: Kupiec missing factor of 2
expect_fail("kupiec_drop_factor_2", test_kupiec(fn = function(hits, p = 0.01) {
  r <- kupiec_test(hits, p)
  list(lr = r$lr / 2, p = pchisq(r$lr / 2, df = 1, lower.tail = FALSE))
}))

# Break 2: Christoffersen independence ignoring transitions (always 0)
expect_fail("christoffersen_ind_zero", test_christoffersen(
  ind_fn = function(hits) list(lr = 0, p = 1),
  cc_fn = christoffersen_cc
))

# Break 3: Christoffersen CC wrong degrees of freedom (df = 1 instead of 2)
expect_fail("christoffersen_cc_df1", test_christoffersen(
  ind_fn = christoffersen_ind,
  cc_fn = function(hits, p = 0.01) {
    r <- christoffersen_cc(hits, p)
    r$cc_p <- pchisq(r$cc_lr, df = 1, lower.tail = FALSE)
    r
  }
))

# Break 4: Basel green threshold off by one (<= 5 instead of <= 4)
expect_fail("basel_green_le5", test_basel(fn = function(hits, window = 250L) {
  cs <- c(0L, cumsum(as.integer(hits)))
  roll <- cs[(window + 1L):(length(hits) + 1L)] - cs[1L:(length(hits) - window + 1L)]
  c(green = mean(roll <= 5L), amber = mean(roll >= 6L & roll <= 9L), red = mean(roll >= 10L))
}))

# Break 5a: ES ratio using >= instead of strict >
expect_fail("es_non_strict_ineq", test_es_ratio(fn = function(loss, var975, es975, tail_prob = 0.025) {
  sum(loss[loss >= var975]) / (tail_prob * sum(es975))
}))

# Break 5b: ES ratio using beaten-days-only denominator (pre-amendment-1 reading)
expect_fail("es_beaten_days_denom", test_es_ratio(fn = function(loss, var975, es975, tail_prob = 0.025) {
  beaten <- loss > var975
  sum(loss[beaten]) / sum(es975[beaten])
}))

# Break 6a: GARCH recursion drops alpha * z2 (constant variance)
expect_fail("garch_drop_alpha_term", test_garch(
  filter_fn = function(z2, alpha, beta) list(h = rep(1, length(z2)), h_fc = 1),
  fit_fn = fit_garch11
))

# Break 6b: GARCH omits 1 bp yield volatility floor
expect_fail("garch_drop_yield_floor", test_garch(
  filter_fn = garch11_filter,
  fit_fn = function(r, is_yield = FALSE, max_ab = 0.999) fit_garch11(r, is_yield = FALSE, max_ab = max_ab)
))

cat("All 8 deliberate formula breaks caught.\n")
