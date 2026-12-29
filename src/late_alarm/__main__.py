"""One command from raw data to results: `python -m late_alarm`, or `--simulated` for a made-up market."""

import argparse
import json
import math
import os
import platform
import subprocess
from datetime import date
from pathlib import Path

import pandas as pd

from late_alarm import data, judge, models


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


def write(results, folder):
    folder.mkdir(exist_ok=True)
    results = publishable(results)
    text = json.dumps(results, indent=1, allow_nan=False)
    (folder / "results.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    tables = {
        "models": judge.model_table(results),
        "shocks": pd.json_normalize(results["shocks"]),
        "hypotheses": pd.DataFrame([{"hypothesis": h, "held": r["held"]} for h, r in results["hypotheses"].items()]),
    }
    for name, table in tables.items():
        table.to_csv(folder / f"{name}.csv", index=False, lineterminator="\n")


def main():
    parser = argparse.ArgumentParser(prog="late_alarm", description=__doc__)
    parser.add_argument("--simulated", action="store_true", help="use a made-up market instead of raw/")
    simulated = parser.parse_args().simulated
    made_from = {"commit": commit(), "date": str(date.today()), "machine": machine(), "simulated_market": simulated}

    market = data.simulate(judge.SEED, 9197) if simulated else data.load("raw")
    forecasts, profit = models.run(market)
    results = {"made_from": made_from, **judge.judge(market, forecasts, profit["full"])}
    # Job F6 adds the portfolio choice here: results["portfolio"] = ..., and H7 to results["hypotheses"].

    folder = Path("results-simulated" if simulated else "results")
    write(results, folder)
    print(judge.model_table(results).to_string(index=False, float_format="%.3g"))
    print({name: "held" if h["held"] else "failed" for name, h in results["hypotheses"].items()})
    print(f"Wrote {folder}/")


if __name__ == "__main__":
    main()
