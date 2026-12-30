#!/usr/bin/env Rscript
# Independent R check of backtests and GARCH(1,1) from HYPOTHESES.md.
# Usage: Rscript check.R <input_dir> <output_dir>

YIELD_COLS <- c("y3m", "y6m", "y1", "y2", "y3", "y5", "y7", "y10")
FACTOR_NAMES <- c("index", "vol", YIELD_COLS)
YIELD_VOL_FLOOR <- 1e-4 # 1 basis point on decimal par yields

xlogp <- function(count, prob) {
  if (count == 0) 0 else count * log(prob)
}

# Kupiec (1995) unconditional coverage likelihood-ratio test on binary hits.
kupiec_test <- function(hits, p = 0.01) {
  hits <- as.integer(hits)
  n <- length(hits)
  x <- sum(hits)
  phat <- x / n
  ll0 <- xlogp(n - x, 1 - p) + xlogp(x, p)
  ll1 <- xlogp(n - x, 1 - phat) + xlogp(x, phat)
  lr <- max(0, -2 * (ll0 - ll1))
  list(lr = lr, p = pchisq(lr, df = 1, lower.tail = FALSE))
}

# Christoffersen (1998) first-order Markov independence test on transitions.
christoffersen_ind <- function(hits) {
  hits <- as.integer(hits)
  n <- length(hits)
  if (n < 2L) return(list(lr = 0, p = 1))
  prev <- hits[-n]
  curr <- hits[-1L]
  n00 <- sum(prev == 0L & curr == 0L)
  n01 <- sum(prev == 0L & curr == 1L)
  n10 <- sum(prev == 1L & curr == 0L)
  n11 <- sum(prev == 1L & curr == 1L)
  n0 <- n00 + n01
  n1 <- n10 + n11
  if (n0 == 0L || n1 == 0L) return(list(lr = 0, p = 1))
  pi_all <- (n01 + n11) / (n0 + n1)
  pi0 <- n01 / n0
  pi1 <- n11 / n1
  ll0 <- xlogp(n00 + n10, 1 - pi_all) + xlogp(n01 + n11, pi_all)
  ll1 <- xlogp(n00, 1 - pi0) + xlogp(n01, pi0) +
    xlogp(n10, 1 - pi1) + xlogp(n11, pi1)
  lr <- max(0, -2 * (ll0 - ll1))
  list(lr = lr, p = pchisq(lr, df = 1, lower.tail = FALSE))
}

# Christoffersen (1998) joint conditional coverage test: LR_cc = LR_uc + LR_ind.
christoffersen_cc <- function(hits, p = 0.01) {
  uc <- kupiec_test(hits, p)
  ind <- christoffersen_ind(hits)
  lr <- uc$lr + ind$lr
  list(
    uc_lr = uc$lr, uc_p = uc$p,
    ind_lr = ind$lr, ind_p = ind$p,
    cc_lr = lr, cc_p = pchisq(lr, df = 2, lower.tail = FALSE)
  )
}

# Basel MAR32 traffic-light zone shares over full trailing 250-day windows:
# green = 0-4, amber = 5-9, red = 10+ exceptions.
basel_zones <- function(hits, window = 250L) {
  hits <- as.integer(hits)
  n <- length(hits)
  if (n < window) return(c(green = NA_real_, amber = NA_real_, red = NA_real_))
  cs <- c(0L, cumsum(hits))
  roll <- cs[(window + 1L):(n + 1L)] - cs[1L:(n - window + 1L)]
  c(
    green = mean(roll <= 4L),
    amber = mean(roll >= 5L & roll <= 9L),
    red = mean(roll >= 10L)
  )
}

# Amendment 1 ES ratio: total loss on days beating 97.5% VaR divided by
# 2.5% of the sum of ES forecasts over all forecast days.
es_ratio <- function(loss, var975, es975, tail_prob = 0.025) {
  beaten <- loss > var975
  sum(loss[beaten]) / (tail_prob * sum(es975))
}

