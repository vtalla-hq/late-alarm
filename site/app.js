(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  // Values present in results/results.json and results/method_check.json but not in site/data.json.
  // Kept here in one small block so they stay easy to trace and update if results are recomputed.
  const RESULTS_EXTRA = {
    // results/results.json: hypotheses.H3.found.p
    h3P: 0.001953,
    // results/results.json: hypotheses.H4.found.kupiec_p
    h4KupiecP: 2.537e-41,
    // results/results.json: hypotheses.H5.found (shortcut vs full repricing sum after turns)
    h5ChangePct: -6.6,
    // results/results.json: hypotheses.H6.found.p
    h6P: 0.25,
    // results/results.json: hypotheses.H7.found (smallest ES minus smallest variance, daily return)
    h7GapPctPts: -0.0003,
    h7RangePctPts: [-0.025, 0.020],
    // results/results.json: models["FHS full"].tests.kupiec.p and tests.joint.p
    fhsKupiecP: 0.053,
    fhsJointP: 0.020,
    // results/results.json: worked_out_later["FHS full"].share_of_days_1_to_20_high_enough
    fhsShareDays1To20HighEnoughPct: 43,
    // results/results.json: each_turn_left_out[*].late["FHS full" | "GARCH full"].against_hs.verdict
    leaveOneOutFhsFaster: 10,
    leaveOneOutGarchCantTell: 8,
    // results/method_check.json: rules.calm_cost_ranges_hold_the_truth["95%, EWMA" & "95%, HS"]
    simCostCoverageLowPct: 68,
    simCostCoverageHighPct: 75
  };

  // Fixed model metadata, ordered fastest-to-slowest for tables and turn matrix.
  const MODEL_ORDER = [
    "FHS full",
    "GARCH full",
    "ML full",
    "EWMA full",
    "MC full",
    "VC delta",
    "HS full"
  ];

  // The five lines that "Show all 7 models" adds. Colour is shared, so the dash pattern tells them apart.
  const OTHER_LINES = [
    ["GARCH full", "none"],
    ["EWMA full", "7 4"],
    ["VC delta", "2 3"],
    ["ML full", "none"],
    ["MC full", "7 4"]
  ];

  const MODEL_META = {
    "FHS full": {
      short: "FHS",
      full: "Filtered historical simulation (FHS)",
      explain: "Rescales the last 1,000 days of market moves to today’s GARCH volatility.",
      group: "fhs",
      color: "#1B66C2",
      shape: "circle"
    },
    "GARCH full": {
      short: "GARCH",
      full: "GARCH(1,1) normal model (GARCH)",
      explain: "Fits a time-varying volatility model to each market factor and simulates normal moves.",
      group: "low",
      color: "#D1491F",
      shape: "triangle"
    },
    "ML full": {
      short: "ML",
      full: "Machine learning quantile trees (ML)",
      explain: "Gradient-boosted trees predicting portfolio loss directly from recent volatility and yields.",
      group: "mid",
      color: "#008F76",
      shape: "diamond"
    },
    "EWMA full": {
      short: "EWMA",
      full: "Exponentially weighted moving average (EWMA)",
      explain: "Normal model whose volatility weights recent days more heavily (0.94 daily decay).",
      group: "low",
      color: "#D1491F",
      shape: "triangle"
    },
    "MC full": {
      short: "MC",
      full: "Monte Carlo Student-t (MC)",
      explain: "Simulates heavy-tailed Student-t moves from the last 500 days’ plain covariance.",
      group: "mid",
      color: "#008F76",
      shape: "diamond"
    },
    "VC delta": {
      short: "VC",
      full: "Delta-normal variance-covariance (VC)",
      explain: "Textbook normal formula using first-order sensitivities only on the last 500 days.",
      group: "low",
      color: "#D1491F",
      shape: "triangle"
    },
    "HS full": {
      short: "HS",
      full: "Plain historical simulation (HS)",
      explain: "Baseline that treats the last 500 days of market moves as equally likely.",
      group: "hs",
      color: "#49545E",
      shape: "square"
    }
  };

  const state = {
    data: null,
    selectedModel: "FHS full",
    currentDay: 60,
    showAllStrip: false,
    replayRaf: null,
    hasEnteredStrip: false
  };

  const prefersReducedMotion = () =>
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const fmtInt = (n) => new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(n);
  const fmt1 = (n) => new Intl.NumberFormat("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(n);
  const fmt2 = (n) => n.toFixed(2); // rounds like the documents do
  const fmtPct0 = (v) => `${Math.round(v * 100)}%`;
  const fmtPct1 = (v) => `${fmt1(v * 100)}%`;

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

  function showOtherLinesInLegend() {
    const legend = document.getElementById("strip-legend");
    legend.querySelectorAll(".other-line").forEach((el) => el.remove());
    if (!state.showAllStrip) return;
    for (const [name, dash] of OTHER_LINES) {
      const li = document.createElement("li");
      li.className = "other-line";
      const sample = svgEl("svg", { width: 28, height: 8, viewBox: "0 0 28 8", "aria-hidden": "true" });
      sample.appendChild(svgEl("line", {
        x1: 0, x2: 28, y1: 4, y2: 4, stroke: MODEL_META[name].color, "stroke-width": 2, "stroke-dasharray": dash
      }));
      const label = document.createElement("span");
      label.dataset.line = name; // the text, with the value on the chosen day, is set with the playhead
      label.className = "tnum";
      label.textContent = `${MODEL_META[name].short} (${fmtPct0(state.data.models[name].path[state.currentDay + 5])})`;
      li.append(sample, label);
      legend.appendChild(li);
    }
  }

  function populateHeader(data) {
    const s = data.sample;
    const hs = data.models["HS full"];
    const fhs = data.models["FHS full"];
    const garch = data.models["GARCH full"];
    const ewma = data.models["EWMA full"];

    const costDropPct = Math.round((1 - fhs.cost / hs.cost) * 100);
    const firstYear = s.first_forecast.slice(0, 4);
    const endYear = s.data_end.slice(0, 4);
    const hsBeforePct = Math.round(hs.path[0] * 100);
    const hsDay60Pct = Math.round(hs.path[hs.path.length - 1] * 100);
    const fhsMissed = Math.round(fhs.late.stuck * s.turns);

    // Optional fields added in refreshed data.json; omit gracefully if absent.
    const hsAllShocksCaught =
      typeof hs.missed_after_all_shocks === "number"
        ? Math.round((1 - hs.missed_after_all_shocks) * s.shocks)
        : null;
    const fhsAllDaysCost = fhs.worked_out_later?.cost_all_days;
    const hsAllDaysCost = hs.worked_out_later?.cost_all_days;

    document.getElementById("sample-scope").textContent =
      `${fmtInt(s.forecast_days)} forecast days, ${firstYear} to ${endYear}`;

    document.getElementById("headline").textContent =
      `A standard risk model never caught up after a lasting market shock. A faster one did, and held ${costDropPct}% less on calm days.`;

    const allShocksNote =
      hsAllShocksCaught !== null
        ? ` Over all ${s.shocks} shocks it did in ${hsAllShocksCaught}.`
        : "";

    document.getElementById("finding-lead").textContent =
      `Every evening, a bank estimates how much its holdings could lose on a bad day (value at risk, or VaR). We tested seven risk models on a portfolio of Treasury notes, stocks, and short model-priced index puts from ${firstYear} to ${endYear}. In the ${s.turns} shocks where risk stayed high, plain historical simulation never reached 80% of the level those weeks needed within 60 trading days.${allShocksNote} Filtered historical simulation caught up in at least ${fmt1(fhs.late.mean)} trading days on average (median ${fmtInt(fhs.late.median)}) while holding ${costDropPct}% less on calm days.`;

    const allDaysClause =
      typeof fhsAllDaysCost === "number" && typeof hsAllDaysCost === "number"
        ? ` Over all days the two can’t be told apart (FHS averages ${fmt2(fhsAllDaysCost)} per 100, HS ${fmt2(hsAllDaysCost)}, worked out after the results), because FHS holds more when markets are rough.`
        : "";

    const change = (m) => m.worked_out_later?.average_daily_change;
    const jumpyClause =
      typeof change(fhs) === "number" && typeof change(hs) === "number"
        ? ` The price of speed is a jumpier number: it moves ${fmtPct1(change(fhs))} on an average day, against ${fmtPct1(change(hs))}.`
        : "";

    document.getElementById("finding-sub").textContent =
      `Calm days: ${fmt2(hs.cost)} per 100 of the book for plain historical simulation (HS), ${fmt2(fhs.cost)} for the filtered version (FHS). HS’s estimate barely falls when markets calm down.${allDaysClause}${jumpyClause}`;

    document.getElementById("catchup-intro").textContent =
      `After each of the ${s.turns} turns, we worked out in hindsight the 99% VaR level the first 20 trading days required. “Caught up” is the first day a model touches 80% of that level. Averaged over those ${s.turns} turns, plain historical simulation starts at ${hsBeforePct}% before the shock and reaches only ${hsDay60Pct}% sixty trading days on, never reaching the level those weeks needed.`;

    document.getElementById("catchup-footnote").textContent =
      `Faster models ease back after day 10 to 20 because markets often calm down after those first weeks, which is what they should do. The average line passes 80% early because FHS shot far past it in some turns. Counted turn by turn, it was later: across the ${s.turns} turns FHS averaged at least ${fmt1(fhs.late.mean)} days (95% range ${fmt1(fhs.late.range95[0])} to ${fmt1(fhs.late.range95[1])}, median ${fmtInt(fhs.late.median)}, with ${fhsMissed} turn capped at 60); it stood at or above 80% on ${RESULTS_EXTRA.fhsShareDays1To20HighEnoughPct}% of days 1 to 20 (worked out after the results).`;

    document.getElementById("models-table-caption").textContent =
      `Headline results across ${s.turns} market turns and ${fmtInt(s.calm_days)} calm days (out of ${fmtInt(s.forecast_days)} forecast days, ${firstYear} to ${endYear}). In made-up markets, the 95% calm-cost ranges held the truth only ${RESULTS_EXTRA.simCostCoverageLowPct}% to ${RESULTS_EXTRA.simCostCoverageHighPct}% of the time.`;

    const meta = data.made_from;
    document.getElementById("footer-meta").textContent =
      `Not investment advice. Numbers loaded from site/data.json (commit ${meta.commit}, run ${meta.date}, forecasts ${s.first_forecast} to ${s.data_end}).`;
  }

  // ---- Post-results panel (items 1, 3, 6, 9): reads worked_out_later from data.json; hidden if missing ----
  function renderPostHocPanel(data) {
    const panel = document.getElementById("post-hoc-panel");
    if (!panel) return;

    const fhs = data.models["FHS full"];
    const hs = data.models["HS full"];
    const garch = data.models["GARCH full"];
    const ewma = data.models["EWMA full"];
    const ml = data.models["ML full"];

    const hasDailyChange =
      typeof fhs.worked_out_later?.average_daily_change === "number" &&
      typeof hs.worked_out_later?.average_daily_change === "number";
    const hasAllDaysCost =
      typeof fhs.worked_out_later?.cost_all_days === "number" &&
      typeof hs.worked_out_later?.cost_all_days === "number";
    const scaledOrder = [
      ["GARCH", garch],
      ["EWMA", ewma],
      ["FHS", fhs],
      ["ML", ml],
      ["HS", hs]
    ].filter(([, m]) => typeof m.worked_out_later?.if_beaten_on_1_percent?.calm_cost === "number");
    const hasScaled1Pct = scaledOrder.length >= 2;

    if (!hasDailyChange && !hasAllDaysCost && !hasScaled1Pct) {
      panel.hidden = true;
      panel.replaceChildren();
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

    if (hasDailyChange) {
      const box = document.createElement("div");
      box.className = "post-hoc-item";
      const h4 = document.createElement("h4");
      h4.textContent = "A jumpier daily number";
      const p = document.createElement("p");
      p.textContent =
        `The real price of speed is daily churn: FHS’s 99% VaR moves ${fmtPct1(fhs.worked_out_later.average_daily_change)} on an average day, against ${fmtPct1(hs.worked_out_later.average_daily_change)} for HS.`;
      box.append(h4, p);
      grid.appendChild(box);
    }

    if (hasAllDaysCost) {
      const box = document.createElement("div");
      box.className = "post-hoc-item";
      const h4 = document.createElement("h4");
      h4.textContent = "Average cost across all days";
      const p = document.createElement("p");
      p.textContent =
        `FHS’s saving is on calm days only. Over all days the two can’t be told apart (FHS averages ${fmt2(fhs.worked_out_later.cost_all_days)} per 100, HS ${fmt2(hs.worked_out_later.cost_all_days)}), because FHS holds more when markets are rough.`;
      box.append(h4, p);
      grid.appendChild(box);
    }

    if (hasScaled1Pct) {
      const box = document.createElement("div");
      box.className = "post-hoc-item";
      const h4 = document.createElement("h4");
      h4.textContent = "If each model were beaten on 1% of days";
      const listStr = scaledOrder
        .map(([lbl, m]) => `${lbl} ${fmt2(m.worked_out_later.if_beaten_on_1_percent.calm_cost)}`)
        .join(", ");
      const p = document.createElement("p");
      p.textContent =
        `Scaled in hindsight so losses beat each model on 1% of days, calm cost would be: ${listStr}. Being too low explains most of EWMA and GARCH’s raw cost lead over FHS.`;
      box.append(h4, p);
      grid.appendChild(box);
    }

    panel.appendChild(grid);
  }

  // ---- 1. Strip-chart: average turn (day -5 to day 60) ----
  function findFirstCrossDay(path, threshold = 0.8) {
    for (let i = 5; i < path.length; i++) {
      if (path[i] >= threshold) return i - 5;
    }
    return null;
  }

  function updateStripDayUI(day) {
    state.currentDay = day;
    const idx = day + 5;
    const fhsPath = state.data.models["FHS full"].path;
    const hsPath = state.data.models["HS full"].path;
    const fhsVal = fhsPath[idx];
    const hsVal = hsPath[idx];
    const fhsCross = findFirstCrossDay(fhsPath, 0.8);

    const scrubber = document.getElementById("day-scrubber");
    if (Number(scrubber.value) !== day) scrubber.value = String(day);
    document.getElementById("scrubber-readout").textContent =
      day === 0 ? "Day 0 (shock)" : day < 0 ? `Day ${day}` : `Day +${day}`;

    const latchFhs = document.getElementById("latch-fhs");
    const latchFhsText = document.getElementById("latch-fhs-text");
    const fhsTripped = fhsCross !== null && day >= fhsCross;
    latchFhs.dataset.state = fhsTripped ? "tripped" : "silent";
    if (fhsTripped) {
      latchFhsText.textContent = `${fmtPct0(fhsVal)} of needed (average line passes 80% on day ${fhsCross})`;
    } else {
      latchFhsText.textContent = `${fmtPct0(fhsVal)} of needed (below 80%)`;
    }

    const latchHs = document.getElementById("latch-hs");
    const latchHsText = document.getElementById("latch-hs-text");
    latchHs.dataset.state = "silent";
    latchHsText.textContent = `${fmtPct0(hsVal)} of needed (never reached 80%)`;

    document.querySelectorAll("#strip-legend [data-line]").forEach((el) => {
      el.textContent = `${MODEL_META[el.dataset.line].short} (${fmtPct0(state.data.models[el.dataset.line].path[idx])})`;
    });

    const playhead = document.getElementById("strip-playhead");
    if (playhead && state.stripGeom) {
      const { xOf, yOf } = state.stripGeom;
      const px = xOf(day);
      const line = playhead.querySelector("line");
      const dotFhs = playhead.querySelector('[data-dot="fhs"]');
      const dotHs = playhead.querySelector('[data-dot="hs"]');
      if (line) {
        line.setAttribute("x1", px);
        line.setAttribute("x2", px);
      }
      if (dotFhs) {
        dotFhs.setAttribute("cx", px);
        dotFhs.setAttribute("cy", yOf(fhsVal));
      }
      if (dotHs) {
        dotHs.setAttribute("cx", px);
        dotHs.setAttribute("cy", yOf(hsVal));
      }
    }
  }

  function renderStripChart() {
    const stage = document.getElementById("strip-stage");
    const svg = document.getElementById("strip-svg");
    if (!stage || !svg || !state.data) return;

    // Clear explicit attributes before measuring container so resize never locks wider width
    svg.removeAttribute("width");
    const width = Math.max(280, Math.floor(stage.getBoundingClientRect().width));
    const compact = width < 520;
    const height = compact ? 290 : 330;
    const pad = {
      top: 34,
      right: compact ? 14 : 92,
      bottom: 44,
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

    // Days 1 to 20 shaded calibration window
    const x1 = xOf(1);
    const x20 = xOf(20);
    svg.appendChild(svgEl("rect", {
      x: x1,
      y: pad.top,
      width: Math.max(2, x20 - x1),
      height: plotH,
      fill: "#EDF2F7"
    }));
    svg.appendChild(svgEl("text", {
      x: compact ? xOf(12) : (x1 + x20) / 2 + 12,
      y: pad.top - 10,
      "text-anchor": "middle",
      "font-size": "12",
      "font-weight": "600",
      fill: "#4B5761"
    }, compact ? "Days 1–20" : "First 20 days (needed level)"));

    // Y gridlines (solid 1px hairlines per dataviz rules)
    const yTicks = [0, 0.2, 0.4, 0.6, 0.8, 1.0];
    for (const tv of yTicks) {
      const ty = yOf(tv);
      if (tv !== 0.8) {
        svg.appendChild(svgEl("line", {
          x1: pad.left,
          x2: width - pad.right,
          y1: ty,
          y2: ty,
          stroke: tv === 0 ? "#8D9AA4" : "#E4E8EC",
          "stroke-width": tv === 0 ? "1.2" : "1"
        }));
      }
      svg.appendChild(svgEl("text", {
        x: pad.left - 8,
        y: ty + 4,
        "text-anchor": "end",
        "font-size": "12",
        fill: tv === 0.8 ? "#9C2512" : "#4B5761",
        "font-weight": tv === 0.8 ? "700" : "400",
        class: "tnum"
      }, `${Math.round(tv * 100)}%`));
    }

    // Day 0 vertical shock trigger line
    const x0 = xOf(0);
    svg.appendChild(svgEl("line", {
      x1: x0,
      x2: x0,
      y1: pad.top,
      y2: pad.top + plotH,
      stroke: "#161C20",
      "stroke-width": "1.25"
    }));
    svg.appendChild(svgEl("text", {
      x: x0 - 4,
      y: pad.top - 10,
      "text-anchor": "end",
      "font-size": "12",
      "font-weight": "700",
      fill: "#161C20"
    }, compact ? "0" : "Shock (0)"));

    // 80% threshold reference line
    const y80 = yOf(0.8);
    svg.appendChild(svgEl("line", {
      x1: pad.left,
      x2: width - pad.right,
      y1: y80,
      y2: y80,
      stroke: "#D1491F",
      "stroke-width": "1.75",
      "stroke-dasharray": "6 4"
    }));
    svg.appendChild(svgEl("text", {
      x: width - pad.right - 2,
      y: y80 - 7,
      "text-anchor": "end",
      "font-size": "12",
      "font-weight": "600",
      fill: "#9C2512"
    }, compact ? "80% needed" : "80% of what the first 20 days needed"));

    // X-axis ticks
    const xTicks = compact ? [-5, 0, 20, 40, 60] : [-5, 0, 10, 20, 30, 40, 50, 60];
    for (const d of xTicks) {
      const tx = xOf(d);
      svg.appendChild(svgEl("line", {
        x1: tx,
        x2: tx,
        y1: pad.top + plotH,
        y2: pad.top + plotH + 5,
        stroke: "#8D9AA4",
        "stroke-width": "1"
      }));
      svg.appendChild(svgEl("text", {
        x: tx,
        y: pad.top + plotH + 20,
        "text-anchor": "middle",
        "font-size": "12",
        fill: "#4B5761",
        class: "tnum"
      }, d === 0 ? "0" : d > 0 ? `+${d}` : String(d)));
    }
    svg.appendChild(svgEl("text", {
      x: pad.left + plotW / 2,
      y: height - 6,
      "text-anchor": "middle",
      "font-size": "12",
      fill: "#4B5761"
    }, "Trading days from shock"));

    // Trace layer (420ms initial entrance sweep when reduced-motion is off)
    const traceGroup = svgEl("g", { class: "trace-reveal" });
    if (!state.hasEnteredStrip && !prefersReducedMotion()) {
      traceGroup.classList.add("is-entering");
    }
    state.hasEnteredStrip = true;

    const toPolylinePoints = (path) =>
      path.map((v, i) => `${xOf(i - 5).toFixed(1)},${yOf(v).toFixed(1)}`).join(" ");

    if (state.showAllStrip) {
      for (const [name, dash] of OTHER_LINES) {
        const meta = MODEL_META[name];
        const path = state.data.models[name].path;
        traceGroup.appendChild(svgEl("polyline", {
          points: toPolylinePoints(path),
          fill: "none",
          stroke: meta.color,
          "stroke-width": "1.75",
          "stroke-dasharray": dash,
          "stroke-linejoin": "round",
          "stroke-linecap": "round"
        }));
      }
    }

    const hsPath = state.data.models["HS full"].path;
    traceGroup.appendChild(svgEl("polyline", {
      points: toPolylinePoints(hsPath),
      fill: "none",
      stroke: "#49545E",
      "stroke-width": "2.5",
      "stroke-linejoin": "round",
      "stroke-linecap": "round"
    }));

    const fhsPath = state.data.models["FHS full"].path;
    traceGroup.appendChild(svgEl("polyline", {
      points: toPolylinePoints(fhsPath),
      fill: "none",
      stroke: "#1B66C2",
      "stroke-width": "2.75",
      "stroke-linejoin": "round",
      "stroke-linecap": "round"
    }));

    const crossDay = findFirstCrossDay(fhsPath, 0.8);
    if (crossDay !== null) {
      traceGroup.appendChild(svgEl("circle", {
        cx: xOf(crossDay),
        cy: yOf(fhsPath[crossDay + 5]),
        r: "5",
        fill: "#1B66C2",
        stroke: "#FFFFFF",
        "stroke-width": "2"
      }));
    }

    if (!compact) {
      const fhsEnd = fhsPath[fhsPath.length - 1];
      const hsEnd = hsPath[hsPath.length - 1];
      traceGroup.appendChild(svgEl("text", {
        x: xOf(60) + 8,
        y: yOf(fhsEnd) + 4,
        "font-size": "12.5",
        "font-weight": "700",
        fill: "#161C20"
      }, `FHS (${fmtPct0(fhsEnd)})`));
      traceGroup.appendChild(svgEl("text", {
        x: xOf(60) + 8,
        y: yOf(hsEnd) + 4,
        "font-size": "12.5",
        "font-weight": "700",
        fill: "#4B5761"
      }, `HS (${fmtPct0(hsEnd)})`));
    }

    svg.appendChild(traceGroup);

    const ph = svgEl("g", { id: "strip-playhead", "pointer-events": "none" });
    ph.appendChild(svgEl("line", {
      x1: xOf(state.currentDay),
      x2: xOf(state.currentDay),
      y1: pad.top,
      y2: pad.top + plotH,
      stroke: "#161C20",
      "stroke-width": "1",
      "stroke-opacity": "0.45"
    }));
    ph.appendChild(svgEl("circle", {
      "data-dot": "hs",
      cx: xOf(state.currentDay),
      cy: yOf(hsPath[state.currentDay + 5]),
      r: "4.5",
      fill: "#49545E",
      stroke: "#FFFFFF",
      "stroke-width": "2"
    }));
    ph.appendChild(svgEl("circle", {
      "data-dot": "fhs",
      cx: xOf(state.currentDay),
      cy: yOf(fhsPath[state.currentDay + 5]),
      r: "5.5",
      fill: "#1B66C2",
      stroke: "#FFFFFF",
      "stroke-width": "2"
    }));
    svg.appendChild(ph);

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
      updateStripDayUI(clamped);
    };
    hitRect.addEventListener("pointermove", (ev) => {
      if (ev.pointerType === "mouse") pickDayFromEvent(ev);
    });
    hitRect.addEventListener("click", pickDayFromEvent);
    svg.appendChild(hitRect);

    updateStripDayUI(state.currentDay);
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
      updateStripDayUI(60);
      return;
    }
    if (btn) btn.textContent = "Stop replay";
    const startMs = performance.now();
    const durationMs = 2400;
    const step = (now) => {
      const t = Math.min(1, (now - startMs) / durationMs);
      const day = Math.round(-5 + t * 65);
      updateStripDayUI(day);
      if (t < 1) {
        state.replayRaf = requestAnimationFrame(step);
      } else {
        state.replayRaf = null;
        if (btn) btn.textContent = "Replay shock";
      }
    };
    state.replayRaf = requestAnimationFrame(step);
  }

  // ---- 2. Headline Chart: Days Late vs Calm Cost ----
  function renderScatterDetail(modelKey) {
    state.selectedModel = modelKey;
    const m = state.data.models[modelKey];
    const meta = MODEL_META[modelKey];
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
      badge.className = "badge badge-warn";
      badge.textContent = `▲ Too low: beaten ${fmtPct1(m.share_beaten)} of days`;
    } else if (m.speed === "faster") {
      badge.className = "badge badge-ok";
      badge.textContent = `● Faster than HS (beaten ${fmtPct1(m.share_beaten)})`;
    } else if (modelKey === "HS full") {
      badge.className = "badge badge-neutral";
      badge.textContent = "■ Baseline reference";
    } else {
      badge.className = "badge badge-neutral";
      badge.textContent = `◇ Beaten ${fmtPct1(m.share_beaten)} of days`;
    }
    head.appendChild(badge);
    box.appendChild(head);

    const desc = document.createElement("p");
    desc.className = "detail-desc";
    desc.textContent = meta.explain;
    box.appendChild(desc);

    const metrics = document.createElement("div");
    metrics.className = "detail-metrics tnum";

    const lateLabel =
      m.late.mean >= 60
        ? "60+ (never caught up)"
        : `${missed > 0 ? "at least " : ""}${fmt1(m.late.mean)} mean (${fmt1(m.late.range95[0])} to ${fmt1(m.late.range95[1])}), median ${fmtInt(m.late.median)}`;

    const items = [
      ["Days late", lateLabel],
      ["Missed 60d window", `${missed} of ${turns} turns`],
      ["Calm cost", `${fmt2(m.cost)} per 100 (${fmt2(m.cost_range95[0])} to ${fmt2(m.cost_range95[1])})`],
      ["Late at equal cost", m.late_equal_cost >= 60 ? "60+" : `${fmt1(m.late_equal_cost)} days`],
      ["Verdict vs. HS", m.speed === null ? "Baseline" : m.speed.replace("'", "’")]
    ];

    if (typeof m.worked_out_later?.average_daily_change === "number") {
      items.push(["Avg. daily move (post-run)", fmtPct1(m.worked_out_later.average_daily_change)]);
    }
    if (typeof m.worked_out_later?.cost_all_days === "number") {
      items.push(["All-days cost (post-run)", `${fmt2(m.worked_out_later.cost_all_days)} per 100`]);
    }
    if (typeof m.worked_out_later?.if_beaten_on_1_percent?.calm_cost === "number") {
      items.push(["Calm cost if 1% beaten (post-run)", fmt2(m.worked_out_later.if_beaten_on_1_percent.calm_cost)]);
    }

    for (const [k, v] of items) {
      const span = document.createElement("span");
      span.className = "detail-metric";
      const lbl = document.createElement("span");
      lbl.textContent = `${k}: `;
      const val = document.createElement("strong");
      val.textContent = v;
      span.append(lbl, val);
      metrics.appendChild(span);
    }
    box.appendChild(metrics);

    document.querySelectorAll(".scatter-point").forEach((node) => {
      node.classList.toggle("is-selected", node.dataset.model === modelKey);
    });
  }

  function makeMarkerGlyph(shape, cx, cy, color) {
    if (shape === "circle") {
      return svgEl("circle", {
        cx,
        cy,
        r: "6.5",
        fill: color,
        stroke: "#FFFFFF",
        "stroke-width": "2"
      });
    }
    if (shape === "square") {
      return svgEl("rect", {
        x: cx - 6,
        y: cy - 6,
        width: "12",
        height: "12",
        fill: color,
        stroke: "#FFFFFF",
        "stroke-width": "2"
      });
    }
    if (shape === "diamond") {
      const d = 7.5;
      const pts = `${cx},${cy - d} ${cx + d},${cy} ${cx},${cy + d} ${cx - d},${cy}`;
      return svgEl("polygon", {
        points: pts,
        fill: "#FFFFFF",
        stroke: color,
        "stroke-width": "2.4"
      });
    }
    const pts = `${cx},${cy - 7.5} ${cx + 7.5},${cy + 6} ${cx - 7.5},${cy + 6}`;
    return svgEl("polygon", {
      points: pts,
      fill: "#FFFFFF",
      stroke: color,
      "stroke-width": "2.4",
      "stroke-linejoin": "round"
    });
  }

  function renderScatterChart() {
    const stage = document.getElementById("scatter-stage");
    const svg = document.getElementById("scatter-svg");
    if (!stage || !svg || !state.data) return;

    svg.removeAttribute("width");
    const width = Math.max(280, Math.floor(stage.getBoundingClientRect().width));
    const compact = width < 520;
    const height = compact ? 330 : 380;
    const pad = {
      top: 28,
      right: compact ? 18 : 28,
      bottom: 48,
      left: compact ? 44 : 58
    };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    const xMin = 0.85;
    const xMax = 2.25;
    const yMin = 0;
    const yMax = 64;

    const xOf = (v) => pad.left + ((v - xMin) / (xMax - xMin)) * plotW;
    const yOf = (v) => pad.top + (1 - (v - yMin) / (yMax - yMin)) * plotH;

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", String(width));
    svg.setAttribute("height", String(height));
    svg.replaceChildren();

    // Top "60+ never caught up" band
    const y60 = yOf(60);
    svg.appendChild(svgEl("rect", {
      x: pad.left,
      y: pad.top,
      width: plotW,
      height: Math.max(2, y60 - pad.top + 8),
      fill: "#F4F6F8"
    }));
    svg.appendChild(svgEl("line", {
      x1: pad.left,
      x2: width - pad.right,
      y1: y60,
      y2: y60,
      stroke: "#8D9AA4",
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
          stroke: tv === 0 ? "#8D9AA4" : "#E4E8EC",
          "stroke-width": tv === 0 ? "1.2" : "1"
        }));
      }
      svg.appendChild(svgEl("text", {
        x: pad.left - 8,
        y: ty + 4,
        "text-anchor": "end",
        "font-size": "12",
        fill: "#4B5761",
        class: "tnum"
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
        stroke: "#E4E8EC",
        "stroke-width": "1"
      }));
      svg.appendChild(svgEl("text", {
        x: tx,
        y: pad.top + plotH + 20,
        "text-anchor": "middle",
        "font-size": "12",
        fill: "#4B5761",
        class: "tnum"
      }, fmt1(tv)));
    }

    svg.appendChild(svgEl("text", {
      x: pad.left + plotW / 2,
      y: height - 6,
      "text-anchor": "middle",
      "font-size": "12.5",
      fill: "#4B5761"
    }, compact ? "Calm-time 99% VaR (per 100)" : "Calm-time cost (average 99% VaR per 100 of notional)"));

    svg.appendChild(svgEl("text", {
      x: pad.left,
      y: pad.top - 10,
      "text-anchor": "start",
      "font-size": "12",
      "font-weight": "600",
      fill: "#4B5761"
    }, "Average days late (60+ = never caught up)"));

    svg.appendChild(svgEl("text", {
      x: pad.left + 8,
      y: pad.top + plotH - 10,
      "text-anchor": "start",
      "font-size": "12",
      fill: "#4B5761"
    }, compact ? "Faster, lower calm cost" : "Faster response, lower calm cost"));

    // Layer 1: 95% CI whiskers
    const whiskerLayer = svgEl("g", { "pointer-events": "none" });
    for (const key of MODEL_ORDER) {
      const m = state.data.models[key];
      const meta = MODEL_META[key];
      const cx = xOf(m.cost);
      const cy = yOf(m.late.mean);
      const xLo = xOf(m.cost_range95[0]);
      const xHi = xOf(m.cost_range95[1]);
      const yLo = yOf(m.late.range95[0]);
      const yHi = yOf(m.late.range95[1]);

      whiskerLayer.appendChild(svgEl("line", {
        x1: xLo, x2: xHi, y1: cy, y2: cy,
        stroke: meta.color, "stroke-width": "1.6", "stroke-opacity": "0.42"
      }));
      whiskerLayer.appendChild(svgEl("line", {
        x1: xLo, x2: xLo, y1: cy - 3.5, y2: cy + 3.5,
        stroke: meta.color, "stroke-width": "1.4", "stroke-opacity": "0.42"
      }));
      whiskerLayer.appendChild(svgEl("line", {
        x1: xHi, x2: xHi, y1: cy - 3.5, y2: cy + 3.5,
        stroke: meta.color, "stroke-width": "1.4", "stroke-opacity": "0.42"
      }));

      if (m.late.range95[1] > m.late.range95[0]) {
        whiskerLayer.appendChild(svgEl("line", {
          x1: cx, x2: cx, y1: yLo, y2: yHi,
          stroke: meta.color, "stroke-width": "1.6", "stroke-opacity": "0.42"
        }));
        whiskerLayer.appendChild(svgEl("line", {
          x1: cx - 3.5, x2: cx + 3.5, y1: yLo, y2: yLo,
          stroke: meta.color, "stroke-width": "1.4", "stroke-opacity": "0.42"
        }));
        whiskerLayer.appendChild(svgEl("line", {
          x1: cx - 3.5, x2: cx + 3.5, y1: yHi, y2: yHi,
          stroke: meta.color, "stroke-width": "1.4", "stroke-opacity": "0.42"
        }));
      }
    }
    svg.appendChild(whiskerLayer);

    // Non-colliding label offsets verified across 360, 390, 768, 1440 px
    const labelOffsets = {
      "FHS full":   { dx: 18,  dy: -8,  anchor: "start",  tag: "FHS (1.2%)" },
      "GARCH full": { dx: 12,  dy: -8,  anchor: "start",  tag: "GARCH (2.3%)" },
      "EWMA full":  { dx: 12,  dy: -8,  anchor: "start",  tag: "EWMA (2.5%)" },
      "ML full":    { dx: 12,  dy: -8,  anchor: "start",  tag: "ML (1.9%)" },
      "VC delta":   { dx: 0,   dy: 22, anchor: "middle", tag: "VC (2.8%)" },
      "MC full":    { dx: -10, dy: 22, anchor: "end",    tag: "MC (1.8%)" },
      "HS full":    { dx: 10,  dy: 22, anchor: "start",  tag: "HS baseline (1.4%)" }
    };

    if (compact) {
      labelOffsets["GARCH full"] = { dx: 11, dy: -8,  anchor: "start",  tag: "GARCH" };
      labelOffsets["EWMA full"]  = { dx: 11, dy: -8,  anchor: "start",  tag: "EWMA" };
      labelOffsets["FHS full"]   = { dx: 18, dy: -8,  anchor: "start",  tag: "FHS" };
      labelOffsets["ML full"]    = { dx: 12, dy: -8,  anchor: "start",  tag: "ML" };
      labelOffsets["VC delta"]   = { dx: 0,  dy: 22, anchor: "middle", tag: "VC" };
      labelOffsets["MC full"]    = { dx: -8, dy: 22, anchor: "end",    tag: "MC" };
      labelOffsets["HS full"]    = { dx: 8,  dy: 22, anchor: "start",  tag: "HS" };
    }

    // Layer 2: interactive points (44x44px hit targets + keyboard focus + direct labels)
    for (const key of MODEL_ORDER) {
      const m = state.data.models[key];
      const meta = MODEL_META[key];
      const cx = xOf(m.cost);
      const cy = yOf(m.late.mean);
      const off = labelOffsets[key];

      const g = svgEl("g", {
        class: `scatter-point${state.selectedModel === key ? " is-selected" : ""}`,
        "data-model": key,
        role: "button",
        tabindex: "0",
        "aria-label": `${meta.full}: ${m.late.mean >= 60 ? "never caught up within 60 days" : `${fmt1(m.late.mean)} days late`}, calm cost ${fmt2(m.cost)}, beaten ${fmtPct1(m.share_beaten)} of days`
      });

      g.appendChild(svgEl("rect", {
        x: cx - 22,
        y: cy - 22,
        width: "44",
        height: "44",
        fill: "transparent"
      }));

      g.appendChild(svgEl("circle", {
        cx, cy, r: "13",
        fill: "none",
        stroke: "#161C20",
        "stroke-width": "2",
        class: "pt-focus-ring"
      }));

      g.appendChild(makeMarkerGlyph(meta.shape, cx, cy, meta.color));

      g.appendChild(svgEl("text", {
        x: cx + off.dx,
        y: cy + off.dy,
        "text-anchor": off.anchor,
        "font-size": "12",
        "font-weight": key === "FHS full" || key === "HS full" ? "700" : "600",
        fill: "#161C20"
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

  // ---- 3. Every turn matrix (10 turns x 7 models) ----
  function renderTurnMatrix(data) {
    const tbody = document.getElementById("turn-matrix-body");
    if (!tbody) return;
    tbody.replaceChildren();

    data.turns.forEach((turnDate, i) => {
      const tr = document.createElement("tr");

      const th = document.createElement("th");
      th.scope = "row";
      th.className = "tnum";
      th.textContent = fmtDateShort(turnDate);
      tr.appendChild(th);

      for (const key of MODEL_ORDER) {
        const days = data.models[key].late.each[i];
        const meta = MODEL_META[key];
        const td = document.createElement("td");
        td.className = "turn-cell tnum";
        td.dataset.model = meta.short;

        if (days >= 60) {
          td.classList.add("turn-cell-stuck");
          td.title = `${meta.short} on ${turnDate}: not within 60 days`;
          td.textContent = "60+";
          const sr = document.createElement("span");
          sr.className = "sr-only";
          sr.textContent = " (not within 60 days)";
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

  // ---- 4. Full accessible comparison table ----
  function renderModelsTable(data) {
    const tbody = document.getElementById("models-table-body");
    if (!tbody) return;
    tbody.replaceChildren();
    const turns = data.sample.turns;

    for (const key of MODEL_ORDER) {
      const m = data.models[key];
      const meta = MODEL_META[key];
      const missed = Math.round(m.late.stuck * turns);
      const tr = document.createElement("tr");

      const th = document.createElement("th");
      th.scope = "row";
      const nameSpan = document.createElement("span");
      nameSpan.className = "model-cell-name";
      nameSpan.textContent = meta.full;
      const noteSpan = document.createElement("span");
      noteSpan.className = "model-cell-note";
      noteSpan.textContent = meta.explain;
      th.append(nameSpan, noteSpan);
      tr.appendChild(th);

      const tdMean = document.createElement("td");
      tdMean.className = "num-col tnum";
      tdMean.dataset.label = "Mean days late";
      tdMean.textContent = m.late.mean >= 60 ? "60+" : `${missed > 0 ? "≥ " : ""}${fmt1(m.late.mean)}`;
      const meanSub = document.createElement("span");
      meanSub.className = "sub-val";
      meanSub.textContent = m.late.mean >= 60
        ? "(all 60+)"
        : `(${fmt1(m.late.range95[0])} to ${fmt1(m.late.range95[1])})`;
      tdMean.appendChild(meanSub);
      tr.appendChild(tdMean);

      const tdMed = document.createElement("td");
      tdMed.className = "num-col tnum";
      tdMed.dataset.label = "Median";
      tdMed.textContent = m.late.median >= 60 ? "60+" : fmtInt(m.late.median);
      tr.appendChild(tdMed);

      const tdMiss = document.createElement("td");
      tdMiss.className = "num-col tnum";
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
      tdCost.className = "num-col tnum";
      tdCost.dataset.label = "Calm cost per 100";
      tdCost.textContent = fmt2(m.cost);
      const costSub = document.createElement("span");
      costSub.className = "sub-val";
      costSub.textContent = `(${fmt2(m.cost_range95[0])} to ${fmt2(m.cost_range95[1])})`;
      tdCost.appendChild(costSub);
      tr.appendChild(tdCost);

      const tdEq = document.createElement("td");
      tdEq.className = "num-col tnum";
      tdEq.dataset.label = "Late at equal cost";
      tdEq.textContent = m.late_equal_cost >= 60 ? "60+" : fmt1(m.late_equal_cost);
      tr.appendChild(tdEq);

      const tdBeat = document.createElement("td");
      tdBeat.className = "num-col tnum";
      tdBeat.dataset.label = "Days beaten (target 1.0%)";
      tdBeat.textContent = fmtPct1(m.share_beaten);
      if (m.share_beaten > 0.02) {
        const lowNote = document.createElement("span");
        lowNote.className = "sub-val";
        lowNote.style.color = "var(--warn-ink)";
        lowNote.textContent = "Too low";
        tdBeat.appendChild(lowNote);
      }
      tr.appendChild(tdBeat);

      tbody.appendChild(tr);
    }
  }

  // ---- 5. Seven predictions (H1-H7) ----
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
      `We wrote and pushed seven predictions and the exact judging rules before running any model on real market data. ${failedCount} failed and ${heldCount} held.`;

    const rows = [
      {
        code: "H1",
        held: h.H1,
        claim: "EWMA, GARCH, and FHS each catch up sooner than HS.",
        outcome: `FHS (at least ${fmt1(fhs.late.mean)} days) and GARCH (at least ${fmt1(garch.late.mean)} days) passed the speed rule, but EWMA (at least ${fmt1(ewma.late.mean)} days) ended in “can’t tell”. Because all three had to pass, H1 failed.`
      },
      {
        code: "H2",
        held: h.H2,
        claim: "Faster models pay for it with a higher calm-time cost than HS.",
        outcome: `All three were cheaper on calm days than HS (${fmt2(hs.cost)}): FHS held ${fmt2(fhs.cost)}, GARCH ${fmt2(garch.cost)}, and EWMA ${fmt2(ewma.cost)}. We wrote beforehand that we expected this common view to fail.`
      },
      {
        code: "H3",
        held: h.H3,
        claim: "Rescaled to the same calm-time cost as HS, FHS is still faster.",
        outcome: `At equal calm cost, FHS averaged ${fmt1(fhs.late_equal_cost)} days late against 60+ for HS (exact sign-flip p = ${RESULTS_EXTRA.h3P.toFixed(4)}).`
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
        outcome: `Over days 1 to 20 after all ${data.sample.turns} turns, the delta-gamma shortcut cut FHS VaR by ${Math.abs(RESULTS_EXTRA.h5ChangePct).toFixed(1)}% compared with full repricing.`
      },
      {
        code: "H6",
        held: h.H6,
        claim: "Machine learning trees react later than FHS.",
        outcome: `ML averaged at least ${fmt1(ml.late.mean)} days late against at least ${fmt1(fhs.late.mean)} for FHS, but with only ${data.sample.turns} turns the sign-flip test could not separate them (p = ${RESULTS_EXTRA.h6P.toFixed(2)}).`
      },
      {
        code: "H7",
        held: h.H7,
        claim: "Minimising expected shortfall does not beat minimum variance out of sample after costs.",
        outcome: `Out-of-sample 97.5% expected shortfall differed by ${RESULTS_EXTRA.h7GapPctPts} percentage points (95% range ${RESULTS_EXTRA.h7RangePctPts[0]} to +${RESULTS_EXTRA.h7RangePctPts[1]}, including zero).`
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
      out.className = "pred-outcome";
      out.textContent = r.outcome;
      body.append(claim, out);

      const status = document.createElement("span");
      status.className = `pred-status badge ${r.held ? "badge-ok" : "badge-fail"}`;
      status.textContent = r.held ? "✓ Held" : "✕ Failed";

      li.append(code, body, status);
      list.appendChild(li);
    }
  }

  function wireControls() {
    document.getElementById("btn-replay").addEventListener("click", startReplay);

    document.getElementById("btn-toggle-all").addEventListener("click", (ev) => {
      state.showAllStrip = !state.showAllStrip;
      showOtherLinesInLegend();
      ev.currentTarget.setAttribute("aria-pressed", String(state.showAllStrip));
      ev.currentTarget.textContent = state.showAllStrip ? "Show FHS and HS only" : "Show all 7 models";
      renderStripChart();
    });

    document.getElementById("day-scrubber").addEventListener("input", (ev) => {
      stopReplay();
      updateStripDayUI(Number(ev.target.value));
    });

    let resizeTimer = null;
    const redrawCharts = () => {
      if (!state.data) return;
      renderStripChart();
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
      wireControls();
      renderStripChart();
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
