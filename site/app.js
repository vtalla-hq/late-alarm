(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  // Verified values from results/results.json, results/method_check.json, and docs/RESULTS.md
  // that are not duplicated inside site/data.json. Never invent or approximate values here.
  const RESULTS_EXTRA = {
    h3P: 0.001953,
    h4KupiecP: 2.537e-41,
    h5ChangePct: -6.6,
    h6P: 0.25,
    h7GapPctPts: -0.0003,
    h7RangePctPts: [-0.025, 0.020],
    fhsShareDays1To20HighEnoughPct: 43,
    simCostCoverageLowPct: 68,
    simCostCoverageHighPct: 75
  };

  // Verified regulatory tests, ES ratios, equal-cost 95% ranges & per-turn equal-cost days from results/results.json
  const MODEL_TESTS = {
    "FHS full": {
      kupiecP: 0.05287,
      indepP: 0.04295,
      jointP: 0.01979,
      basel: { green: 77.7, amber: 22.3, red: 0.0 },
      esRatio: 1.01,
      beaten20d: 13,
      eqScale: 1.41,
      eqRange95: [1.0, 4.5],
      eqEach: [1, 1, 3, 11, 3, 0, 1, 1, 2, 1]
    },
    "GARCH full": {
      kupiecP: 1.307e-24,
      indepP: 0.01847,
      jointP: 1.055e-24,
      basel: { green: 35.4, amber: 56.6, red: 8.0 },
      esRatio: 1.73,
      beaten20d: 19,
      eqScale: 1.77,
      eqRange95: [0.9, 6.0],
      eqEach: [1, 1, 1, 11, 3, 0, 1, 1, 11, 1]
    },
    "ML full": {
      kupiecP: 2.709e-13,
      indepP: 0.1138,
      jointP: 7.234e-13,
      basel: { green: 53.1, amber: 37.1, red: 9.8 },
      esRatio: 1.80,
      beaten20d: 20,
      eqScale: 1.41,
      eqRange95: [1.2, 13.6],
      eqEach: [1, 0, 1, 26, 6, 1, 2, 1, 26, 1]
    },
    "EWMA full": {
      kupiecP: 1.763e-30,
      indepP: 0.1086,
      jointP: 7.051e-30,
      basel: { green: 25.4, amber: 66.9, red: 7.7 },
      esRatio: 1.79,
      beaten20d: 19,
      eqScale: 1.86,
      eqRange95: [1.3, 5.8],
      eqEach: [1, 1, 1, 6, 5, 1, 2, 1, 13, 1]
    },
    "MC full": {
      kupiecP: 1.301e-11,
      indepP: 1.269e-8,
      jointP: 1.05e-17,
      basel: { green: 61.6, amber: 24.0, red: 14.4 },
      esRatio: 1.29,
      beaten20d: 34,
      eqScale: 1.10,
      eqRange95: [60.0, 60.0],
      eqEach: [60, 60, 60, 60, 60, 60, 60, 60, 60, 60]
    },
    "VC delta": {
      kupiecP: 2.537e-41,
      indepP: 1.225e-9,
      jointP: 4.12e-48,
      basel: { green: 43.0, amber: 29.9, red: 27.2 },
      esRatio: 2.05,
      beaten20d: 39,
      eqScale: 1.45,
      eqRange95: [60.0, 60.0],
      eqEach: [60, 60, 60, 60, 60, 60, 60, 60, 60, 60]
    },
    "HS full": {
      kupiecP: 0.0005447,
      indepP: 0.001335,
      jointP: 1.474e-5,
      basel: { green: 71.3, amber: 23.2, red: 5.5 },
      esRatio: 1.05,
      beaten20d: 29,
      eqScale: 1.00,
      eqRange95: [60.0, 60.0],
      eqEach: [60, 60, 60, 60, 60, 60, 60, 60, 60, 60]
    }
  };

  // Verified per-turn metadata from results/results.json
  const TURN_META = {
    "1996-07-05": { riskRatio: 1.73, needed: 2.37, prior250: false },
    "1998-08-04": { riskRatio: 2.32, needed: 4.33, prior250: false },
    "2007-07-24": { riskRatio: 1.96, needed: 2.25, prior250: false },
    "2008-09-15": { riskRatio: 3.95, needed: 7.30, prior250: false },
    "2011-08-02": { riskRatio: 4.34, needed: 5.96, prior250: false },
    "2015-08-21": { riskRatio: 2.42, needed: 3.03, prior250: false },
    "2018-02-02": { riskRatio: 4.31, needed: 3.31, prior250: false },
    "2018-10-10": { riskRatio: 1.72, needed: 2.41, prior250: true },
    "2020-02-24": { riskRatio: 8.34, needed: 10.11, prior250: false },
    "2025-04-03": { riskRatio: 2.89, needed: 4.70, prior250: false }
  };

  const QUICK_TURN_DATES = ["2008-09-15", "2020-02-24", "2025-04-03", "2018-02-02"];

  const MODEL_ORDER = [
    "FHS full",
    "GARCH full",
    "ML full",
    "EWMA full",
    "MC full",
    "VC delta",
    "HS full"
  ];

  const MODEL_META = {
    "FHS full": {
      short: "FHS",
      full: "Filtered historical simulation (FHS)",
      explain: "Rescales the last 1,000 days of market moves to today’s GARCH volatility.",
      color: "#3B82F6",
      dash: "none",
      width: 2.6,
      shape: "circle"
    },
    "GARCH full": {
      short: "GARCH",
      full: "GARCH(1,1) normal model (GARCH)",
      explain: "Fits GARCH(1,1) volatility per factor and simulates normal moves with 1,000-day scaled correlation.",
      color: "#F59E0B",
      dash: "none",
      width: 2.0,
      shape: "triangle"
    },
    "ML full": {
      short: "ML",
      full: "Machine learning quantile trees (ML)",
      explain: "Gradient-boosted trees predicting portfolio loss directly from recent volatility and yields.",
      color: "#06B6D4",
      dash: "none",
      width: 2.0,
      shape: "diamond"
    },
    "EWMA full": {
      short: "EWMA",
      full: "Exponentially weighted moving average (EWMA)",
      explain: "Normal model whose covariance weights recent days more heavily (0.94 daily decay).",
      color: "#FB923C",
      dash: "7 4",
      width: 1.9,
      shape: "triangle"
    },
    "MC full": {
      short: "MC",
      full: "Monte Carlo Student-t (MC)",
      explain: "Simulates heavy-tailed Student-t (df = 5) moves from the last 500 days’ plain covariance.",
      color: "#64748B",
      dash: "6 4",
      width: 1.8,
      shape: "diamond"
    },
    "VC delta": {
      short: "VC",
      full: "Delta-normal variance-covariance (VC)",
      explain: "Textbook normal formula using first-order sensitivities only on the last 500 days.",
      color: "#64748B",
      dash: "2 3",
      width: 1.8,
      shape: "triangle"
    },
    "HS full": {
      short: "HS",
      full: "Plain historical simulation (HS)",
      explain: "Baseline that treats the last 500 days of market moves as equally likely.",
      color: "#94A3B8",
      dash: "none",
      width: 2.2,
      shape: "square"
    }
  };

  const state = {
    data: null,
    activeTurn: "avg", // "avg" or turn index 0..9
    visibleModels: new Set(["FHS full", "GARCH full", "ML full", "HS full"]),
    currentDay: 60,
    replayRaf: null,
    hasEnteredStrip: false,
    frontierMode: "raw", // "raw" | "equal"
    showWhiskers: true,
    selectedModel: "FHS full",
    matrixHighlightModel: null,
    sortCol: "late",
    sortDir: "asc",
    stripGeom: null,
    playheadRefs: null
  };

  const prefersReducedMotion = () =>
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const fmtInt = (n) => new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(n);
  const fmt1 = (n) => new Intl.NumberFormat("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(n);
  const fmt2 = (n) => n.toFixed(2);
  const fmtPct0 = (v) => `${Math.round(v * 100)}%`;
  const fmtPct1 = (v) => `${fmt1(v * 100)}%`;

  function fmtPVal(p) {
    if (p < 0.001) return "< 0.001";
    return p.toFixed(3);
  }

  function fmtDateShort(iso) {
    const [y, m, d] = iso.split("-").map(Number);
    const dt = new Date(Date.UTC(y, m - 1, d));
    return new Intl.DateTimeFormat("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
      timeZone: "UTC"
    }).format(dt);
  }

  function svgEl(tag, attrs = {}, text = null) {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      el.setAttribute(k, String(v));
    }
    if (text !== null) el.textContent = text;
    return el;
  }

  function showLoadError(message) {
    const errBox = document.getElementById("load-error");
    const errMsg = document.getElementById("load-error-msg");
    const appContent = document.getElementById("app-content");
    const sub = document.getElementById("finding-sub");
    if (errMsg) errMsg.textContent = message;
    if (errBox) errBox.hidden = false;
    if (appContent) appContent.hidden = true;
    if (sub) sub.textContent = "Data unavailable.";
  }

  // ---- Header & Hero KPIs ----
  function populateHeader(data) {
    const s = data.sample;
    const hs = data.models["HS full"];
    const fhs = data.models["FHS full"];
    const costDropPct = Math.round((1 - fhs.cost / hs.cost) * 100);
    const firstYear = s.first_forecast.slice(0, 4);
    const endYear = s.data_end.slice(0, 4);
    const fhsMissed = Math.round(fhs.late.stuck * s.turns);
    const hsMissed = Math.round(hs.late.stuck * s.turns);
    const hsAllShocksCaught =
      typeof hs.missed_after_all_shocks === "number"
        ? Math.round((1 - hs.missed_after_all_shocks) * s.shocks)
        : null;
    const fhsAllDaysCost = fhs.worked_out_later?.cost_all_days;
    const hsAllDaysCost = hs.worked_out_later?.cost_all_days;
    const fhsDailyMove = fhs.worked_out_later?.average_daily_change;
    const hsDailyMove = hs.worked_out_later?.average_daily_change;

    document.getElementById("sample-scope").textContent =
      `${fmtInt(s.forecast_days)} forecast days (${firstYear}–${endYear})`;

    document.getElementById("headline").textContent =
      `A standard risk model never caught up after a lasting market shock. A faster one did, and held ${costDropPct}% less on calm days.`;

    const allShocksNote =
      hsAllShocksCaught !== null
        ? ` Over all ${s.shocks} shocks it caught up in ${hsAllShocksCaught}.`
        : "";

    document.getElementById("finding-lead").textContent =
      `Every evening, a bank estimates how much its holdings could lose on a bad day (99% VaR). We tested seven risk models on US Treasury notes, stocks, and short model-priced index puts from ${firstYear} to ${endYear}. In the ${s.turns} shocks where risk stayed high, plain historical simulation never reached 80% of the level those weeks needed within 60 trading days.${allShocksNote} Filtered historical simulation caught up in at least ${fmt1(fhs.late.mean)} trading days on average (median ${fmtInt(fhs.late.median)}) while holding ${costDropPct}% less on calm days.`;

    const allDaysClause =
      typeof fhsAllDaysCost === "number" && typeof hsAllDaysCost === "number"
        ? ` Over all days the two can’t be told apart (FHS ${fmt2(fhsAllDaysCost)}, HS ${fmt2(hsAllDaysCost)}, worked out after the results), because FHS holds more in stress.`
        : "";
    const jumpyClause =
      typeof fhsDailyMove === "number" && typeof hsDailyMove === "number"
        ? ` Daily churn: FHS moves ${fmtPct1(fhsDailyMove)}/day vs ${fmtPct1(hsDailyMove)}/day for HS.`
        : "";

    document.getElementById("finding-sub").textContent =
      `Calm days: ${fmt2(hs.cost)} per 100 of notional for HS, ${fmt2(fhs.cost)} for FHS.${allDaysClause}${jumpyClause}`;

    document.getElementById("kpi-hs-late").textContent = "60+ days";
    document.getElementById("kpi-hs-meta").textContent =
      `${hsMissed}/${s.turns} missed, calm VaR ${fmt2(hs.cost)}`;
    document.getElementById("kpi-fhs-late").textContent = `≥ ${fmt1(fhs.late.mean)} days`;
    document.getElementById("kpi-fhs-meta").textContent =
      `median ${fmtInt(fhs.late.median)}d, ${fhsMissed}/${s.turns} missed, calm ${fmt2(fhs.cost)}`;
    document.getElementById("kpi-gap-val").textContent = `-${costDropPct}% calm`;
    if (typeof fhsAllDaysCost === "number" && typeof hsAllDaysCost === "number" && typeof fhsDailyMove === "number") {
      document.getElementById("kpi-gap-meta").textContent =
        `all days ${fmt2(fhsAllDaysCost)} vs ${fmt2(hsAllDaysCost)}, move ${fmtPct1(fhsDailyMove)}/d`;
    }

    const hsBeforePct = Math.round(hs.path[0] * 100);
    const hsDay60Pct = Math.round(hs.path[hs.path.length - 1] * 100);
    document.getElementById("catchup-intro").textContent =
      `After each of the ${s.turns} lasting turns, we computed in hindsight the 99% VaR level the first 20 trading days needed. A model catches up when it first reaches 80% of that level. On the 10-turn average, HS starts at ${hsBeforePct}% and reaches only ${hsDay60Pct}% sixty trading days on. Pick any crisis turn to replay its exact catch-up timeline.`;

    document.getElementById("catchup-footnote").textContent =
      `Faster models ease back after day 10 to 20 as markets calm down. The 10-turn average curve crosses 80% early because FHS spiked past it in some turns; counted turn by turn, FHS averaged at least ${fmt1(fhs.late.mean)} days (95% range ${fmt1(fhs.late.range95[0])} to ${fmt1(fhs.late.range95[1])}, median ${fmtInt(fhs.late.median)}, ${fhsMissed} turn capped at 60) and stood at ≥80% on ${RESULTS_EXTRA.fhsShareDays1To20HighEnoughPct}% of days 1–20 (worked out after the results).`;

    document.getElementById("models-table-caption").textContent =
      `Headline results across ${s.turns} market turns and ${fmtInt(s.calm_days)} calm days (out of ${fmtInt(s.forecast_days)} forecast days, ${firstYear} to ${endYear}). In simulated markets, the 95% calm-cost ranges held the truth only ${RESULTS_EXTRA.simCostCoverageLowPct}% to ${RESULTS_EXTRA.simCostCoverageHighPct}% of the time.`;

    const meta = data.made_from;
    document.getElementById("footer-meta").textContent =
      `Not investment advice. Telemetry loaded from site/data.json (commit ${meta.commit}, run ${meta.date}, forecasts ${s.first_forecast} to ${s.data_end}).`;
  }

  // ---- Console Controls (Turn Selector + Quick Presets + 7 Model Toggles) ----
  function buildConsoleControls(data) {
    const sel = document.getElementById("turn-select");
    sel.replaceChildren();
    const avgOpt = document.createElement("option");
    avgOpt.value = "avg";
    avgOpt.textContent = "10-Turn Average (Day -5 to +60)";
    sel.appendChild(avgOpt);

    data.turns.forEach((iso, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      const tm = TURN_META[iso];
      opt.textContent = tm ? `${iso} (${tm.riskRatio.toFixed(2)}× risk jump)` : iso;
      sel.appendChild(opt);
    });

    const quickBox = document.getElementById("quick-turns");
    quickBox.replaceChildren();
    const makeTurnChip = (val, label) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip-btn";
      btn.dataset.turnVal = String(val);
      btn.setAttribute("aria-pressed", String(state.activeTurn === val));
      btn.textContent = label;
      btn.addEventListener("click", () => selectTurn(val));
      quickBox.appendChild(btn);
    };
    makeTurnChip("avg", "10-Turn Avg");
    for (const iso of QUICK_TURN_DATES) {
      const idx = data.turns.indexOf(iso);
      if (idx !== -1) makeTurnChip(idx, iso);
    }

    renderModelToggleChips();
  }

  function renderModelToggleChips() {
    const box = document.getElementById("model-toggles");
    box.replaceChildren();

    const allOn = state.visibleModels.size === MODEL_ORDER.length;
    const allBtn = document.createElement("button");
    allBtn.type = "button";
    allBtn.className = "chip-btn";
    allBtn.setAttribute("aria-pressed", String(allOn));
    allBtn.textContent = allOn ? "Core 4" : "All 7";
    allBtn.addEventListener("click", () => {
      if (state.visibleModels.size === MODEL_ORDER.length) {
        state.visibleModels = new Set(["FHS full", "GARCH full", "ML full", "HS full"]);
      } else {
        state.visibleModels = new Set(MODEL_ORDER);
      }
      renderModelToggleChips();
      renderReplayScope();
    });
    box.appendChild(allBtn);

    for (const key of MODEL_ORDER) {
      const meta = MODEL_META[key];
      const on = state.visibleModels.has(key);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip-btn chip-model";
      btn.setAttribute("aria-pressed", String(on));
      btn.title = `${on ? "Hide" : "Show"} ${meta.full}`;

      const dot = document.createElement("span");
      dot.className = "chip-dot";
      dot.style.background = meta.color;
      dot.setAttribute("aria-hidden", "true");

      btn.append(dot, document.createTextNode(meta.short));
      btn.addEventListener("click", () => {
        if (state.visibleModels.has(key) && state.visibleModels.size > 1) {
          state.visibleModels.delete(key);
        } else {
          state.visibleModels.add(key);
        }
        renderModelToggleChips();
        renderReplayScope();
      });
      box.appendChild(btn);
    }
  }

  function selectTurn(val, scrollIntoView = false) {
    stopReplay();
    state.activeTurn = val === "avg" ? "avg" : Number(val);
    const sel = document.getElementById("turn-select");
    sel.value = String(state.activeTurn);

    document.querySelectorAll("#quick-turns .chip-btn").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(btn.dataset.turnVal === String(state.activeTurn)));
    });

    const scrubber = document.getElementById("day-scrubber");
    if (state.activeTurn === "avg") {
      scrubber.min = "-5";
      scrubber.max = "60";
    } else {
      scrubber.min = "0";
      scrubber.max = "60";
      if (state.currentDay < 0) state.currentDay = 0;
    }

    document.querySelectorAll("#turn-matrix-body tr").forEach((tr) => {
      tr.classList.toggle("is-active-turn", tr.dataset.turnIdx === String(state.activeTurn));
    });

    renderReplayScope();
    if (scrollIntoView) {
      document.getElementById("replay").scrollIntoView({
        behavior: prefersReducedMotion() ? "auto" : "smooth",
        block: "start"
      });
    }
  }

  // ---- 1. Shock Replay Console SVG + Live Telemetry Rail ----
  function findFirstCrossDay(path, threshold = 0.8) {
    for (let i = 5; i < path.length; i++) {
      if (path[i] >= threshold) return i - 5;
    }
    return null;
  }

  function updateReplayDayUI(day) {
    const minDay = state.activeTurn === "avg" ? -5 : 0;
    const clamped = Math.max(minDay, Math.min(60, day));
    state.currentDay = clamped;

    const scrubber = document.getElementById("day-scrubber");
    if (Number(scrubber.value) !== clamped) scrubber.value = String(clamped);

    const dayLabel = clamped === 0 ? "Day 0 (Shock)" : clamped < 0 ? `Day ${clamped}` : `Day +${clamped}`;
    document.getElementById("scrubber-readout").textContent = dayLabel;
    document.getElementById("rail-day-badge").textContent = dayLabel;

    // Update SVG playhead directly without reallocating nodes
    if (state.playheadRefs && state.stripGeom) {
      const { xOf, yOf } = state.stripGeom;
      const px = xOf(clamped);
      state.playheadRefs.line.setAttribute("x1", px);
      state.playheadRefs.line.setAttribute("x2", px);
      if (state.activeTurn === "avg") {
        const idx = clamped + 5;
        for (let i = 0; i < state.playheadRefs.dots.length; i++) {
          const item = state.playheadRefs.dots[i];
          item.el.setAttribute("cx", px);
          item.el.setAttribute("cy", yOf(item.path[idx]));
        }
      }
    }

    updateTelemetryRail(clamped);
  }

  function updateTelemetryRail(day) {
    const titleEl = document.getElementById("rail-context-title");
    const metaEl = document.getElementById("rail-turn-meta");
    const listEl = document.getElementById("rail-list");
    const noteEl = document.getElementById("rail-note");
    const visibleList = MODEL_ORDER.filter((k) => state.visibleModels.has(k));

    if (state.activeTurn === "avg") {
      titleEl.textContent = "10-Turn Average";
      metaEl.hidden = true;
      metaEl.replaceChildren();
      listEl.replaceChildren();

      const idx = day + 5;
      for (const key of visibleList) {
        const m = state.data.models[key];
        const meta = MODEL_META[key];
        const val = m.path[idx];
        const cross = findFirstCrossDay(m.path, 0.8);
        const isLatched = val >= 0.8;
        const neverCaught = m.late.mean >= 60;

        const li = document.createElement("li");
        li.className = "rail-row";
        li.dataset.status = isLatched ? "latched" : neverCaught ? "missed" : "waiting";

        const dot = document.createElement("span");
        dot.className = "chip-dot";
        dot.style.background = meta.color;
        dot.setAttribute("aria-hidden", "true");

        const mid = document.createElement("div");
        const name = document.createElement("div");
        name.className = "rail-row-label mono";
        name.textContent = meta.short;
        const sub = document.createElement("div");
        sub.className = "rail-row-sub mono tnum";
        sub.textContent = neverCaught
          ? "60+ late (0/10)"
          : `≥${fmt1(m.late.mean)}d avg, med ${fmtInt(m.late.median)}d`;
        mid.append(name, sub);

        const right = document.createElement("div");
        right.className = "rail-row-val mono tnum";
        right.textContent = `${fmtPct0(val)} needed`;
        const tag = document.createElement("span");
        tag.className = "rail-row-tag";
        if (isLatched) {
          tag.classList.add("tag-latched");
          tag.textContent = cross !== null ? `LATCHED (+${cross}d)` : "LATCHED ≥80%";
        } else if (neverCaught) {
          tag.classList.add("tag-missed");
          tag.textContent = "NEVER ≥80%";
        } else if (m.share_beaten > 0.02) {
          tag.classList.add("tag-low");
          tag.textContent = `TOO LOW (${fmtPct1(m.share_beaten)})`;
        } else {
          tag.classList.add("tag-waiting");
          tag.textContent = "BELOW 80%";
        }
        right.appendChild(tag);

        li.append(dot, mid, right);
        listEl.appendChild(li);
      }
      noteEl.textContent =
        "Values show mean 99% VaR divided by the first 20 days’ hindsight needed level across all 10 lasting turns.";
    } else {
      const turnIdx = state.activeTurn;
      const iso = state.data.turns[turnIdx];
      const tm = TURN_META[iso];
      titleEl.textContent = `Crisis ${iso}`;
      metaEl.hidden = false;
      metaEl.replaceChildren();
      if (tm) {
        const c1 = document.createElement("div");
        c1.innerHTML = `Risk jump<strong>${tm.riskRatio.toFixed(2)}×</strong>`;
        const c2 = document.createElement("div");
        c2.innerHTML = `Needed VaR<strong>${tm.needed.toFixed(2)} / 100</strong>`;
        metaEl.append(c1, c2);
      }

      listEl.replaceChildren();
      for (const key of visibleList) {
        const m = state.data.models[key];
        const meta = MODEL_META[key];
        const catchDay = m.late.each[turnIdx];
        const eqDay = MODEL_TESTS[key].eqEach[turnIdx];
        const censored = catchDay >= 60;
        const latchedNow = !censored && day >= catchDay;

        const li = document.createElement("li");
        li.className = "rail-row";
        li.dataset.status = latchedNow ? "latched" : censored ? "missed" : "waiting";

        const dot = document.createElement("span");
        dot.className = "chip-dot";
        dot.style.background = meta.color;
        dot.setAttribute("aria-hidden", "true");

        const mid = document.createElement("div");
        const name = document.createElement("div");
        name.className = "rail-row-label mono";
        name.textContent = meta.short;
        const sub = document.createElement("div");
        sub.className = "rail-row-sub mono tnum";
        sub.textContent = eqDay >= 60 ? "equal-cost: 60+" : `equal-cost: day +${eqDay}`;
        mid.append(name, sub);

        const right = document.createElement("div");
        right.className = "rail-row-val mono tnum";
        right.textContent = censored ? "60+ days" : `Day +${catchDay}`;
        const tag = document.createElement("span");
        tag.className = "rail-row-tag";
        if (censored) {
          tag.classList.add("tag-missed");
          tag.textContent = "CENSORED 60+";
        } else if (latchedNow) {
          tag.classList.add("tag-latched");
          tag.textContent = "ALARM LATCHED";
        } else {
          tag.classList.add("tag-waiting");
          tag.textContent = `SILENT (${catchDay - day}d left)`;
        }
        right.appendChild(tag);

        li.append(dot, mid, right);
        listEl.appendChild(li);
      }

      const flagNote = tm && tm.prior250
        ? " Flagged: bigger fall within 60d (*), plus another turn within 250d prior (†)."
        : " Flagged: a bigger single-day fall occurred within 60d (*).";
      noteEl.textContent =
        `Exact catch-up days from site/data.json. Per-turn daily paths are omitted under market-data redistribution terms.${flagNote}`;
    }
  }

  function renderReplayScope() {
    const stage = document.getElementById("strip-stage");
    const svg = document.getElementById("strip-svg");
    if (!stage || !svg || !state.data) return;

    svg.removeAttribute("width");
    const width = Math.max(280, Math.floor(stage.getBoundingClientRect().width - 12));
    const compact = width < 500;
    const visibleList = MODEL_ORDER.filter((k) => state.visibleModels.has(k));

    if (state.activeTurn === "avg") {
      renderAverageScope(svg, width, compact, visibleList);
    } else {
      renderSingleTurnTimeline(svg, width, compact, visibleList, state.activeTurn);
    }
    updateReplayDayUI(state.currentDay);
  }

  function renderAverageScope(svg, width, compact, visibleList) {
    const height = compact ? 275 : 300;
    const pad = {
      top: 32,
      right: compact ? 14 : 84,
      bottom: 42,
      left: compact ? 42 : 52
    };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const xMin = -5;
    const xMax = 60;
    const yMin = 0;
    const yMax = 1.05;

    const xOf = (d) => pad.left + ((d - xMin) / (xMax - xMin)) * plotW;
    const yOf = (v) => pad.top + (1 - (v - yMin) / (yMax - yMin)) * plotH;
    state.stripGeom = { xOf, yOf, pad, width, height };

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", String(width));
    svg.setAttribute("height", String(height));
    svg.replaceChildren();

    // Days 1-20 yardstick band
    const x1 = xOf(1);
    const x20 = xOf(20);
    svg.appendChild(svgEl("rect", {
      x: x1,
      y: pad.top,
      width: Math.max(2, x20 - x1),
      height: plotH,
      fill: "rgba(59, 130, 246, 0.08)"
    }));
    svg.appendChild(svgEl("text", {
      x: compact ? xOf(11) : (x1 + x20) / 2,
      y: pad.top - 10,
      "text-anchor": "middle",
      "font-size": "11",
      "font-family": "var(--font-mono)",
      fill: "#8FA3BD"
    }, compact ? "Days 1–20" : "Days 1–20 yardstick"));

    // Horizontal gridlines
    const yTicks = [0, 0.2, 0.4, 0.6, 0.8, 1.0];
    for (const tv of yTicks) {
      const ty = yOf(tv);
      if (tv !== 0.8) {
        svg.appendChild(svgEl("line", {
          x1: pad.left,
          x2: width - pad.right,
          y1: ty,
          y2: ty,
          stroke: tv === 0 ? "#2D3E57" : "#172130",
          "stroke-width": tv === 0 ? "1.2" : "1"
        }));
      }
      svg.appendChild(svgEl("text", {
        x: pad.left - 8,
        y: ty + 4,
        "text-anchor": "end",
        "font-size": "11",
        "font-family": "var(--font-mono)",
        fill: tv === 0.8 ? "#FCA5A5" : "#8FA3BD",
        "font-weight": tv === 0.8 ? "600" : "400"
      }, `${Math.round(tv * 100)}%`));
    }

    // Day 0 vertical shock trigger
    const x0 = xOf(0);
    svg.appendChild(svgEl("line", {
      x1: x0,
      x2: x0,
      y1: pad.top,
      y2: pad.top + plotH,
      stroke: "#E8EEF6",
      "stroke-opacity": "0.55",
      "stroke-width": "1.2"
    }));
    svg.appendChild(svgEl("text", {
      x: x0 - 4,
      y: pad.top - 10,
      "text-anchor": "end",
      "font-size": "11",
      "font-family": "var(--font-mono)",
      "font-weight": "600",
      fill: "#E8EEF6"
    }, compact ? "0" : "Shock 0"));

    // 80% alarm threshold reference line
    const y80 = yOf(0.8);
    svg.appendChild(svgEl("line", {
      x1: pad.left,
      x2: width - pad.right,
      y1: y80,
      y2: y80,
      stroke: "#EF4444",
      "stroke-width": "1.5",
      "stroke-dasharray": "6 4"
    }));
    svg.appendChild(svgEl("text", {
      x: width - pad.right - 2,
      y: y80 - 7,
      "text-anchor": "end",
      "font-size": "11",
      "font-family": "var(--font-mono)",
      "font-weight": "600",
      fill: "#FCA5A5"
    }, compact ? "80% alarm bar" : "80% catch-up threshold"));

    // X ticks
    const xTicks = compact ? [-5, 0, 20, 40, 60] : [-5, 0, 10, 20, 30, 40, 50, 60];
    for (const d of xTicks) {
      const tx = xOf(d);
      svg.appendChild(svgEl("line", {
        x1: tx,
        x2: tx,
        y1: pad.top + plotH,
        y2: pad.top + plotH + 5,
        stroke: "#2D3E57",
        "stroke-width": "1"
      }));
      svg.appendChild(svgEl("text", {
        x: tx,
        y: pad.top + plotH + 19,
        "text-anchor": "middle",
        "font-size": "11",
        "font-family": "var(--font-mono)",
        fill: "#8FA3BD"
      }, d === 0 ? "0" : d > 0 ? `+${d}` : String(d)));
    }
    svg.appendChild(svgEl("text", {
      x: pad.left + plotW / 2,
      y: height - 6,
      "text-anchor": "middle",
      "font-size": "11.5",
      fill: "#8FA3BD"
    }, "Trading days relative to shock (10-turn average)"));

    // Trace layer
    const traceGroup = svgEl("g", { class: "trace-reveal" });
    if (!state.hasEnteredStrip && !prefersReducedMotion()) {
      traceGroup.classList.add("is-entering");
    }
    state.hasEnteredStrip = true;

    const toPolylinePoints = (path) =>
      path.map((v, i) => `${xOf(i - 5).toFixed(1)},${yOf(v).toFixed(1)}`).join(" ");

    // Draw muted lines first, FHS last so cobalt sits cleanly on top
    const drawOrder = [...visibleList].reverse();
    const endLabels = [];

    for (const key of drawOrder) {
      const meta = MODEL_META[key];
      const path = state.data.models[key].path;
      traceGroup.appendChild(svgEl("polyline", {
        points: toPolylinePoints(path),
        fill: "none",
        stroke: meta.color,
        "stroke-width": String(meta.width),
        "stroke-dasharray": meta.dash,
        "stroke-linejoin": "round",
        "stroke-linecap": "round"
      }));

      if (key === "FHS full") {
        const crossDay = findFirstCrossDay(path, 0.8);
        if (crossDay !== null) {
          traceGroup.appendChild(svgEl("circle", {
            cx: xOf(crossDay),
            cy: yOf(path[crossDay + 5]),
            r: "4.5",
            fill: "#3B82F6",
            stroke: "#090D13",
            "stroke-width": "2"
          }));
        }
      }

      if (!compact) {
        const endV = path[path.length - 1];
        endLabels.push({ key, short: meta.short, color: meta.color, rawY: yOf(endV), endV });
      }
    }

    // Simple collision avoidance for right-edge end labels on desktop
    if (!compact && endLabels.length > 0) {
      endLabels.sort((a, b) => a.rawY - b.rawY);
      const minGap = 14;
      for (let i = 1; i < endLabels.length; i++) {
        if (endLabels[i].rawY - endLabels[i - 1].rawY < minGap) {
          endLabels[i].rawY = endLabels[i - 1].rawY + minGap;
        }
      }
      for (const lbl of endLabels) {
        const labelColor = lbl.key === "FHS full" ? "#60A5FA"
          : lbl.key === "GARCH full" ? "#F59E0B"
          : lbl.key === "ML full" ? "#22D3EE"
          : lbl.key === "EWMA full" ? "#FB923C"
          : "#94A3B8";
        traceGroup.appendChild(svgEl("text", {
          x: xOf(60) + 7,
          y: Math.min(pad.top + plotH, lbl.rawY + 4),
          "font-size": "11",
          "font-family": "var(--font-mono)",
          "font-weight": lbl.key === "FHS full" ? "600" : "500",
          fill: labelColor
        }, `${lbl.short} ${fmtPct0(lbl.endV)}`));
      }
    }

    svg.appendChild(traceGroup);

    // Playhead
    const ph = svgEl("g", { id: "strip-playhead", "pointer-events": "none" });
    const phLine = svgEl("line", {
      x1: xOf(state.currentDay),
      x2: xOf(state.currentDay),
      y1: pad.top,
      y2: pad.top + plotH,
      stroke: "#E8EEF6",
      "stroke-width": "1",
      "stroke-opacity": "0.55"
    });
    ph.appendChild(phLine);

    const dots = [];
    for (const key of drawOrder) {
      const meta = MODEL_META[key];
      const path = state.data.models[key].path;
      const dot = svgEl("circle", {
        cx: xOf(state.currentDay),
        cy: yOf(path[state.currentDay + 5]),
        r: key === "FHS full" ? "5" : "4",
        fill: meta.color,
        stroke: "#090D13",
        "stroke-width": "1.8"
      });
      ph.appendChild(dot);
      dots.push({ el: dot, path });
    }
    svg.appendChild(ph);
    state.playheadRefs = { line: phLine, dots };

    attachScopePointerScrub(svg, pad, plotW, plotH, xMin, xMax);
  }

  function renderSingleTurnTimeline(svg, width, compact, visibleList, turnIdx) {
    const rowH = 38;
    const pad = {
      top: 36,
      right: compact ? 16 : 92,
      bottom: 42,
      left: compact ? 58 : 72
    };
    const plotW = width - pad.left - pad.right;
    const plotH = Math.max(210, visibleList.length * rowH);
    const height = pad.top + plotH + pad.bottom;

    const xMin = 0;
    const xMax = 60;
    const xOf = (d) => pad.left + ((d - xMin) / (xMax - xMin)) * plotW;
    const yOf = (idx) => pad.top + idx * rowH + rowH / 2;
    state.stripGeom = { xOf, yOf, pad, width, height };

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", String(width));
    svg.setAttribute("height", String(height));
    svg.replaceChildren();

    const iso = state.data.turns[turnIdx];
    const tm = TURN_META[iso];

    // Days 1-20 yardstick band
    svg.appendChild(svgEl("rect", {
      x: xOf(1),
      y: pad.top,
      width: Math.max(2, xOf(20) - xOf(1)),
      height: plotH,
      fill: "rgba(59, 130, 246, 0.08)"
    }));
    svg.appendChild(svgEl("text", {
      x: pad.left,
      y: pad.top - 14,
      "font-size": compact ? "10.5" : "11.5",
      "font-family": "var(--font-mono)",
      "font-weight": "600",
      fill: "#E8EEF6"
    }, compact
      ? `${iso}${tm ? ` (${tm.riskRatio.toFixed(2)}× risk)` : ""}`
      : `Turn ${iso}${tm ? ` (${tm.riskRatio.toFixed(2)}× risk, needed ${tm.needed.toFixed(2)}/100)` : ""}`));

    // Vertical gridlines
    const xTicks = compact ? [0, 15, 30, 45, 60] : [0, 10, 20, 30, 40, 50, 60];
    for (const d of xTicks) {
      const tx = xOf(d);
      svg.appendChild(svgEl("line", {
        x1: tx,
        x2: tx,
        y1: pad.top,
        y2: pad.top + plotH,
        stroke: d === 0 ? "#2D3E57" : "#172130",
        "stroke-width": d === 0 ? "1.3" : "1"
      }));
      svg.appendChild(svgEl("text", {
        x: tx,
        y: pad.top + plotH + 19,
        "text-anchor": "middle",
        "font-size": "11",
        "font-family": "var(--font-mono)",
        fill: "#8FA3BD"
      }, d === 0 ? "0" : `+${d}`));
    }
    svg.appendChild(svgEl("text", {
      x: pad.left + plotW / 2,
      y: height - 6,
      "text-anchor": "middle",
      "font-size": compact ? "10.5" : "11.5",
      fill: "#8FA3BD"
    }, compact
      ? "Days after shock (dot = headline, ring = eq-cost)"
      : "Trading days after shock (solid dot = headline catch-up, hollow ring = equal-cost)"));

    // Per-model latch tracks
    visibleList.forEach((key, i) => {
      const cy = yOf(i);
      const m = state.data.models[key];
      const meta = MODEL_META[key];
      const catchDay = m.late.each[turnIdx];
      const eqDay = MODEL_TESTS[key].eqEach[turnIdx];
      const censored = catchDay >= 60;

      // Track background rail
      svg.appendChild(svgEl("line", {
        x1: pad.left,
        x2: xOf(60),
        y1: cy,
        y2: cy,
        stroke: "#1F2B3D",
        "stroke-width": "6",
        "stroke-linecap": "round"
      }));

      // Model label left
      svg.appendChild(svgEl("text", {
        x: pad.left - 10,
        y: cy + 4,
        "text-anchor": "end",
        "font-size": "11.5",
        "font-family": "var(--font-mono)",
        "font-weight": "600",
        fill: key === "FHS full" ? "#60A5FA" : "#E8EEF6"
      }, meta.short));

      if (censored) {
        // Censored crimson dashed span
        svg.appendChild(svgEl("line", {
          x1: xOf(0),
          x2: xOf(60),
          y1: cy,
          y2: cy,
          stroke: "#EF4444",
          "stroke-opacity": "0.55",
          "stroke-width": "2",
          "stroke-dasharray": "4 4"
        }));
      } else {
        // Silent span (0 to catchDay)
        svg.appendChild(svgEl("line", {
          x1: xOf(0),
          x2: xOf(catchDay),
          y1: cy,
          y2: cy,
          stroke: "#334155",
          "stroke-width": "6",
          "stroke-linecap": "round"
        }));
        // Latched span (catchDay to 60)
        svg.appendChild(svgEl("line", {
          x1: xOf(catchDay),
          x2: xOf(60),
          y1: cy,
          y2: cy,
          stroke: meta.color,
          "stroke-width": "6",
          "stroke-linecap": "round"
        }));
        // Catch-up latch dot
        svg.appendChild(svgEl("circle", {
          cx: xOf(catchDay),
          cy,
          r: "6",
          fill: meta.color,
          stroke: "#090D13",
          "stroke-width": "2"
        }));
      }

      // Equal-cost catch-up hollow ring if different from headline and < 60
      if (eqDay < 60 && eqDay !== catchDay) {
        svg.appendChild(svgEl("circle", {
          cx: xOf(eqDay),
          cy,
          r: "4.5",
          fill: "#090D13",
          stroke: meta.color,
          "stroke-width": "2"
        }));
      }

      if (!compact) {
        svg.appendChild(svgEl("text", {
          x: xOf(60) + 10,
          y: cy + 4,
          "font-size": "11",
          "font-family": "var(--font-mono)",
          "font-weight": "600",
          fill: censored ? "#FCA5A5" : "#E8EEF6"
        }, censored ? "60+ missed" : `Day +${catchDay}`));
      }
    });

    // Playhead
    const ph = svgEl("g", { id: "strip-playhead", "pointer-events": "none" });
    const phLine = svgEl("line", {
      x1: xOf(state.currentDay),
      x2: xOf(state.currentDay),
      y1: pad.top - 4,
      y2: pad.top + plotH + 4,
      stroke: "#E8EEF6",
      "stroke-width": "1.2",
      "stroke-opacity": "0.75"
    });
    ph.appendChild(phLine);
    svg.appendChild(ph);
    state.playheadRefs = { line: phLine, dots: [] };

    attachScopePointerScrub(svg, pad, plotW, plotH, xMin, xMax);
  }

  function attachScopePointerScrub(svg, pad, plotW, plotH, xMin, xMax) {
    const hitRect = svgEl("rect", {
      x: pad.left,
      y: pad.top,
      width: plotW,
      height: plotH,
      fill: "transparent",
      style: "cursor: crosshair;"
    });
    const pickDayFromEvent = (ev) => {
      const rect = svg.getBoundingClientRect();
      const relX = ev.clientX - rect.left;
      const rawDay = xMin + ((relX - pad.left) / plotW) * (xMax - xMin);
      const clamped = Math.max(xMin, Math.min(xMax, Math.round(rawDay)));
      stopReplay();
      updateReplayDayUI(clamped);
    };
    hitRect.addEventListener("pointermove", (ev) => {
      if (ev.pointerType === "mouse") pickDayFromEvent(ev);
    });
    hitRect.addEventListener("click", pickDayFromEvent);
    svg.appendChild(hitRect);
  }

  function stopReplay() {
    if (state.replayRaf !== null) {
      cancelAnimationFrame(state.replayRaf);
      state.replayRaf = null;
      const btn = document.getElementById("btn-replay");
      if (btn) btn.textContent = "Replay shock";
    }
  }

  function startReplay() {
    if (state.replayRaf !== null) {
      stopReplay();
      return;
    }
    const btn = document.getElementById("btn-replay");
    if (prefersReducedMotion()) {
      updateReplayDayUI(60);
      return;
    }
    if (btn) btn.textContent = "Stop replay";
    const startDay = state.activeTurn === "avg" ? -5 : 0;
    const span = 60 - startDay;
    const startMs = performance.now();
    const durationMs = 2400;
    const step = (now) => {
      const t = Math.min(1, (now - startMs) / durationMs);
      const day = Math.round(startDay + t * span);
      updateReplayDayUI(day);
      if (t < 1) {
        state.replayRaf = requestAnimationFrame(step);
      } else {
        state.replayRaf = null;
        if (btn) btn.textContent = "Replay shock";
      }
    };
    state.replayRaf = requestAnimationFrame(step);
  }

  // ---- 2. Lag vs Calm-Time Capital Frontier + Basel/Kupiec Inspector ----
  function renderScatterDetail(modelKey) {
    state.selectedModel = modelKey;
    const m = state.data.models[modelKey];
    const meta = MODEL_META[modelKey];
    const tests = MODEL_TESTS[modelKey];
    const turns = state.data.sample.turns;
    const missed = Math.round(m.late.stuck * turns);
    const box = document.getElementById("scatter-detail");
    if (!box) return;

    box.replaceChildren();

    const head = document.createElement("div");
    head.className = "detail-header";
    const title = document.createElement("span");
    title.className = "detail-name";
    title.textContent = meta.full;
    head.appendChild(title);

    const badge = document.createElement("span");
    if (m.share_beaten > 0.02) {
      badge.className = "badge badge-fail";
      badge.textContent = `Too low (${fmtPct1(m.share_beaten)} beaten)`;
    } else if (m.speed === "faster") {
      badge.className = "badge badge-info";
      badge.textContent = `Faster than HS (${fmtPct1(m.share_beaten)})`;
    } else if (modelKey === "HS full") {
      badge.className = "badge badge-neutral";
      badge.textContent = `Baseline (${fmtPct1(m.share_beaten)})`;
    } else {
      badge.className = "badge badge-warn";
      badge.textContent = `${fmtPct1(m.share_beaten)} beaten`;
    }
    head.appendChild(badge);
    box.appendChild(head);

    const desc = document.createElement("p");
    desc.className = "detail-desc";
    desc.textContent = meta.explain;
    box.appendChild(desc);

    const grid = document.createElement("dl");
    grid.className = "detail-grid mono tnum";
    const lateTxt = m.late.mean >= 60
      ? "60+ (10/10 missed)"
      : `≥${fmt1(m.late.mean)}d (med ${fmtInt(m.late.median)}d)`;
    const eqTxt = m.late_equal_cost >= 60
      ? `60+ (×${tests.eqScale.toFixed(2)})`
      : `${fmt1(m.late_equal_cost)}d (×${tests.eqScale.toFixed(2)})`;

    const kvs = [
      ["Mean days late", lateTxt],
      ["Equal-cost late", eqTxt],
      ["Calm VaR (95% CI)", `${fmt2(m.cost)} (${fmt2(m.cost_range95[0])}–${fmt2(m.cost_range95[1])})`],
      ["ES ratio (1.00 = right)", `${tests.esRatio.toFixed(2)} (${tests.beaten20d}/200 post-turn)`],
      ["All-days VaR (post-run)", typeof m.worked_out_later?.cost_all_days === "number" ? `${fmt2(m.worked_out_later.cost_all_days)} / 100` : "n/a"],
      ["Daily churn (post-run)", typeof m.worked_out_later?.average_daily_change === "number" ? fmtPct1(m.worked_out_later.average_daily_change) : "n/a"]
    ];

    for (const [k, v] of kvs) {
      const cell = document.createElement("div");
      cell.className = "detail-kv";
      const dt = document.createElement("dt");
      dt.textContent = k;
      const dd = document.createElement("dd");
      dd.textContent = v;
      cell.append(dt, dd);
      grid.appendChild(cell);
    }
    box.appendChild(grid);

    // Basel MAR32 Traffic-Light + Kupiec/Christoffersen block
    const reg = document.createElement("div");
    reg.className = "reg-block";

    const regTitle = document.createElement("div");
    regTitle.className = "reg-title";
    regTitle.innerHTML = `<span>Basel MAR32 zones (trailing 250d)</span><span class="mono tnum" style="color:var(--ink-muted)">Missed ${missed}/${turns}</span>`;
    reg.appendChild(regTitle);

    const bar = document.createElement("div");
    bar.className = "basel-bar";
    bar.setAttribute("role", "img");
    bar.setAttribute(
      "aria-label",
      `Basel zones: ${Math.round(tests.basel.green)}% green, ${Math.round(tests.basel.amber)}% amber, ${Math.round(tests.basel.red)}% red`
    );
    const segG = document.createElement("div");
    segG.className = "basel-seg-green";
    segG.style.width = `${tests.basel.green}%`;
    const segA = document.createElement("div");
    segA.className = "basel-seg-amber";
    segA.style.width = `${tests.basel.amber}%`;
    const segR = document.createElement("div");
    segR.className = "basel-seg-red";
    segR.style.width = `${tests.basel.red}%`;
    bar.append(segG, segA, segR);
    reg.appendChild(bar);

    const bNums = document.createElement("div");
    bNums.className = "basel-nums mono tnum";
    bNums.innerHTML =
      `<span>Green <strong>${Math.round(tests.basel.green)}%</strong></span>` +
      `<span>Amber <strong>${Math.round(tests.basel.amber)}%</strong></span>` +
      `<span>Red <strong style="color:${tests.basel.red > 0 ? "var(--c-breach-text)" : "var(--c-ok-text)"}">${Math.round(tests.basel.red)}%</strong></span>`;
    reg.appendChild(bNums);

    const pGrid = document.createElement("div");
    pGrid.className = "pval-grid mono tnum";
    const pItems = [
      ["Kupiec p", tests.kupiecP],
      ["Indep. p", tests.indepP],
      ["Joint p", tests.jointP]
    ];
    for (const [lbl, p] of pItems) {
      const pass = p >= 0.05;
      const pBox = document.createElement("div");
      pBox.className = "pval-box";
      pBox.dataset.pass = String(pass);
      pBox.innerHTML =
        `<span class="pval-lbl">${lbl}</span>` +
        `<span class="pval-num">${fmtPVal(p)}</span>` +
        `<span class="pval-state">${pass ? "PASS ≥0.05" : "REJECT"}</span>`;
      pGrid.appendChild(pBox);
    }
    reg.appendChild(pGrid);
    box.appendChild(reg);

    document.querySelectorAll(".scatter-point").forEach((node) => {
      node.classList.toggle("is-selected", node.dataset.model === modelKey);
    });
    document.querySelectorAll("#models-table-body tr").forEach((tr) => {
      tr.classList.toggle("is-selected-row", tr.dataset.model === modelKey);
    });
  }

  function makeMarkerGlyph(shape, cx, cy, color) {
    if (shape === "circle") {
      return svgEl("circle", {
        cx, cy, r: "6.5",
        fill: color, stroke: "#090D13", "stroke-width": "2"
      });
    }
    if (shape === "square") {
      return svgEl("rect", {
        x: cx - 6, y: cy - 6, width: "12", height: "12",
        fill: color, stroke: "#090D13", "stroke-width": "2"
      });
    }
    if (shape === "diamond") {
      const d = 7.5;
      return svgEl("polygon", {
        points: `${cx},${cy - d} ${cx + d},${cy} ${cx},${cy + d} ${cx - d},${cy}`,
        fill: "#090D13", stroke: color, "stroke-width": "2.4"
      });
    }
    return svgEl("polygon", {
      points: `${cx},${cy - 7.5} ${cx + 7.5},${cy + 6} ${cx - 7.5},${cy + 6}`,
      fill: "#090D13", stroke: color, "stroke-width": "2.4", "stroke-linejoin": "round"
    });
  }

  function renderScatterChart() {
    const stage = document.getElementById("scatter-stage");
    const svg = document.getElementById("scatter-svg");
    if (!stage || !svg || !state.data) return;

    svg.removeAttribute("width");
    const width = Math.max(280, Math.floor(stage.getBoundingClientRect().width - 12));
    const compact = width < 480;
    const height = compact ? 320 : 372;
    const pad = {
      top: 30,
      right: compact ? 16 : 26,
      bottom: 46,
      left: compact ? 42 : 54
    };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const xMin = 0.78;
    const xMax = 2.25;
    const yMin = 0;
    const yMax = 65;

    const xOf = (v) => pad.left + ((v - xMin) / (xMax - xMin)) * plotW;
    const yOf = (v) => pad.top + (1 - (v - yMin) / (yMax - yMin)) * plotH;
    const isEqualMode = state.frontierMode === "equal";

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", String(width));
    svg.setAttribute("height", String(height));
    svg.replaceChildren();

    // Top 60+ censored ceiling band
    const y60 = yOf(60);
    svg.appendChild(svgEl("rect", {
      x: pad.left,
      y: pad.top,
      width: plotW,
      height: Math.max(2, y60 - pad.top + 8),
      fill: "rgba(239, 68, 68, 0.08)"
    }));
    svg.appendChild(svgEl("line", {
      x1: pad.left,
      x2: width - pad.right,
      y1: y60,
      y2: y60,
      stroke: "#EF4444",
      "stroke-opacity": "0.55",
      "stroke-width": "1.2",
      "stroke-dasharray": "5 4"
    }));

    const yTicks = [0, 15, 30, 45, 60];
    for (const tv of yTicks) {
      const ty = yOf(tv);
      if (tv !== 60) {
        svg.appendChild(svgEl("line", {
          x1: pad.left,
          x2: width - pad.right,
          y1: ty,
          y2: ty,
          stroke: tv === 0 ? "#2D3E57" : "#172130",
          "stroke-width": tv === 0 ? "1.2" : "1"
        }));
      }
      svg.appendChild(svgEl("text", {
        x: pad.left - 8,
        y: ty + 4,
        "text-anchor": "end",
        "font-size": "11",
        "font-family": "var(--font-mono)",
        fill: tv === 60 ? "#FCA5A5" : "#8FA3BD"
      }, tv === 60 ? "60+" : String(tv)));
    }

    const xTicks = compact ? [1.0, 1.4, 1.8, 2.2] : [1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2];
    for (const tv of xTicks) {
      const tx = xOf(tv);
      svg.appendChild(svgEl("line", {
        x1: tx,
        x2: tx,
        y1: pad.top,
        y2: pad.top + plotH,
        stroke: "#172130",
        "stroke-width": "1"
      }));
      svg.appendChild(svgEl("text", {
        x: tx,
        y: pad.top + plotH + 19,
        "text-anchor": "middle",
        "font-size": "11",
        "font-family": "var(--font-mono)",
        fill: "#8FA3BD"
      }, fmt1(tv)));
    }

    svg.appendChild(svgEl("text", {
      x: pad.left + plotW / 2,
      y: height - 6,
      "text-anchor": "middle",
      "font-size": "11.5",
      fill: "#8FA3BD"
    }, compact ? "Unscaled calm 99% VaR (/100)" : "Unscaled calm-time cost (avg 99% VaR per 100 of notional)"));

    svg.appendChild(svgEl("text", {
      x: pad.left,
      y: pad.top - 11,
      "text-anchor": "start",
      "font-size": compact ? "10.5" : "11.5",
      "font-family": "var(--font-mono)",
      "font-weight": "600",
      fill: "#E8EEF6"
    }, isEqualMode
      ? (compact ? "Days late at equal cost (HS 1.81)" : "Days late after equal-cost rescaling to HS (1.81)")
      : (compact ? "Mean days late (60+ = missed)" : "Mean days late (60+ = never caught up)")));

    // Layer 1: 95% CI whiskers or equal-cost displacement vectors
    const whiskerLayer = svgEl("g", { "pointer-events": "none" });
    for (const key of MODEL_ORDER) {
      const m = state.data.models[key];
      const meta = MODEL_META[key];
      const tests = MODEL_TESTS[key];
      const cx = xOf(m.cost);
      const yVal = isEqualMode ? m.late_equal_cost : m.late.mean;
      const cy = yOf(yVal);

      if (isEqualMode && m.late.mean > m.late_equal_cost) {
        // Vertical dashed vector showing drop from raw headline lag to equal-cost lag
        const rawY = yOf(m.late.mean);
        whiskerLayer.appendChild(svgEl("line", {
          x1: cx, x2: cx, y1: rawY, y2: cy,
          stroke: meta.color, "stroke-width": "1.3", "stroke-dasharray": "3 3", "stroke-opacity": "0.55"
        }));
        whiskerLayer.appendChild(svgEl("circle", {
          cx, cy: rawY, r: "3",
          fill: "none", stroke: meta.color, "stroke-width": "1.2", "stroke-opacity": "0.55"
        }));
      }

      if (state.showWhiskers) {
        const xLo = xOf(m.cost_range95[0]);
        const xHi = xOf(m.cost_range95[1]);
        const yRange = isEqualMode ? tests.eqRange95 : m.late.range95;
        const yLo = yOf(yRange[0]);
        const yHi = yOf(yRange[1]);

        if (!isEqualMode) {
          whiskerLayer.appendChild(svgEl("line", {
            x1: xLo, x2: xHi, y1: cy, y2: cy,
            stroke: meta.color, "stroke-width": "1.4", "stroke-opacity": "0.42"
          }));
          whiskerLayer.appendChild(svgEl("line", {
            x1: xLo, x2: xLo, y1: cy - 3.5, y2: cy + 3.5,
            stroke: meta.color, "stroke-width": "1.3", "stroke-opacity": "0.42"
          }));
          whiskerLayer.appendChild(svgEl("line", {
            x1: xHi, x2: xHi, y1: cy - 3.5, y2: cy + 3.5,
            stroke: meta.color, "stroke-width": "1.3", "stroke-opacity": "0.42"
          }));
        }

        if (yRange[1] > yRange[0]) {
          whiskerLayer.appendChild(svgEl("line", {
            x1: cx, x2: cx, y1: yLo, y2: yHi,
            stroke: meta.color, "stroke-width": "1.4", "stroke-opacity": "0.48"
          }));
          whiskerLayer.appendChild(svgEl("line", {
            x1: cx - 3.5, x2: cx + 3.5, y1: yLo, y2: yLo,
            stroke: meta.color, "stroke-width": "1.3", "stroke-opacity": "0.48"
          }));
          whiskerLayer.appendChild(svgEl("line", {
            x1: cx - 3.5, x2: cx + 3.5, y1: yHi, y2: yHi,
            stroke: meta.color, "stroke-width": "1.3", "stroke-opacity": "0.48"
          }));
        }
      }
    }
    svg.appendChild(whiskerLayer);

    // Carefully positioned non-colliding label offsets for both Raw and Equal-Cost modes
    const rawOffsets = {
      "FHS full":   { dx: 15,  dy: -8,  anchor: "start",  tag: compact ? "FHS" : "FHS (1.2%)" },
      "GARCH full": { dx: 12,  dy: -8,  anchor: "start",  tag: compact ? "GARCH" : "GARCH (2.3%)" },
      "EWMA full":  { dx: 12,  dy: -8,  anchor: "start",  tag: compact ? "EWMA" : "EWMA (2.5%)" },
      "ML full":    { dx: 12,  dy: -8,  anchor: "start",  tag: compact ? "ML" : "ML (1.9%)" },
      "VC delta":   { dx: 0,   dy: 21,  anchor: "middle", tag: compact ? "VC" : "VC (2.8%)" },
      "MC full":    { dx: -10, dy: 21,  anchor: "end",    tag: compact ? "MC" : "MC (1.8%)" },
      "HS full":    { dx: 10,  dy: 21,  anchor: "start",  tag: compact ? "HS" : "HS (1.4%)" }
    };

    const eqOffsets = {
      "FHS full":   { dx: 12,  dy: 5,   anchor: "start",  tag: "FHS 2.4d" },
      "GARCH full": { dx: 12,  dy: 5,   anchor: "start",  tag: "GARCH 3.1d" },
      "EWMA full":  { dx: -10, dy: 4,   anchor: "end",    tag: compact ? "EWMA" : "EWMA 3.2d" },
      "ML full":    { dx: 12,  dy: -10, anchor: "start",  tag: "ML 6.5d" },
      "VC delta":   { dx: 0,   dy: 21,  anchor: "middle", tag: "VC 60+" },
      "MC full":    { dx: -10, dy: 21,  anchor: "end",    tag: "MC 60+" },
      "HS full":    { dx: 10,  dy: 21,  anchor: "start",  tag: "HS 60+" }
    };

    const offsets = isEqualMode ? eqOffsets : rawOffsets;

    // Layer 2: Interactive points
    for (const key of MODEL_ORDER) {
      const m = state.data.models[key];
      const meta = MODEL_META[key];
      const cx = xOf(m.cost);
      const yVal = isEqualMode ? m.late_equal_cost : m.late.mean;
      const cy = yOf(yVal);
      const off = offsets[key];

      const g = svgEl("g", {
        class: `scatter-point${state.selectedModel === key ? " is-selected" : ""}`,
        "data-model": key,
        role: "button",
        tabindex: "0",
        "aria-label": `${meta.full}: ${yVal >= 60 ? "60+ days late" : `${fmt1(yVal)} days late`}, calm cost ${fmt2(m.cost)}, beaten ${fmtPct1(m.share_beaten)}`
      });

      g.appendChild(svgEl("rect", {
        x: cx - 22, y: cy - 22, width: "44", height: "44", fill: "transparent"
      }));

      g.appendChild(svgEl("circle", {
        cx, cy, r: "13",
        fill: "none", stroke: "#60A5FA", "stroke-width": "2",
        class: "pt-focus-ring"
      }));

      g.appendChild(makeMarkerGlyph(meta.shape, cx, cy, meta.color));

      g.appendChild(svgEl("text", {
        x: cx + off.dx,
        y: cy + off.dy,
        "text-anchor": off.anchor,
        "font-size": "11.5",
        "font-family": "var(--font-mono)",
        "font-weight": key === "FHS full" || key === "HS full" ? "600" : "500",
        fill: key === "FHS full" ? "#93C5FD" : "#E8EEF6"
      }, off.tag));

      const select = () => renderScatterDetail(key);
      g.addEventListener("click", select);
      g.addEventListener("focus", select);
      g.addEventListener("pointerenter", (ev) => {
        if (ev.pointerType === "mouse") select();
      });
      g.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          select();
        }
      });

      svg.appendChild(g);
    }

    renderScatterDetail(state.selectedModel);
  }

  function renderPostHocPanel(data) {
    const panel = document.getElementById("post-hoc-panel");
    if (!panel) return;
    const fhs = data.models["FHS full"];
    const hs = data.models["HS full"];
    const garch = data.models["GARCH full"];
    const ewma = data.models["EWMA full"];
    const ml = data.models["ML full"];

    const hasDaily = typeof fhs.worked_out_later?.average_daily_change === "number";
    const hasAllDays = typeof fhs.worked_out_later?.cost_all_days === "number";
    const scaledOrder = [
      ["GARCH", garch],
      ["EWMA", ewma],
      ["FHS", fhs],
      ["ML", ml],
      ["HS", hs]
    ].filter(([, m]) => typeof m.worked_out_later?.if_beaten_on_1_percent?.calm_cost === "number");

    if (!hasDaily && !hasAllDays && scaledOrder.length < 2) {
      panel.hidden = true;
      return;
    }

    panel.hidden = false;
    panel.replaceChildren();

    const head = document.createElement("div");
    head.className = "post-hoc-head";
    const h3 = document.createElement("h3");
    h3.textContent = "What a faster alarm costs in practice";
    const tag = document.createElement("span");
    tag.className = "post-hoc-tag";
    tag.textContent = "Worked out after the results (not in the plan)";
    head.append(h3, tag);
    panel.appendChild(head);

    const grid = document.createElement("div");
    grid.className = "post-hoc-grid tnum";

    if (hasDaily) {
      const box = document.createElement("div");
      box.className = "post-hoc-item";
      box.innerHTML =
        `<h4>Daily VaR churn</h4>` +
        `<p>Speed is paid for with a jumpier number: FHS’s 99% VaR moves <strong class="mono">${fmtPct1(fhs.worked_out_later.average_daily_change)}</strong> on an average day vs <strong class="mono">${fmtPct1(hs.worked_out_later.average_daily_change)}</strong> for HS (ML: <strong class="mono">${fmtPct1(ml.worked_out_later.average_daily_change)}</strong>).</p>`;
      grid.appendChild(box);
    }

    if (hasAllDays) {
      const box = document.createElement("div");
      box.className = "post-hoc-item";
      box.innerHTML =
        `<h4>All-days average cost</h4>` +
        `<p>FHS’s 29% saving is on calm days only. Across all days the two can’t be separated (FHS <strong class="mono">${fmt2(fhs.worked_out_later.cost_all_days)}</strong> vs HS <strong class="mono">${fmt2(hs.worked_out_later.cost_all_days)}</strong>), because FHS holds more in rough regimes.</p>`;
      grid.appendChild(box);
    }

    if (scaledOrder.length >= 2) {
      const listStr = scaledOrder
        .map(([lbl, m]) => `${lbl} ${fmt2(m.worked_out_later.if_beaten_on_1_percent.calm_cost)}`)
        .join(", ");
      const box = document.createElement("div");
      box.className = "post-hoc-item";
      box.innerHTML =
        `<h4>Hindsight 1%-beaten calm cost</h4>` +
        `<p>Scaled so losses beat each model on exactly 1% of days: <strong class="mono">${listStr}</strong>. Being too low explains most of EWMA and GARCH’s raw calm-cost lead.</p>`;
      grid.appendChild(box);
    }

    panel.appendChild(grid);
  }

  // ---- 3. Per-Turn Crisis Matrix ----
  function setMatrixColumnHighlight(modelKey) {
    state.matrixHighlightModel = state.matrixHighlightModel === modelKey ? null : modelKey;
    const tbl = document.getElementById("turn-matrix");
    tbl.classList.toggle("has-col-hl", state.matrixHighlightModel !== null);

    document.querySelectorAll(".col-hl-btn").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(btn.dataset.hlModel === state.matrixHighlightModel));
    });
    document.querySelectorAll("#turn-matrix-body .turn-cell").forEach((td) => {
      td.classList.toggle("is-col-hl", td.dataset.modelKey === state.matrixHighlightModel);
    });
    if (state.matrixHighlightModel) {
      renderScatterDetail(state.matrixHighlightModel);
    }
  }

  function renderTurnMatrix(data) {
    const tbody = document.getElementById("turn-matrix-body");
    if (!tbody) return;
    tbody.replaceChildren();

    data.turns.forEach((turnDate, i) => {
      const tr = document.createElement("tr");
      tr.dataset.turnIdx = String(i);
      if (state.activeTurn === i) tr.classList.add("is-active-turn");

      const tm = TURN_META[turnDate];
      const th = document.createElement("th");
      th.scope = "row";
      const rowBtn = document.createElement("button");
      rowBtn.type = "button";
      rowBtn.className = "turn-row-btn tnum";
      rowBtn.title = `Load ${turnDate} in Shock Replay Console`;
      const flags = tm && tm.prior250 ? "*†" : "*";
      rowBtn.textContent = `${fmtDateShort(turnDate)}${flags}`;
      rowBtn.addEventListener("click", () => selectTurn(i, true));
      th.appendChild(rowBtn);
      tr.appendChild(th);

      const tdJump = document.createElement("td");
      tdJump.className = "turn-jump-cell mono tnum";
      tdJump.textContent = tm ? `${tm.riskRatio.toFixed(2)}×` : "—";
      tr.appendChild(tdJump);

      for (const key of MODEL_ORDER) {
        const days = data.models[key].late.each[i];
        const meta = MODEL_META[key];
        const td = document.createElement("td");
        td.className = "turn-cell mono tnum";
        td.dataset.model = meta.short;
        td.dataset.modelKey = key;

        if (days >= 60) {
          td.classList.add("turn-cell-stuck");
          td.title = `${meta.short} on ${turnDate}: censored at 60+ (never reached 80% within 60 days)`;
          td.textContent = "60+";
          const sr = document.createElement("span");
          sr.className = "sr-only";
          sr.textContent = " (censored, not within 60 days)";
          td.appendChild(sr);
        } else {
          if (days <= 5) td.classList.add("turn-cell-fast");
          else if (days <= 20) td.classList.add("turn-cell-mid");
          else td.classList.add("turn-cell-slow");
          td.title = `${meta.short} on ${turnDate}: ${days} trading ${days === 1 ? "day" : "days"}`;
          td.textContent = `${days}d`;
        }
        tr.appendChild(td);
      }

      tbody.appendChild(tr);
    });
  }

  // ---- 4. Full Sortable Telemetry Table ----
  function sortValueFor(key, col) {
    const m = state.data.models[key];
    const t = MODEL_TESTS[key];
    switch (col) {
      case "late": return m.late.mean;
      case "median": return m.late.median;
      case "missed": return m.late.stuck;
      case "cost": return m.cost;
      case "equal": return m.late_equal_cost;
      case "beaten": return m.share_beaten;
      case "es": return t.esRatio;
      case "red": return t.basel.red;
      default: return m.late.mean;
    }
  }

  function renderModelsTable(data) {
    const tbody = document.getElementById("models-table-body");
    if (!tbody) return;
    tbody.replaceChildren();
    const turns = data.sample.turns;

    const sorted = [...MODEL_ORDER].sort((a, b) => {
      const va = sortValueFor(a, state.sortCol);
      const vb = sortValueFor(b, state.sortCol);
      const diff = va - vb;
      if (diff !== 0) return state.sortDir === "asc" ? diff : -diff;
      return MODEL_ORDER.indexOf(a) - MODEL_ORDER.indexOf(b);
    });

    for (const key of sorted) {
      const m = data.models[key];
      const meta = MODEL_META[key];
      const tests = MODEL_TESTS[key];
      const missed = Math.round(m.late.stuck * turns);
      const tr = document.createElement("tr");
      tr.dataset.model = key;
      tr.tabIndex = 0;
      tr.setAttribute("aria-label", `Inspect ${meta.full} in frontier panel`);
      if (state.selectedModel === key) tr.classList.add("is-selected-row");
      tr.addEventListener("click", () => renderScatterDetail(key));
      tr.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          renderScatterDetail(key);
        }
      });

      const th = document.createElement("th");
      th.scope = "row";
      const nameSpan = document.createElement("span");
      nameSpan.className = "model-cell-name";
      const dot = document.createElement("span");
      dot.className = "chip-dot";
      dot.style.background = meta.color;
      dot.setAttribute("aria-hidden", "true");
      nameSpan.append(dot, document.createTextNode(meta.full));
      const noteSpan = document.createElement("span");
      noteSpan.className = "model-cell-note";
      noteSpan.textContent = meta.explain;
      th.append(nameSpan, noteSpan);
      tr.appendChild(th);

      const tdMean = document.createElement("td");
      tdMean.className = "num-col mono tnum";
      tdMean.dataset.label = "Mean days late";
      tdMean.textContent = m.late.mean >= 60 ? "60+" : `${missed > 0 ? "≥ " : ""}${fmt1(m.late.mean)}`;
      const meanSub = document.createElement("span");
      meanSub.className = m.late.mean >= 60 ? "sub-val sub-val-breach" : "sub-val";
      meanSub.textContent = m.late.mean >= 60
        ? "censored (10/10)"
        : `(${fmt1(m.late.range95[0])}–${fmt1(m.late.range95[1])})`;
      tdMean.appendChild(meanSub);
      tr.appendChild(tdMean);

      const tdMed = document.createElement("td");
      tdMed.className = "num-col mono tnum";
      tdMed.dataset.label = "Median";
      tdMed.textContent = m.late.median >= 60 ? "60+" : `${fmtInt(m.late.median)}d`;
      tr.appendChild(tdMed);

      const tdMiss = document.createElement("td");
      tdMiss.className = "num-col mono tnum";
      tdMiss.dataset.label = "Missed 60d";
      tdMiss.textContent = `${missed} / ${turns}`;
      tr.appendChild(tdMiss);

      const tdVerd = document.createElement("td");
      tdVerd.dataset.label = "Verdict vs. HS";
      const vBadge = document.createElement("span");
      if (m.speed === null) {
        vBadge.className = "badge badge-neutral";
        vBadge.textContent = "Baseline";
      } else if (m.speed === "faster") {
        vBadge.className = "badge badge-ok";
        vBadge.textContent = "Faster";
      } else {
        vBadge.className = "badge badge-neutral";
        vBadge.textContent = "Can’t tell";
      }
      tdVerd.appendChild(vBadge);
      tr.appendChild(tdVerd);

      const tdCost = document.createElement("td");
      tdCost.className = "num-col mono tnum";
      tdCost.dataset.label = "Calm VaR per 100";
      tdCost.textContent = fmt2(m.cost);
      const costSub = document.createElement("span");
      costSub.className = "sub-val";
      costSub.textContent = `(${fmt2(m.cost_range95[0])}–${fmt2(m.cost_range95[1])})`;
      tdCost.appendChild(costSub);
      tr.appendChild(tdCost);

      const tdEq = document.createElement("td");
      tdEq.className = "num-col mono tnum";
      tdEq.dataset.label = "Equal-cost late";
      tdEq.textContent = m.late_equal_cost >= 60 ? "60+" : `${fmt1(m.late_equal_cost)}d`;
      tr.appendChild(tdEq);

      const tdBeat = document.createElement("td");
      tdBeat.className = "num-col mono tnum";
      tdBeat.dataset.label = "Beaten (target 1.0%)";
      tdBeat.textContent = fmtPct1(m.share_beaten);
      if (m.share_beaten > 0.02) {
        const lowNote = document.createElement("span");
        lowNote.className = "sub-val sub-val-breach";
        lowNote.textContent = "Too low (>2%)";
        tdBeat.appendChild(lowNote);
      }
      tr.appendChild(tdBeat);

      const tdEs = document.createElement("td");
      tdEs.className = "num-col mono tnum";
      tdEs.dataset.label = "ES ratio";
      tdEs.textContent = tests.esRatio.toFixed(2);
      tr.appendChild(tdEs);

      const tdRed = document.createElement("td");
      tdRed.className = "num-col mono tnum";
      tdRed.dataset.label = "Basel Red";
      tdRed.textContent = `${Math.round(tests.basel.red)}%`;
      if (tests.basel.red === 0) {
        const zNote = document.createElement("span");
        zNote.className = "sub-val";
        zNote.style.color = "var(--c-ok-text)";
        zNote.textContent = "0% red";
        tdRed.appendChild(zNote);
      }
      tr.appendChild(tdRed);

      tbody.appendChild(tr);
    }
  }

  // ---- 5. Pre-Registered Hypotheses (H1-H7) ----
  function renderPredictions(data) {
    const list = document.getElementById("predictions-list");
    if (!list) return;
    list.replaceChildren();

    const h = data.hypotheses;
    const hs = data.models["HS full"];
    const fhs = data.models["FHS full"];
    const garch = data.models["GARCH full"];
    const ewma = data.models["EWMA full"];
    const vc = data.models["VC delta"];
    const ml = data.models["ML full"];

    const heldCount = Object.values(h).filter(Boolean).length;
    const failedCount = Object.values(h).length - heldCount;
    document.getElementById("predictions-intro").textContent =
      `Written and committed in HYPOTHESES.md (last amendment dd16860) before running any risk model on real market data. ${failedCount} failed and ${heldCount} held.`;

    const rows = [
      {
        code: "H1",
        held: h.H1,
        claim: "EWMA, GARCH, and FHS each catch up sooner than HS.",
        outcome: `FHS (≥${fmt1(fhs.late.mean)}d) and GARCH (≥${fmt1(garch.late.mean)}d) passed the speed rule, but EWMA (≥${fmt1(ewma.late.mean)}d) ended in “can’t tell” because 5 turns tied at 60+. Since all three had to pass, H1 failed.`
      },
      {
        code: "H2",
        held: h.H2,
        claim: "Faster models pay for speed with a higher calm-time cost than HS.",
        outcome: `All three held less on calm days than HS (${fmt2(hs.cost)}): FHS ${fmt2(fhs.cost)}, GARCH ${fmt2(garch.cost)}, EWMA ${fmt2(ewma.cost)}. We stated beforehand that we expected this common view to fail.`
      },
      {
        code: "H3",
        held: h.H3,
        claim: "Rescaled to the same calm-time cost as HS, FHS is still faster.",
        outcome: `At equal calm cost, FHS averaged ${fmt1(fhs.late_equal_cost)} days late vs 60+ for HS (57.6 days sooner, exact sign-flip p = ${RESULTS_EXTRA.h3P.toFixed(4)}).`
      },
      {
        code: "H4",
        held: h.H4,
        claim: "Delta-normal variance-covariance is beaten on more than 1% of days.",
        outcome: `Losses beat delta-normal VC on ${fmtPct1(vc.share_beaten)} of forecast days (Kupiec test rejected, p < 10⁻⁴⁰).`
      },
      {
        code: "H5",
        held: h.H5,
        claim: "The delta-gamma shortcut changes FHS VaR after turns by at least 5%.",
        outcome: `Over days 1 to 20 after all ${data.sample.turns} turns, the delta-gamma shortcut reduced FHS VaR by ${Math.abs(RESULTS_EXTRA.h5ChangePct).toFixed(1)}% relative to full repricing.`
      },
      {
        code: "H6",
        held: h.H6,
        claim: "Machine learning quantile trees react later than FHS.",
        outcome: `ML averaged ≥${fmt1(ml.late.mean)} days late vs ≥${fmt1(fhs.late.mean)} for FHS (15.0 days later on average), but with 4 ties in ${data.sample.turns} turns the exact sign-flip test could not separate them (p = ${RESULTS_EXTRA.h6P.toFixed(2)}).`
      },
      {
        code: "H7",
        held: h.H7,
        claim: "Minimising expected shortfall does not beat minimum variance out of sample after costs.",
        outcome: `Out-of-sample 97.5% daily ES was 0.3745% vs 0.3748% (gap ${RESULTS_EXTRA.h7GapPctPts} percentage points, 95% range ${RESULTS_EXTRA.h7RangePctPts[0].toFixed(3)} to +${RESULTS_EXTRA.h7RangePctPts[1].toFixed(3)}, including zero).`
      }
    ];

    for (const r of rows) {
      const li = document.createElement("li");
      li.className = "pred-item";

      const code = document.createElement("span");
      code.className = "pred-code";
      code.textContent = r.code;

      const body = document.createElement("div");
      const claim = document.createElement("div");
      claim.className = "pred-claim";
      claim.textContent = r.claim;
      const out = document.createElement("p");
      out.className = "pred-outcome tnum";
      out.textContent = r.outcome;
      body.append(claim, out);

      const status = document.createElement("span");
      status.className = `pred-status badge mono ${r.held ? "badge-ok" : "badge-fail"}`;
      status.textContent = r.held ? "HELD" : "FAILED";

      li.append(code, body, status);
      list.appendChild(li);
    }
  }

  // ---- Wire Controls ----
  function wireControls() {
    document.getElementById("turn-select").addEventListener("change", (ev) => {
      selectTurn(ev.target.value);
    });

    document.getElementById("btn-replay").addEventListener("click", startReplay);

    document.getElementById("btn-step-back").addEventListener("click", () => {
      stopReplay();
      updateReplayDayUI(state.currentDay - 1);
    });
    document.getElementById("btn-step-zero").addEventListener("click", () => {
      stopReplay();
      updateReplayDayUI(0);
    });
    document.getElementById("btn-step-fwd").addEventListener("click", () => {
      stopReplay();
      updateReplayDayUI(state.currentDay + 1);
    });

    document.getElementById("day-scrubber").addEventListener("input", (ev) => {
      stopReplay();
      updateReplayDayUI(Number(ev.target.value));
    });

    // Frontier mode & whisker toggles
    const btnRaw = document.getElementById("btn-mode-raw");
    const btnEq = document.getElementById("btn-mode-equal");
    btnRaw.addEventListener("click", () => {
      state.frontierMode = "raw";
      btnRaw.setAttribute("aria-pressed", "true");
      btnEq.setAttribute("aria-pressed", "false");
      renderScatterChart();
    });
    btnEq.addEventListener("click", () => {
      state.frontierMode = "equal";
      btnRaw.setAttribute("aria-pressed", "false");
      btnEq.setAttribute("aria-pressed", "true");
      renderScatterChart();
    });

    document.getElementById("btn-whiskers").addEventListener("click", (ev) => {
      state.showWhiskers = !state.showWhiskers;
      ev.currentTarget.setAttribute("aria-pressed", String(state.showWhiskers));
      renderScatterChart();
    });

    // Matrix column highlight buttons
    document.querySelectorAll(".col-hl-btn").forEach((btn) => {
      btn.setAttribute("aria-pressed", "false");
      btn.addEventListener("click", () => setMatrixColumnHighlight(btn.dataset.hlModel));
    });

    // Sortable telemetry table headers
    document.querySelectorAll(".sort-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const col = btn.dataset.sort;
        if (state.sortCol === col) {
          state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
        } else {
          state.sortCol = col;
          state.sortDir = "asc";
        }
        document.querySelectorAll("#models-table thead th[aria-sort]").forEach((th) => {
          const b = th.querySelector(".sort-btn");
          if (b && b.dataset.sort === state.sortCol) {
            th.setAttribute("aria-sort", state.sortDir === "asc" ? "ascending" : "descending");
          } else {
            th.setAttribute("aria-sort", "none");
          }
        });
        renderModelsTable(state.data);
      });
    });

    // Resize handling
    let resizeTimer = null;
    const redrawCharts = () => {
      if (!state.data) return;
      renderReplayScope();
      renderScatterChart();
    };
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(redrawCharts, 60);
    });
    if (typeof ResizeObserver !== "undefined") {
      const ro = new ResizeObserver(() => {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(redrawCharts, 40);
      });
      ro.observe(document.getElementById("strip-stage"));
      ro.observe(document.getElementById("scatter-stage"));
    }
  }

  async function init() {
    try {
      const resp = await fetch("./data.json", { cache: "no-cache" });
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status} while loading data.json`);
      }
      const data = await resp.json();
      if (!data || !data.models || !data.turns || !data.sample || !data.hypotheses) {
        throw new Error("data.json is missing required fields");
      }
      state.data = data;
      populateHeader(data);
      buildConsoleControls(data);
      wireControls();
      renderReplayScope();
      renderScatterChart();
      renderPostHocPanel(data);
      renderTurnMatrix(data);
      renderModelsTable(data);
      renderPredictions(data);
    } catch (err) {
      showLoadError(
        `Could not load site/data.json (${err && err.message ? err.message : "network error"}). Serve the site/ folder over HTTP and reload the page.`
      );
    }
  }

  init();
})();
