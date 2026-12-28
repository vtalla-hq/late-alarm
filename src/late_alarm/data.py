"""Load real market data via DuckDB and simulate markets with known true risk."""

from __future__ import annotations

import csv
import posixpath
import tempfile
import zipfile
from collections.abc import Mapping
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

YIELD_COLS = ("y3m", "y6m", "y1", "y2", "y3", "y5", "y7", "y10")
MARKET_COLS = ("ret", "vol", *YIELD_COLS)
STATE_COLS = ("sigma_ret", "sigma_level", "sigma_slope")

FRENCH_ZIP_NAME = "F-F_Research_Data_Factors_daily_CSV.zip"
FRENCH_MEMBER_NAME = "F-F_Research_Data_Factors_daily.csv"

TREASURY_TENOR_ALIASES: dict[str, tuple[str, ...]] = {
    "y3m": ("3 mo", "3 month", "3 months"),
    "y6m": ("6 mo", "6 month", "6 months"),
    "y1": ("1 yr", "1 year", "1 years"),
    "y2": ("2 yr", "2 year", "2 years"),
    "y3": ("3 yr", "3 year", "3 years"),
    "y5": ("5 yr", "5 year", "5 years"),
    "y7": ("7 yr", "7 year", "7 years"),
    "y10": ("10 yr", "10 year", "10 years"),
}

# Option volatility EWMA and simulation parameters.
VOL_DECAY = 0.97
TRADING_DAYS = 252.0
T_DF = 7.0
T_SCALE = float(np.sqrt((T_DF - 2.0) / T_DF))

RET_LR_VAR = 0.011**2
RET_ALPHA = 0.03
RET_LEVERAGE = 0.12
RET_BETA = 0.90
RET_OMEGA = (1.0 - RET_ALPHA - 0.5 * RET_LEVERAGE - RET_BETA) * RET_LR_VAR

LEVEL_LR_VAR = 0.00055**2
SLOPE_LR_VAR = 0.00040**2
YIELD_ALPHA = 0.05
YIELD_BETA = 0.93
LEVEL_OMEGA = (1.0 - YIELD_ALPHA - YIELD_BETA) * LEVEL_LR_VAR
SLOPE_OMEGA = (1.0 - YIELD_ALPHA - YIELD_BETA) * SLOPE_LR_VAR

LEVEL_LOADINGS = np.ones(8, dtype=np.float64)
SLOPE_LOADINGS = np.array([-0.50, -0.40, -0.25, -0.05, 0.10, 0.25, 0.38, 0.50], dtype=np.float64)
YIELD_TARGET = 0.04 + 0.008 * SLOPE_LOADINGS
YIELD_PULL = 0.001


def _sql_path() -> Path:
    for candidate in (
        Path(__file__).resolve().parents[2] / "sql" / "market.sql",
        Path.cwd() / "sql" / "market.sql",
    ):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Could not locate sql/market.sql")