# Daily factor moves from market.csv (first row has no move).
compute_moves <- function(market) {
  n <- nrow(market)
  moves <- matrix(0, nrow = n - 1L, ncol = length(FACTOR_NAMES))
  colnames(moves) <- FACTOR_NAMES
  moves[, "index"] <- log1p(market$ret[-1L])
  moves[, "vol"] <- diff(log(market$vol))
  for (col in YIELD_COLS) {
    moves[, col] <- diff(market[[col]])
  }
  list(dates = market$date[-1L], moves = moves)
}

# Vectorised GARCH(1,1) variance recursion on standardised squared moves z2 = r^2 / v_bar.
# Long-run variance = 1, h[1] = 1, h[k] = (1 - a - b) + a * z2[k-1] + b * h[k-1].
garch11_filter <- function(z2, alpha, beta) {
  w <- 1 - alpha - beta
  h_next <- as.numeric(stats::filter(w + alpha * z2, beta, method = "recursive", init = 1))
  n <- length(z2)
  list(h = c(1, h_next[-n]), h_fc = h_next[n])
}

# Fit zero-mean normal GARCH(1,1) with variance targeting on a single window r.
# Reparameterises (alpha, beta) as s = alpha + beta in [0, max_ab], w = alpha / s in [0, 1].
fit_garch11 <- function(r, is_yield = FALSE, max_ab = 0.999) {
  v_bar <- mean(r^2)
  if (!is.finite(v_bar) || v_bar <= 0) {
    return(list(
      alpha = 0, beta = 0, avg_ll = NA_real_,
      vol_forecast = if (is_yield) YIELD_VOL_FLOOR else 0
    ))
  }
  n <- length(r)
  z2 <- (r^2) / v_bar
  z2_lag <- z2[-n] - 1
  z2_tail <- z2[-1L]

  obj <- function(par) {
    s <- par[1L]
    w <- par[2L]
    a <- s * w
    b <- s * (1 - w)
    h <- garch11_filter(z2, a, b)$h
    0.5 * mean(log(h) + z2 / h)
  }

  grad <- function(par) {
    s <- par[1L]
    w <- par[2L]
    a <- s * w
    b <- s * (1 - w)
    h <- garch11_filter(z2, a, b)$h
    h_tail <- h[-1L]
    dh_da <- as.numeric(stats::filter(z2_lag, b, method = "recursive", init = 0))
    dh_db <- as.numeric(stats::filter(h[-n] - 1, b, method = "recursive", init = 0))
    d_nll_dh <- 0.5 * (1 / h_tail - z2_tail / (h_tail^2)) / n
    g_a <- sum(d_nll_dh * dh_da)
    g_b <- sum(d_nll_dh * dh_db)
    c(w * g_a + (1 - w) * g_b, s * (g_a - g_b))
  }

  # Multiple starts cover high-persistence, low-persistence, and near-ARCH peaks.
  starts <- list(
    c(0.95, 0.05 / 0.95),
    c(0.98, 0.10 / 0.98),
    c(0.85, 0.15 / 0.85),
    c(0.50, 0.50),
    c(0.20, 0.90),
    c(0.995, 0.02 / 0.995)
  )

  # Baseline constant-variance candidate (alpha = 0, beta = 0 => h = 1 => nll = 0.5).
  best_nll <- 0.5
  best_a <- 0
  best_b <- 0

  for (st in starts) {
    res <- tryCatch(
      optim(
        par = st, fn = obj, gr = grad, method = "L-BFGS-B",
        lower = c(0, 0), upper = c(max_ab, 1),
        control = list(factr = 1e4, maxit = 200)
      ),
      error = function(e) NULL
    )
    if (!is.null(res) && is.finite(res$value) && res$value < best_nll - 1e-12) {
      best_nll <- res$value
      best_a <- res$par[1L] * res$par[2L]
      best_b <- res$par[1L] * (1 - res$par[2L])
    }
  }

  if (best_a < 1e-12) {
    best_a <- 0
    best_b <- 0
    best_nll <- 0.5
  }

  filt <- garch11_filter(z2, best_a, best_b)
  avg_ll <- -0.5 * (log(2 * pi) + log(v_bar)) - best_nll
  vol_fc <- sqrt(v_bar * filt$h_fc)
  if (is_yield && vol_fc < YIELD_VOL_FLOOR) vol_fc <- YIELD_VOL_FLOOR

  list(alpha = best_a, beta = best_b, avg_ll = avg_ll, vol_forecast = vol_fc)
}

