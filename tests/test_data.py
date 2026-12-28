"""Tests for data loading, download verification, simulation, and true move draws."""

from __future__ import annotations

import ast
import importlib.util
import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from late_alarm import data

REPO_ROOT = Path(__file__).resolve().parent.parent
DOWNLOAD_SCRIPT = REPO_ROOT / "scripts" / "download.py"


def _load_download_module():
    spec = importlib.util.spec_from_file_location("download_script", DOWNLOAD_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_treasury(path: Path, header: list[str], rows: list[list[str]]) -> None:
    lines = [",".join(header), *(",".join(r) for r in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_french_zip(
    path: Path,
    rows: list[tuple[str, str, str, str, str]],
    *,
    header: str = ",Mkt-RF,SMB,HML,RF",
    member_name: str = "F-F_Research_Data_Factors_daily.csv",
) -> None:
    body = [
        "Invented test file.",
        "Unit: percent.",
        "",
        header,
        *(",".join(r) for r in rows),
        "",
        "Copyright test",
    ]
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(member_name, "\n".join(body) + "\n")


def _minimal_valid_dir(tmp_path: Path) -> Path:
    """Create a small valid raw_dir with invented numbers for error-injection tests."""
    _write_french_zip(
        tmp_path / data.FRENCH_ZIP_NAME,
        [
            ("19891228", "0.50", "0.00", "0.00", "0.02"),
            ("19891229", "-0.40", "0.00", "0.00", "0.02"),
            ("19900102", "1.00", "0.00", "0.00", "0.02"),
            ("19900103", "-0.50", "0.00", "0.00", "0.02"),
        ],
    )
    _write_treasury(
        tmp_path / "par-yield-curve-rates-1990.csv",
        ["Date", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr"],
        [
            ["01/03/1990", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7"],
            ["01/02/1990", "3.9", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6"],
        ],
    )
    return tmp_path


def test_data_module_does_not_import_core() -> None:
    tree = ast.parse((REPO_ROOT / "src" / "late_alarm" / "data.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all("_core" not in alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert "_core" not in (node.module or "")
            assert all("_core" not in alias.name for alias in node.names)


def test_load_holidays_compounding_vol_units_order_and_spellings(tmp_path: Path) -> None:
    # 1989 returns (percent -> decimal): +1.00% + 0.00%, -2.00% + 0.00%
    french_rows = [
        ("19891228", "0.98", "0.0", "0.0", "0.02"),  # r = +0.01
        ("19891229", "-2.02", "0.0", "0.0", "0.02"),  # r = -0.02
        # 1990-01-02: French only (before first shared day) -> updates vol, not compounded into Jan 3
        ("19900102", "1.48", "0.0", "0.0", "0.02"),  # r = +0.015
        # 1990-01-03: first shared day
        ("19900103", "0.98", "0.0", "0.0", "0.02"),  # r = +0.01
        # 1990-01-04: French only (Treasury holiday) -> dropped, compounded into Jan 5, updates vol before drop
        ("19900104", "-3.02", "0.0", "0.0", "0.02"),  # r = -0.03
        # 1990-01-05: shared day
        ("19900105", "1.98", "0.0", "0.0", "0.02"),  # r = +0.02
        # 1990-01-08: Treasury has missing 5 Yr cell -> dropped, compounded into 1991-01-02, updates vol before drop
        ("19900108", "2.48", "0.0", "0.0", "0.02"),  # r = +0.025
        # 1991-01-02: shared day (Treasury uses alternate header spellings and ascending order)
        ("19910102", "-0.52", "0.0", "0.0", "0.02"),  # r = -0.005
        # 2026-10-30: last allowed day in sample
        ("20261030", "0.48", "0.0", "0.0", "0.02"),  # r = +0.005
        # 2026-11-02: after sample end -> excluded
        ("20261102", "5.00", "0.0", "0.0", "0.02"),
    ]
    _write_french_zip(tmp_path / data.FRENCH_ZIP_NAME, french_rows)

    # 1990 Treasury in descending order with an unused 30 Yr column that has blanks (must not drop rows).
    _write_treasury(
        tmp_path / "par-yield-curve-rates-1990.csv",
        ["Date", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "30 Yr"],
        [
            ["01/09/1990", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7", ""],  # Treasury-only day
            ["01/08/1990", "4.0", "4.1", "4.2", "4.3", "4.4", "", "4.6", "4.7", "4.8"],  # missing 5 Yr -> dropped
            ["01/05/1990", "5.0", "5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7", ""],  # blank 30 Yr -> kept
            ["01/03/1990", "3.0", "3.1", "3.2", "3.3", "3.4", "3.5", "3.6", "3.7", "3.9"],
        ],
    )
    # 1991 + 2026 Treasury in ascending order with alternate header spellings and ISO dates.
    _write_treasury(
        tmp_path / "par-yield-curve-rates-1991.csv",
        ["Date", "3 Month", "6 Month", "1 Year", "2 Year", "3 Year", "5 Year", "7 Year", "10 Year"],
        [
            ["1991-01-02", "-5.0", "2.0", "3.0", "4.0", "5.0", "6.0", "7.0", "25.0"],
            ["2026-10-30", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7", "4.8"],
            ["2026-11-02", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7", "4.8"],
        ],
    )

    df = data.load(tmp_path)

    assert list(df.columns) == list(data.MARKET_COLS)
    assert df.index.name == "date"
    expected_dates = pd.to_datetime(["1990-01-03", "1990-01-05", "1991-01-02", "2026-10-30"])
    assert list(df.index) == list(expected_dates)

    # Hand-compute EWMA option vol on every French day from 1990-01-02 through 2026-10-30.
    v = (0.01**2 + (-0.02) ** 2) / 2.0
    vol_by_date: dict[str, float] = {}
    for d_str, r in [
        ("1990-01-02", 0.015),
        ("1990-01-03", 0.01),
        ("1990-01-04", -0.03),
        ("1990-01-05", 0.02),
        ("1990-01-08", 0.025),
        ("1991-01-02", -0.005),
        ("2026-10-30", 0.005),
    ]:
        v = 0.97 * v + 0.03 * (r**2)
        vol_by_date[d_str] = math.sqrt(252.0 * v)

    expected_rets = [
        0.01,
        (1.0 - 0.03) * (1.0 + 0.02) - 1.0,
        (1.0 + 0.025) * (1.0 - 0.005) - 1.0,
        0.005,
    ]
    expected_vols = [vol_by_date[d] for d in ["1990-01-03", "1990-01-05", "1991-01-02", "2026-10-30"]]

    np.testing.assert_allclose(df["ret"].to_numpy(), expected_rets, rtol=0, atol=1e-12)
    np.testing.assert_allclose(df["vol"].to_numpy(), expected_vols, rtol=0, atol=1e-12)
    # Check percent -> decimal conversion and boundary yields (-5% and 25% allowed).
    np.testing.assert_allclose(
        df.loc["1990-01-03", list(data.YIELD_COLS)].to_numpy(),
        [0.03, 0.031, 0.032, 0.033, 0.034, 0.035, 0.036, 0.037],
        atol=1e-12,
    )
    assert math.isclose(df.loc["1991-01-02", "y3m"], -0.05, abs_tol=1e-12)
    assert math.isclose(df.loc["1991-01-02", "y10"], 0.25, abs_tol=1e-12)


def test_load_rejects_duplicate_treasury_date(tmp_path: Path) -> None:
    _minimal_valid_dir(tmp_path)
    _write_treasury(
        tmp_path / "par-yield-curve-rates-1990.csv",
        ["Date", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr"],
        [
            ["01/02/1990", "3.9", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6"],
            ["01/02/1990", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7"],
        ],
    )
    with pytest.raises(ValueError, match=r"par-yield-curve-rates-1990\.csv row 3:.*duplicate"):
        data.load(tmp_path)


def test_load_rejects_duplicate_french_date(tmp_path: Path) -> None:
    _minimal_valid_dir(tmp_path)
    _write_french_zip(
        tmp_path / data.FRENCH_ZIP_NAME,
        [
            ("19891229", "0.50", "0.00", "0.00", "0.02"),
            ("19900102", "1.00", "0.00", "0.00", "0.02"),
            ("19900102", "0.50", "0.00", "0.00", "0.02"),
        ],
    )
    with pytest.raises(ValueError, match=r"F-F_Research_Data_Factors_daily\.csv row 7:.*duplicate"):
        data.load(tmp_path)


@pytest.mark.parametrize("bad_code", ["-99.99", "-999"])
def test_load_rejects_french_missing_code(tmp_path: Path, bad_code: str) -> None:
    _minimal_valid_dir(tmp_path)
    _write_french_zip(
        tmp_path / data.FRENCH_ZIP_NAME,
        [
            ("19891229", "0.50", "0.00", "0.00", "0.02"),
            ("19900102", bad_code, "0.00", "0.00", "0.02"),
            ("19900103", "0.20", "0.00", "0.00", "0.02"),
        ],
    )
    with pytest.raises(ValueError, match=r"F-F_Research_Data_Factors_daily\.csv row 6:"):
        data.load(tmp_path)


@pytest.mark.parametrize("bad_yield", ["-5.01", "25.01", "notanumber"])
def test_load_rejects_bad_yield(tmp_path: Path, bad_yield: str) -> None:
    _minimal_valid_dir(tmp_path)
    _write_treasury(
        tmp_path / "par-yield-curve-rates-1990.csv",
        ["Date", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr"],
        [
            ["01/02/1990", "3.9", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6"],
            ["01/03/1990", "4.0", "4.1", "4.2", bad_yield, "4.4", "4.5", "4.6", "4.7"],
        ],
    )
    with pytest.raises(ValueError, match=r"par-yield-curve-rates-1990\.csv row 3:"):
        data.load(tmp_path)


def test_load_rejects_wrong_headers(tmp_path: Path) -> None:
    _minimal_valid_dir(tmp_path)
    _write_treasury(
        tmp_path / "par-yield-curve-rates-1990.csv",
        ["Date", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "99 Yr"],
        [["01/02/1990", "3.9", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6"]],
    )
    with pytest.raises(ValueError, match=r"par-yield-curve-rates-1990\.csv row 1:.*wrong header"):
        data.load(tmp_path)

    _minimal_valid_dir(tmp_path)
    _write_french_zip(
        tmp_path / data.FRENCH_ZIP_NAME,
        [("19891229", "0.50", "0.00", "0.00", "0.02")],
        header=",BadCol,SMB,HML,RF",
    )
    with pytest.raises(ValueError, match=r"F-F_Research_Data_Factors_daily\.csv row 1:.*wrong header"):
        data.load(tmp_path)


def test_load_rejects_unsafe_zip_member(tmp_path: Path) -> None:
    _minimal_valid_dir(tmp_path)
    _write_french_zip(
        tmp_path / data.FRENCH_ZIP_NAME,
        [("19891229", "0.50", "0.00", "0.00", "0.02")],
        member_name="../escape.csv",
    )
    with pytest.raises(ValueError, match="unsafe zip member"):
        data.load(tmp_path)


def test_load_rejects_missing_1989(tmp_path: Path) -> None:
    _minimal_valid_dir(tmp_path)
    _write_french_zip(
        tmp_path / data.FRENCH_ZIP_NAME,
        [
            ("19900102", "1.00", "0.00", "0.00", "0.02"),
            ("19900103", "-0.50", "0.00", "0.00", "0.02"),
        ],
    )
    with pytest.raises(ValueError, match="1989"):
        data.load(tmp_path)


def test_download_checksum_verification_and_mismatch_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    dl = _load_download_module()

    _write_treasury(
        tmp_path / "par-yield-curve-rates-1990.csv",
        ["Date", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr"],
        [["01/02/1990", "3.9", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6"]],
    )
    _write_treasury(
        tmp_path / "par-yield-curve-rates-2026.csv",
        ["Date", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr"],
        [["10/30/2026", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7"]],
    )
    _write_french_zip(
        tmp_path / dl.FRENCH_ZIP_NAME,
        [
            ("19891229", "0.50", "0.00", "0.00", "0.02"),
            ("20261030", "0.30", "0.00", "0.00", "0.02"),
        ],
    )

    monkeypatch.setattr(dl, "TREASURY_YEARS", (1990, 2026))
    expected = {
        "par-yield-curve-rates-1990.csv": dl.compute_checksum(tmp_path, "par-yield-curve-rates-1990.csv"),
        "par-yield-curve-rates-2026.csv": dl.compute_checksum(tmp_path, "par-yield-curve-rates-2026.csv"),
        dl.FRENCH_ZIP_NAME: dl.compute_checksum(tmp_path, dl.FRENCH_ZIP_NAME),
    }
    monkeypatch.setattr(dl, "EXPECTED_SHA256", expected)

    # Matching checksums pass --check.
    assert dl.main(["--check", "--raw-dir", str(tmp_path)]) == 0

    # Appending rows after 2026-10-30 to 2026 Treasury and French zip still passes normalized checksums.
    _write_treasury(
        tmp_path / "par-yield-curve-rates-2026.csv",
        ["Date", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr"],
        [
            ["11/02/2026", "4.9", "4.9", "4.9", "4.9", "4.9", "4.9", "4.9", "4.9"],
            ["10/30/2026", "4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7"],
        ],
    )
    _write_french_zip(
        tmp_path / dl.FRENCH_ZIP_NAME,
        [
            ("19891229", "0.50", "0.00", "0.00", "0.02"),
            ("20261030", "0.30", "0.00", "0.00", "0.02"),
            ("20261102", "1.20", "0.00", "0.00", "0.02"),
        ],
    )
    assert dl.main(["--check", "--raw-dir", str(tmp_path)]) == 0

    # Revising a pre-cutoff French row stops with exit 1 and offers --accept-new-data.
    _write_french_zip(
        tmp_path / dl.FRENCH_ZIP_NAME,
        [
            ("19891229", "0.55", "0.00", "0.00", "0.02"),
            ("20261030", "0.30", "0.00", "0.00", "0.02"),
        ],
    )
    capsys.readouterr()
    assert dl.main(["--check", "--raw-dir", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "--accept-new-data" in err
    assert "differ from the published ones" in err

    # With --accept-new-data, continues with exit 0 and prints warning.
    assert dl.main(["--check", "--accept-new-data", "--raw-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "differ from the published ones" in out

    # Unsafe zip member is rejected by download.py as well.
    _write_french_zip(
        tmp_path / dl.FRENCH_ZIP_NAME,
        [("19891229", "0.50", "0.00", "0.00", "0.02")],
        member_name="../bad.csv",
    )
    with pytest.raises(ValueError, match="Unsafe zip member"):
        dl.sha256_french_normalized(tmp_path / dl.FRENCH_ZIP_NAME)


def test_simulate_reproducible_vol_rule_and_realised_volatility() -> None:
    sim1 = data.simulate(seed=20261228, days=4000)
    sim2 = data.simulate(seed=20261228, days=4000)
    sim3 = data.simulate(seed=20261229, days=4000)

    pd.testing.assert_frame_equal(sim1, sim2)
    assert not sim1["ret"].equals(sim3["ret"])
    assert list(sim1.columns) == [*data.MARKET_COLS, *data.STATE_COLS]
    assert sim1.index[0] == pd.Timestamp("1990-01-01")
    assert sim1.index.name == "date"
    assert not sim1.isna().any().any()

    # Option vol follows the exact 0.97 / 0.03 EWMA rule.
    v_prev = sim1["vol"].iloc[:-1].to_numpy() ** 2 / 252.0
    r_curr = sim1["ret"].iloc[1:].to_numpy()
    expected_vol = np.sqrt(252.0 * (0.97 * v_prev + 0.03 * r_curr**2))
    np.testing.assert_allclose(sim1["vol"].iloc[1:].to_numpy(), expected_vol, rtol=0, atol=1e-12)

    # Realised index volatility matches the stated evening-before sigma_ret.
    log_ret = np.log1p(sim1["ret"].to_numpy())
    sigma_ret = sim1["sigma_ret"].to_numpy()
    z_ret = log_ret / sigma_ret
    assert abs(float(np.mean(z_ret))) < 0.06
    assert 0.94 <= float(np.std(z_ret)) <= 1.06
    assert float(stats.kurtosis(z_ret)) > 0.5  # t7 excess kurtosis = 2.0
    realised_ret_vol = float(np.std(log_ret))
    stated_ret_vol = float(np.sqrt(np.mean(sigma_ret**2)))
    assert abs(realised_ret_vol - stated_ret_vol) / stated_ret_vol < 0.06

    # Realised yield volatility matches the stated level/slope GARCH volatilities.
    y = sim1[list(data.YIELD_COLS)].to_numpy()
    dy_no_pull = (y[1:] - y[:-1]) + data.YIELD_PULL * (y[:-1] - data.YIELD_TARGET)
    s_lvl = sim1["sigma_level"].iloc[1:].to_numpy()
    s_slp = sim1["sigma_slope"].iloc[1:].to_numpy()
    for m in range(8):
        stated_y_vol = np.sqrt((data.LEVEL_LOADINGS[m] * s_lvl) ** 2 + (data.SLOPE_LOADINGS[m] * s_slp) ** 2)
        z_y = dy_no_pull[:, m] / stated_y_vol
        assert 0.94 <= float(np.std(z_y)) <= 1.06

    # Yields stay plausible and centered near 4%.
    assert float(y.min()) > -0.02
    assert float(y.max()) < 0.15
    assert 0.025 < float(y.mean()) < 0.055


def test_true_moves_matches_simulate_distribution() -> None:
    # Draw M=2500 independent day-0 moves from simulate (where initial yield == target, so pull == 0).
    n_sim = 2500
    sim_moves = np.empty((n_sim, 10), dtype=np.float64)
    vol0 = math.sqrt(252.0 * data.RET_LR_VAR)
    for i in range(n_sim):
        row = data.simulate(seed=10_000 + i, days=1).iloc[0]
        sim_moves[i, 0] = math.log1p(row["ret"])
        sim_moves[i, 1] = math.log(row["vol"] / vol0)
        sim_moves[i, 2:] = row[list(data.YIELD_COLS)].to_numpy() - data.YIELD_TARGET

    state0 = {
        "sigma_ret": math.sqrt(data.RET_LR_VAR),
        "sigma_level": math.sqrt(data.LEVEL_LR_VAR),
        "sigma_slope": math.sqrt(data.SLOPE_LR_VAR),
    }
    tm = data.true_moves(state0, vol0, n=25_000, seed=42)
    tm_repeat = data.true_moves(state0, vol0, n=25_000, seed=42)
    np.testing.assert_array_equal(tm, tm_repeat)
    assert tm.shape == (25_000, 10)
    assert tm.dtype == np.float64
    assert tm.flags.c_contiguous

    # Option vol move is exact given index move.
    r_simple = np.expm1(tm[:, 0])
    expected_dlogv = np.log(np.sqrt(0.97 * vol0**2 + 0.03 * 252.0 * r_simple**2) / vol0)
    np.testing.assert_allclose(tm[:, 1], expected_dlogv, rtol=0, atol=1e-13)

    # All 10 marginals agree via 2-sample KS test and standard deviations agree within 6%.
    for j in range(10):
        ks = stats.ks_2samp(sim_moves[:, j], tm[:, j])
        assert ks.pvalue > 0.005, f"factor {j} KS p={ks.pvalue}"
        s_sim = float(np.std(sim_moves[:, j]))
        s_tm = float(np.std(tm[:, j]))
        assert abs(s_sim - s_tm) / s_tm < 0.06, f"factor {j} std mismatch: {s_sim} vs {s_tm}"

    # Correlation between 3m and 10y yield changes agrees closely.
    corr_sim = float(np.corrcoef(sim_moves[:, 2], sim_moves[:, 9])[0, 1])
    corr_tm = float(np.corrcoef(tm[:, 2], tm[:, 9])[0, 1])
    assert abs(corr_sim - corr_tm) < 0.05