def _q_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _q_str(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _treasury_select_sql(path: Path) -> str:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        try:
            header = next(csv.reader(f))
        except StopIteration as exc:
            raise ValueError(f"{path.name} row 1: empty Treasury CSV") from exc

    norm = [c.strip().lower() for c in header]
    date_matches = [i for i, h in enumerate(norm) if h == "date"]
    if len(date_matches) != 1:
        raise ValueError(f"{path.name} row 1: wrong header (expected single Date column, got {header!r})")
    date_col = header[date_matches[0]]

    tenor_cols: dict[str, str] = {}
    for key, aliases in TREASURY_TENOR_ALIASES.items():
        matches = [i for i, h in enumerate(norm) if h in aliases]
        if len(matches) != 1:
            raise ValueError(f"{path.name} row 1: wrong header (missing or duplicate {key} in {header!r})")
        tenor_cols[key] = header[matches[0]]

    selects = [
        f"{_q_str(path.name)} AS source_file",
        "ROW_NUMBER() OVER () + 1 AS row_num",
        f"TRIM({_q_ident(date_col)}) AS raw_date",
        *(f"TRIM({_q_ident(tenor_cols[k])}) AS {k}" for k in YIELD_COLS),
    ]
    csv_path = path.resolve().as_posix()
    return (
        f"SELECT {', '.join(selects)} "
        f"FROM read_csv({_q_str(csv_path)}, header=true, all_varchar=true, null_padding=true, strict_mode=false)"
    )


def _validate_zip_member(zf: zipfile.ZipFile, zip_name: str) -> str:
    names = zf.namelist()
    if not names:
        raise ValueError(f"{zip_name}: archive is empty")
    for name in names:
        if (
            not name
            or "\x00" in name
            or "\\" in name
            or "/" in name
            or ":" in name
            or ".." in posixpath.normpath(name).split("/")
        ):
            raise ValueError(f"{zip_name}: unsafe zip member name {name!r}")
    matches = [n for n in names if n.lower() == FRENCH_MEMBER_NAME.lower()]
    if len(matches) != 1 or len(names) != 1:
        raise ValueError(f"{zip_name}: expected single member {FRENCH_MEMBER_NAME!r}, found {names!r}")
    return matches[0]


def _extract_french_csv(zip_path: Path, tmp_dir: Path) -> tuple[Path, str, int, str, str, str]:
    with zipfile.ZipFile(zip_path, "r") as zf:
        member = _validate_zip_member(zf, zip_path.name)
        text = zf.read(member).decode("utf-8-sig")

    lines = text.splitlines()
    hdr_idx: int | None = None
    hdr_parts: list[str] = []
    for i, line in enumerate(lines):
        parts = [p.strip() for p in line.split(",")]
        lower = [p.lower() for p in parts]
        if len(parts) >= 5 and "mkt-rf" in lower and "rf" in lower:
            hdr_idx = i
            hdr_parts = parts
            break

    if hdr_idx is None:
        raise ValueError(f"{member} row 1: wrong header (expected Mkt-RF and RF columns)")

    lower_hdr = [p.lower() for p in hdr_parts]
    if lower_hdr[0] not in ("", "date"):
        raise ValueError(f"{member} row {hdr_idx + 1}: wrong header (unexpected first column {hdr_parts[0]!r})")
    mkt_matches = [i for i, h in enumerate(lower_hdr) if h == "mkt-rf"]
    rf_matches = [i for i, h in enumerate(lower_hdr) if h == "rf"]
    if len(mkt_matches) != 1 or len(rf_matches) != 1:
        raise ValueError(f"{member} row {hdr_idx + 1}: duplicate Mkt-RF or RF columns in {hdr_parts!r}")

    clean_header = ["Date" if i == 0 else p for i, p in enumerate(hdr_parts)]
    out_lines = [",".join(clean_header)]
    saw_data = False
    for line in lines[hdr_idx + 1 :]:
        stripped = line.strip()
        if not stripped or stripped.lower().startswith("copyright"):
            if saw_data:
                break
            continue
        saw_data = True
        out_lines.append(line)

    if not saw_data:
        raise ValueError(f"{member} row {hdr_idx + 2}: no daily rows found")

    out_path = tmp_dir / "french_daily.csv"
    out_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return (
        out_path,
        member,
        hdr_idx + 1,
        clean_header[0],
        clean_header[mkt_matches[0]],
        clean_header[rf_matches[0]],
    )


def load(raw_dir: str | Path) -> pd.DataFrame:
    """Load and join Treasury yields and French daily returns using DuckDB and sql/market.sql."""
    raw_path = Path(raw_dir)
    treasury_paths = sorted(raw_path.glob("par-yield-curve-rates-*.csv"))
    if not treasury_paths:
        raise ValueError(f"No Treasury CSV files found in {raw_path}")

    french_zip = raw_path / FRENCH_ZIP_NAME
    if not french_zip.is_file():
        raise ValueError(f"Missing French data archive in {raw_path}: {FRENCH_ZIP_NAME}")

    treasury_sql = " UNION ALL ".join(_treasury_select_sql(p) for p in treasury_paths)
    market_sql = _sql_path().read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        french_csv, member, hdr_row, date_col, mkt_col, rf_col = _extract_french_csv(french_zip, Path(tmp))
        french_sql = (
            f"SELECT {_q_str(member)} AS source_file, "
            f"ROW_NUMBER() OVER () + {hdr_row} AS row_num, "
            f"TRIM({_q_ident(date_col)}) AS raw_date, "
            f"TRIM({_q_ident(mkt_col)}) AS mkt_rf, "
            f"TRIM({_q_ident(rf_col)}) AS rf "
            f"FROM read_csv({_q_str(french_csv.resolve().as_posix())}, "
            "header=true, all_varchar=true, null_padding=true, strict_mode=false)"
        )

        con = duckdb.connect(":memory:")
        try:
            con.execute("SET preserve_insertion_order = true")
            con.execute(f"CREATE TEMP VIEW treasury_raw AS {treasury_sql}")
            con.execute(f"CREATE TEMP VIEW french_raw AS {french_sql}")
            con.execute(market_sql)

            err = con.execute(
                "SELECT source_file, row_num, message FROM validation_errors ORDER BY source_file, row_num LIMIT 1"
            ).fetchone()
            if err is not None:
                raise ValueError(f"{err[0]} row {err[1]}: {err[2]}")

            df = con.execute(
                "SELECT date, ret, vol, y3m, y6m, y1, y2, y3, y5, y7, y10 FROM market_daily ORDER BY date ASC"
            ).df()
        finally:
            con.close()

    if df.empty:
        raise ValueError(f"No shared trading days found in {raw_path}")

    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date")
    for col in MARKET_COLS:
        df[col] = df[col].astype(np.float64)
    return df[list(MARKET_COLS)]


def simulate(seed: int, days: int) -> pd.DataFrame:
    """Simulate realistic daily equity returns, option vol, yields, and evening-before true vol state."""
    if days <= 0:
        raise ValueError("days must be positive")

    rng = np.random.default_rng(seed)
    eps_ret = rng.standard_t(T_DF, size=days) * T_SCALE
    eps_level = rng.standard_t(T_DF, size=days) * T_SCALE
    eps_slope = rng.standard_t(T_DF, size=days) * T_SCALE

    ret = np.empty(days, dtype=np.float64)
    vol = np.empty(days, dtype=np.float64)
    yields = np.empty((days, 8), dtype=np.float64)
    sigma_ret = np.empty(days, dtype=np.float64)
    sigma_level = np.empty(days, dtype=np.float64)
    sigma_slope = np.empty(days, dtype=np.float64)

    h_ret = RET_LR_VAR
    h_level = LEVEL_LR_VAR
    h_slope = SLOPE_LR_VAR
    v_opt = RET_LR_VAR
    y = YIELD_TARGET.copy()

    for t in range(days):
        s_ret = float(np.sqrt(h_ret))
        s_lvl = float(np.sqrt(h_level))
        s_slp = float(np.sqrt(h_slope))
        sigma_ret[t] = s_ret
        sigma_level[t] = s_lvl
        sigma_slope[t] = s_slp

        log_r = s_ret * eps_ret[t]
        r = float(np.expm1(log_r))
        ret[t] = r

        v_opt = VOL_DECAY * v_opt + (1.0 - VOL_DECAY) * r * r
        vol[t] = float(np.sqrt(TRADING_DAYS * v_opt))

        d_lvl = s_lvl * eps_level[t]
        d_slp = s_slp * eps_slope[t]
        y = y - YIELD_PULL * (y - YIELD_TARGET) + d_lvl * LEVEL_LOADINGS + d_slp * SLOPE_LOADINGS
        yields[t] = y

        lev = RET_LEVERAGE if log_r < 0.0 else 0.0
        h_ret = RET_OMEGA + (RET_ALPHA + lev) * log_r * log_r + RET_BETA * h_ret
        h_level = LEVEL_OMEGA + YIELD_ALPHA * d_lvl * d_lvl + YIELD_BETA * h_level
        h_slope = SLOPE_OMEGA + YIELD_ALPHA * d_slp * d_slp + YIELD_BETA * h_slope

    dates = pd.bdate_range("1990-01-01", periods=days, name="date")
    data: dict[str, np.ndarray] = {"ret": ret, "vol": vol}
    for i, col in enumerate(YIELD_COLS):
        data[col] = yields[:, i]
    data["sigma_ret"] = sigma_ret
    data["sigma_level"] = sigma_level
    data["sigma_slope"] = sigma_slope
    return pd.DataFrame(data, index=dates)


def true_moves(state_row: Mapping[str, float], vol: float, n: int, seed: int) -> np.ndarray:
    """Draw n x 10 factor moves in contract order from day t's true conditional distribution."""
    if n < 0:
        raise ValueError("n must be non-negative")
    if vol <= 0.0 or not np.isfinite(vol):
        raise ValueError(f"vol must be finite and positive, got {vol!r}")

    s_ret = float(state_row["sigma_ret"])
    s_lvl = float(state_row["sigma_level"])
    s_slp = float(state_row["sigma_slope"])
    if min(s_ret, s_lvl, s_slp) < 0.0 or not all(np.isfinite(x) for x in (s_ret, s_lvl, s_slp)):
        raise ValueError("state volatilities must be finite and non-negative")

    rng = np.random.default_rng(seed)
    eps_ret = rng.standard_t(T_DF, size=n) * T_SCALE
    eps_lvl = rng.standard_t(T_DF, size=n) * T_SCALE
    eps_slp = rng.standard_t(T_DF, size=n) * T_SCALE

    moves = np.empty((n, 10), dtype=np.float64)
    log_r = s_ret * eps_ret
    simple_r = np.expm1(log_r)
    vol_new = np.sqrt(VOL_DECAY * (vol**2) + (1.0 - VOL_DECAY) * TRADING_DAYS * (simple_r**2))

    moves[:, 0] = log_r
    moves[:, 1] = np.log(vol_new / vol)
    moves[:, 2:] = (s_lvl * eps_lvl)[:, None] * LEVEL_LOADINGS[None, :] + (s_slp * eps_slp)[:, None] * SLOPE_LOADINGS[
        None, :
    ]
    return np.ascontiguousarray(moves, dtype=np.float64)