run_backtests <- function(forecasts, profit) {
  loss_by_date <- setNames(-profit$full, profit$date)
  pairs <- unique(forecasts[, c("model", "valuation")])
  pairs <- pairs[order(pairs$model, pairs$valuation), , drop = FALSE]
  rows <- vector("list", nrow(pairs))

  for (i in seq_len(nrow(pairs))) {
    m <- pairs$model[i]
    v <- pairs$valuation[i]
    sub <- forecasts[forecasts$model == m & forecasts$valuation == v, , drop = FALSE]
    sub <- sub[order(sub$date), , drop = FALSE]
    loss <- unname(loss_by_date[sub$date])
    if (any(is.na(loss))) stop(sprintf("Missing profit dates for %s/%s", m, v))

    hits99 <- as.integer(loss > sub$var99)
    cc <- christoffersen_cc(hits99, p = 0.01)
    bz <- basel_zones(hits99, window = 250L)
    esr <- es_ratio(loss, sub$var975, sub$es975, tail_prob = 0.025)

    rows[[i]] <- data.frame(
      model = m,
      valuation = v,
      days = length(hits99),
      beaten = sum(hits99),
      share = mean(hits99),
      kupiec_lr = cc$uc_lr,
      kupiec_p = cc$uc_p,
      ind_lr = cc$ind_lr,
      ind_p = cc$ind_p,
      cc_lr = cc$cc_lr,
      cc_p = cc$cc_p,
      basel_green = unname(bz["green"]),
      basel_amber = unname(bz["amber"]),
      basel_red = unname(bz["red"]),
      es_ratio = esr,
      stringsAsFactors = FALSE
    )
  }
  do.call(rbind, rows)
}

run_garch_grid <- function(moves, move_dates, window = 1000L, step = 21L, cores = 2L) {
  refit_idx <- seq.int(window + 1L, nrow(moves), by = step)
  fit_factor <- function(fname) {
    is_yield <- fname %in% YIELD_COLS
    col_vals <- moves[, fname]
    n_ref <- length(refit_idx)
    alpha <- numeric(n_ref)
    beta <- numeric(n_ref)
    avg_ll <- numeric(n_ref)
    vol_fc <- numeric(n_ref)
    for (k in seq_len(n_ref)) {
      idx <- refit_idx[k]
      r <- col_vals[(idx - window):(idx - 1L)]
      fit <- fit_garch11(r, is_yield = is_yield)
      alpha[k] <- fit$alpha
      beta[k] <- fit$beta
      avg_ll[k] <- fit$avg_ll
      vol_fc[k] <- fit$vol_forecast
    }
    data.frame(
      date = move_dates[refit_idx],
      factor = fname,
      alpha = alpha,
      beta = beta,
      avg_ll = avg_ll,
      vol_forecast = vol_fc,
      stringsAsFactors = FALSE
    )
  }
  parts <- parallel::mclapply(FACTOR_NAMES, fit_factor, mc.cores = cores)
  out <- do.call(rbind, parts)
  out[order(out$date, match(out$factor, FACTOR_NAMES)), , drop = FALSE]
}

