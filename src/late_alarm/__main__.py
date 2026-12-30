"""One command from raw data to results: `python -m late_alarm`, or `--simulated` for a made-up market."""

import argparse
import json
import math
import os
import platform
import subprocess
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from late_alarm import data, explain, judge, models, portfolio


def commit():
    """The code these results come from. scripts/wsl.sh copies the tree without .git, so pass GIT_COMMIT there."""
    if given := os.environ.get("GIT_COMMIT"):
        return given
    command = ["git", "describe", "--always", "--dirty", "--abbrev=40", "--exclude=*"]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def machine():
    cpuinfo = Path("/proc/cpuinfo")
    lines = cpuinfo.read_text().splitlines() if cpuinfo.exists() else []
    names = [line.split(":")[1].strip() for line in lines if line.startswith("model name")]
    return f"{names[0] if names else platform.processor()}, {platform.system()}, Python {platform.python_version()}"


def publishable(value):
    """Numbers to 4 digits, so that daily moves can't be worked back from them. JSON has no NaN, so that becomes null."""
    if isinstance(value, dict):
        return {key: publishable(v) for key, v in value.items()}
    if isinstance(value, list):
        return [publishable(v) for v in value]
    if isinstance(value, float):
        return float(f"{value:.4g}") if math.isfinite(value) else None
    return value


def for_page(results):
    """The part of the results that the web page in site/ draws."""
    models = {}
    for name in results["headline_models"]:
        m, later = results["models"][name], results["worked_out_later"][name]
        models[name] = {
            "late": {key: m["late"][key] for key in ("mean", "median", "range95", "stuck", "each")},
            "speed": m["late"].get("against_hs", {}).get("verdict"),
            "late_equal_cost": m["late_equal_cost"]["mean"],
            "cost": m["cost"]["calm_cost"],
            "cost_range95": m["cost"]["range95"]["calm_cost"],
            "price": m["cost"].get("calm_cost_against_hs", {}).get("verdict"),
            "share_beaten": m["tests"]["share_beaten"],
            "path": m["share_of_needed_days_-5_to_60"],
            "missed_after_all_shocks": results["also_reported"]["all_shocks"][name]["stuck"],
            "worked_out_later": {
                "cost_all_days": later["average_var"]["all_days"],
                "average_daily_change": later["average_daily_change"],
                "if_beaten_on_1_percent": later["if_beaten_on_1_percent"],
            },
        }
    turns = [shock["date"] for shock in results["shocks"] if shock["is_turn"]]
    return {
        "made_from": results["made_from"],
        "sample": results["sample"],
        "models": models,
        "turns": turns,
        "hypotheses": {name: h["held"] for name, h in results["hypotheses"].items()},
    }


def write(results, folder, page_folder):
    folder.mkdir(exist_ok=True)
    page_folder.mkdir(exist_ok=True)
    results = publishable(results)
    page = json.dumps(for_page(results), indent=1, allow_nan=False)
    (page_folder / "data.json").write_text(page + "\n", encoding="utf-8", newline="\n")
    text = json.dumps(results, indent=1, allow_nan=False)
    (folder / "results.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    tables = {
        "models": judge.model_table(results),
        "shocks": pd.json_normalize(results["shocks"]),
        "hypotheses": pd.DataFrame([{"hypothesis": h, "held": r["held"]} for h, r in results["hypotheses"].items()]),
    }
    for name, table in tables.items():
        table.to_csv(folder / f"{name}.csv", index=False, lineterminator="\n")


def after_turns(dates, shocks):
    """Days 1 to 20 after each turn."""
    turns = dates.get_indexer(pd.to_datetime([shock["date"] for shock in shocks if shock["is_turn"]]))
    return dates[np.unique(np.add.outer(turns, np.arange(1, 21)))]


def main():
    parser = argparse.ArgumentParser(prog="late_alarm", description=__doc__)
    parser.add_argument("--simulated", action="store_true", help="use a made-up market instead of raw/")
    simulated = parser.parse_args().simulated
    made_from = {"commit": commit(), "date": str(date.today()), "machine": machine(), "simulated_market": simulated}

    market = data.simulate(judge.SEED, 9197) if simulated else data.load("raw")
    forecasts, profit = models.run(market)
    # Daily values stay on this computer, for the check in R. The data's terms don't let us pass them on.
    daily = Path("daily-simulated" if simulated else "daily")
    daily.mkdir(exist_ok=True)
    market.to_csv(daily / "market.csv")
    profit.to_csv(daily / "profit.csv")
    forecasts.to_csv(daily / "forecasts.csv", index=False)

    results = {"made_from": made_from, **judge.judge(market, forecasts, profit["full"])}
    parts = explain.explain(market, profit["full"])
    results["profit_split"] = explain.summarise(parts, profit["full"], after_turns(market.index, results["shocks"]))
    results["portfolio"], results["hypotheses"]["H7"] = portfolio.compare(market)

    folder = Path("results-simulated" if simulated else "results")
    write(results, folder, folder if simulated else Path("site"))
    print(judge.model_table(results).to_string(index=False, float_format="%.3g"))
    print({name: "held" if h["held"] else "failed" for name, h in results["hypotheses"].items()})
    print(f"Wrote {folder}/")


if __name__ == "__main__":
    main()