# Third opinion using rugarch on 30 windows (3 spread-out refit dates x 10 factors).
run_rugarch_check <- function(moves, move_dates, r_garch, window = 1000L, step = 21L) {
  suppressPackageStartupMessages(library(rugarch))
  refit_idx <- seq.int(window + 1L, nrow(moves), by = step)
  pick <- unique(round(seq(1, length(refit_idx), length.out = 3)))
  chosen_idx <- refit_idx[pick]

  spec <- ugarchspec(
    variance.model = list(model = "sGARCH", garchOrder = c(1, 1), variance.targeting = TRUE),
    mean.model = list(armaOrder = c(0, 0), include.mean = FALSE),
    distribution.model = "norm"
  )

  rows <- list()
  for (idx in chosen_idx) {
    dt <- move_dates[idx]
    for (fname in FACTOR_NAMES) {
      is_yield <- fname %in% YIELD_COLS
      r <- moves[(idx - window):(idx - 1L), fname]
      # Scale by 1000 for numerical stability in rugarch solver, then rescale outputs back.
      scale_f <- if (sd(r) < 1e-2) 1000 else 1
      fit <- tryCatch(
        ugarchfit(spec, data = r * scale_f, solver = "hybrid"),
        error = function(e) NULL
      )
      if (is.null(fit) || convergence(fit) != 0) next
      cf <- coef(fit)
      a_pkg <- unname(cf["alpha1"])
      b_pkg <- unname(cf["beta1"])
      ll_pkg <- (likelihood(fit) + length(r) * log(scale_f)) / length(r)
      fc_pkg <- as.numeric(sigma(ugarchforecast(fit, n.ahead = 1))) / scale_f
      fc_pkg_fl <- if (is_yield) max(fc_pkg, YIELD_VOL_FLOOR) else fc_pkg

      ours <- r_garch[r_garch$date == dt & r_garch$factor == fname, , drop = FALSE]
      rows[[length(rows) + 1L]] <- data.frame(
        date = dt, factor = fname,
        d_alpha = abs(ours$alpha - a_pkg),
        d_beta = abs(ours$beta - b_pkg),
        d_avg_ll = abs(ours$avg_ll - ll_pkg),
        d_vol_fc = abs(ours$vol_forecast - fc_pkg_fl),
        hit_cap = (ours$alpha + ours$beta >= 0.9989) || (a_pkg + b_pkg > 0.999),
        stringsAsFactors = FALSE
      )
    }
  }
  do.call(rbind, rows)
}

# Compare r_tests against results.json (values in results.json are rounded to 4 sig figs).
compare_results_json <- function(r_tests, json_path) {
  if (!file.exists(json_path)) {
    cat("\nNo results.json found; skipping comparison.\n")
    return(invisible(NULL))
  }
  res <- jsonlite::fromJSON(json_path, simplifyVector = FALSE)
  models_json <- res$models

  metrics <- list(
    list(name = "days_beaten", col = "beaten", get = function(t) t$days_beaten),
    list(name = "share_beaten", col = "share", get = function(t) t$share_beaten),
    list(name = "kupiec_lr", col = "kupiec_lr", get = function(t) t$kupiec$ratio),
    list(name = "kupiec_p", col = "kupiec_p", get = function(t) t$kupiec$p),
    list(name = "ind_lr", col = "ind_lr", get = function(t) t$independence$ratio),
    list(name = "ind_p", col = "ind_p", get = function(t) t$independence$p),
    list(name = "cc_lr", col = "cc_lr", get = function(t) t$joint$ratio),
    list(name = "cc_p", col = "cc_p", get = function(t) t$joint$p),
    list(name = "basel_green", col = "basel_green", get = function(t) t$basel$green),
    list(name = "basel_amber", col = "basel_amber", get = function(t) t$basel$amber),
    list(name = "basel_red", col = "basel_red", get = function(t) t$basel$red),
    list(name = "es_ratio", col = "es_ratio", get = function(t) t$es_ratio)
  )

  keys <- paste(r_tests$model, r_tests$valuation)
  matched <- keys %in% names(models_json)
  if (!all(matched)) {
    warning("Missing keys in results.json: ", paste(keys[!matched], collapse = ", "))
  }

  cat(sprintf("\nComparison against results.json (%d/%d model-valuations matched):\n", sum(matched), length(keys)))
  cat(sprintf("  %-14s %12s %12s  %s\n", "quantity", "max|R-JSON|", "max|4sig-J|", "where"))

  for (m in metrics) {
    max_raw <- -1
    max_sig <- -1
    worst_key <- ""
    for (i in which(matched)) {
      k <- keys[i]
      r_val <- r_tests[[m$col]][i]
      j_val <- m$get(models_json[[k]]$tests)
      d_raw <- abs(r_val - j_val)
      d_sig <- abs(signif(r_val, 4) - j_val)
      if (d_raw > max_raw) {
        max_raw <- d_raw
        worst_key <- k
      }
      if (d_sig > max_sig) max_sig <- d_sig
    }
    cat(sprintf("  %-14s %12.4g %12.4g  (%s)\n", m$name, max_raw, max_sig, worst_key))
  }

  verdict_diffs <- character(0)
  verdict_checks <- list(
    list(name = "kupiec", col = "kupiec_p", get = function(t) isTRUE(t$kupiec$rejected)),
    list(name = "independence", col = "ind_p", get = function(t) isTRUE(t$independence$rejected)),
    list(name = "joint", col = "cc_p", get = function(t) isTRUE(t$joint$rejected))
  )
  for (i in which(matched)) {
    k <- keys[i]
    tj <- models_json[[k]]$tests
    for (vc in verdict_checks) {
      r_rej <- r_tests[[vc$col]][i] < 0.05
      j_rej <- vc$get(tj)
      if (!identical(r_rej, j_rej)) {
        verdict_diffs <- c(
          verdict_diffs,
          sprintf("%s %s: R=%s (p=%.4g) vs JSON=%s", k, vc$name, r_rej, r_tests[[vc$col]][i], j_rej)
        )
      }
    }
  }
  if (length(verdict_diffs) == 0L) {
    cat(sprintf("  Verdict differences (5%% level): none (%d compared).\n", 3L * sum(matched)))
  } else {
    cat("  Verdict differences (5% level):\n")
    for (line in verdict_diffs) cat("    ", line, "\n", sep = "")
  }
}

main <- function() {
  args <- commandArgs(trailingOnly = TRUE)
  if (length(args) != 2L) stop("Usage: Rscript check.R <input_dir> <output_dir>")
  in_dir <- args[1L]
  out_dir <- args[2L]
  dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

  t0 <- proc.time()[3L]
  market <- read.csv(file.path(in_dir, "market.csv"), stringsAsFactors = FALSE)
  profit <- read.csv(file.path(in_dir, "profit.csv"), stringsAsFactors = FALSE)
  forecasts <- read.csv(file.path(in_dir, "forecasts.csv"), stringsAsFactors = FALSE)

  r_tests <- run_backtests(forecasts, profit)
  write.csv(r_tests, file.path(out_dir, "r_tests.csv"), row.names = FALSE)

  mv <- compute_moves(market)
  r_garch <- run_garch_grid(mv$moves, mv$dates, window = 1000L, step = 21L, cores = 2L)
  write.csv(r_garch, file.path(out_dir, "r_garch.csv"), row.names = FALSE)

  rug <- run_rugarch_check(mv$moves, mv$dates, r_garch, window = 1000L, step = 21L)
  cat(sprintf(
    "\nrugarch third opinion (%d windows, %d near persistence cap):\n",
    nrow(rug), sum(rug$hit_cap)
  ))
  cat(sprintf(
    "  max |d_alpha|=%.6g  max |d_beta|=%.6g  max |d_avg_ll|=%.6g  max |d_vol_fc|=%.6g\n",
    max(rug$d_alpha), max(rug$d_beta), max(rug$d_avg_ll), max(rug$d_vol_fc)
  ))
  no_cap <- rug[!rug$hit_cap, , drop = FALSE]
  if (nrow(no_cap) > 0L) {
    cat(sprintf(
      "  excluding cap (%d windows): max |d_alpha|=%.6g  max |d_beta|=%.6g  max |d_avg_ll|=%.6g  max |d_vol_fc|=%.6g\n",
      nrow(no_cap), max(no_cap$d_alpha), max(no_cap$d_beta), max(no_cap$d_avg_ll), max(no_cap$d_vol_fc)
    ))
  }
  cat("  rugarch differences: persistence bound is <1 (not <=0.999), single-start solnp/hybrid solver, no 1 bp yield floor.\n")

  compare_results_json(r_tests, file.path(in_dir, "results.json"))
  cat(sprintf("\nCompleted in %.1f s.\n", proc.time()[3L] - t0))
}

if (sys.nframe() == 0L) main()
