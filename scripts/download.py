#!/usr/bin/env python3
"""Download US Treasury par yields (1990-2026) and Kenneth French daily factors into raw/."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import os
import posixpath
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

SAMPLE_END = dt.date(2026, 10, 30)
TREASURY_YEARS = range(1990, 2027)
TREASURY_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rate-archives/par-yield-curve-rates-{year}.csv"
)
FRENCH_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "F-F_Research_Data_Factors_daily_CSV.zip"
)
FRENCH_ZIP_NAME = "F-F_Research_Data_Factors_daily_CSV.zip"
FRENCH_MEMBER_NAME = "F-F_Research_Data_Factors_daily.csv"
USER_AGENT = "late-alarm-data-fetch/1.0"
PAUSE_SECONDS = 0.25

# Expected SHA-256 checksums.
# Closed Treasury years (1990-2025): SHA-256 of raw file bytes.
# 2026 Treasury CSV: SHA-256 of normalized UTF-8 LF rows up to 2026-10-30 sorted by ISO date:
#   "YYYY-MM-DD,y3m,y6m,y1,y2,y3,y5,y7,y10\n"
# French ZIP: SHA-256 of normalized UTF-8 LF daily rows up to 2026-10-30 sorted by YYYYMMDD:
#   "YYYYMMDD,mkt_rf,smb,hml,rf\n"
EXPECTED_SHA256: dict[str, str] = {
    "par-yield-curve-rates-1990.csv": "d8d5e4bb7ae2f13ccf03a7f50537723a4a5a37e2ebe85da3e32f53328c411d18",
    "par-yield-curve-rates-1991.csv": "d52d81bd96f5e02d8b7a74384d568eaafe36c2a067272e0840c5ea4022c1d4d4",
    "par-yield-curve-rates-1992.csv": "13fb485ff7085d1c8afb70b3bb6fd7fe7c728f7b672a9c1844d7e9e6d26827f9",
    "par-yield-curve-rates-1993.csv": "c5482e2e88fa8256eb513600c44fbcb8bd317e061a840a429676f4d1330cea3d",
    "par-yield-curve-rates-1994.csv": "cea2fce245f7a1be83395a82c4f56e146d2074909255930226551170bf25de18",
    "par-yield-curve-rates-1995.csv": "5815b05e0575a6220d84666346c56bc1fa39d0a4212b89bf0f50a3c09579de15",
    "par-yield-curve-rates-1996.csv": "656992cb54c922745bb7ccf11a57a3dd5fe2f1653f7d8127d04d25f3e3aaa674",
    "par-yield-curve-rates-1997.csv": "3653e22f12846593dc6e0d95a7518acfc2d2f6dd89ec83cc82e2ebeb4586b833",
    "par-yield-curve-rates-1998.csv": "3861b3be824744c1c6c616224fd1b87054dfcf2e8106c7551a589b5fedeb7f4a",
    "par-yield-curve-rates-1999.csv": "36bff57ac81eb582c68e57479c0ad4fbc4ee090e9028886d49b7f1ce434a5aea",
    "par-yield-curve-rates-2000.csv": "a8cde4c7a757ac74f7b6257d3778db73a215483002317e19ee9e3f3c524a8a24",
    "par-yield-curve-rates-2001.csv": "bc48181de2b452d19b159bc12354653f64ce3b119d7072dbf4aa92fa6998799c",
    "par-yield-curve-rates-2002.csv": "33f84b7c6f50bf3ea0ca4703cb51c8d469bbb93dad92f181d42132b7e2359bf7",
    "par-yield-curve-rates-2003.csv": "0c255188cf596e5bc42a4e00b9a60649df01fb95a58a3382d7586da83e5cc0e0",
    "par-yield-curve-rates-2004.csv": "0f0561773c7a3220fe1eded9a7ba0645790e9239fd3cf569158171fedf2dc969",
    "par-yield-curve-rates-2005.csv": "ecf2ab3d1ca1b6ee8e916fee90474028c2d1221b8d236131621ad58020db0552",
    "par-yield-curve-rates-2006.csv": "cdbdcd8b32735caa453e00280232ff70c7012c055b7daf7b8cf1d9aaa8c66bfe",
    "par-yield-curve-rates-2007.csv": "297f6be4059a605b1ec0f266eb7b8467c3d40504a0dd53341746223276e6e6d8",
    "par-yield-curve-rates-2008.csv": "686db01584dd45f67addc243ee0c42339d491171a0e947c8f88ecac78ee0e9ea",
    "par-yield-curve-rates-2009.csv": "3c9294cfa71136e1d5330b09a00bf996ecf86c865d593d7ee954d11984a5bdb1",
    "par-yield-curve-rates-2010.csv": "f973bd3988989d3e408655cbc7fed89faefbaa8a1c111ec313241fb47fc75e2d",
    "par-yield-curve-rates-2011.csv": "224eaf29d6fe7cbccc746c7a8c845f189cf91424bab43f46ca386a74e98d81f7",
    "par-yield-curve-rates-2012.csv": "9c889b6e3cb87f40f3760bddb69f05f7525800ac480ef5712b2cf318765fa184",
    "par-yield-curve-rates-2013.csv": "1e1a98426d9274afcc68467962f9238104db775b8765e48f45ac7488b33ff338",
    "par-yield-curve-rates-2014.csv": "8d560698e03e4c0d8d22ff8be7f5f7c5c0d472b1e33a22b6a75373a57e84aa0f",
    "par-yield-curve-rates-2015.csv": "b7665d1ce46d6ed6d08fbda34aae1831de38e274e3c7caed81904042aac9b5bc",
    "par-yield-curve-rates-2016.csv": "b4d0a8d86e2734bc64d84d9a9824434d841737621582daeac58f13c7129f325c",
    "par-yield-curve-rates-2017.csv": "56074da7c32103a28cf4ba2bdf5eaa12f98fd49852047aef1a6eb16e64bd6e83",
    "par-yield-curve-rates-2018.csv": "e8375524a7a8d3e8091bbe7690d0378b9365be09efff5b18b8eefddc25f718d3",
    "par-yield-curve-rates-2019.csv": "83fc47c17325e222c45fd3a1eb26c69ae01f62d33b793030b4b8b350ca0a290b",
    "par-yield-curve-rates-2020.csv": "edcf1c8be9622f3cd92eb7de1847aefc3977e2118e2ff9af67f46614a5c306a7",
    "par-yield-curve-rates-2021.csv": "1be57e49c63a99f6002431a1030c8fbe539b71066c3eaf14f9f58ddc34492cea",
    "par-yield-curve-rates-2022.csv": "c33cb2758e5e34c2c23b7ab759d18681091860f3f9e5960112859f64f31cd814",
    "par-yield-curve-rates-2023.csv": "edb7f3904e11dcaa502cdcc03ad9b1b16c893802d166ce9bc5fa1118251249d4",
    "par-yield-curve-rates-2024.csv": "6775840b76cd7fd41121f61d6f6c60184eca6b2ba49954ec7372c463cbeef34d",
    "par-yield-curve-rates-2025.csv": "cf2fa3da7f160384b63d2ead698532b1d76cd9f789ce4911e2304db85b14e6d5",
    "par-yield-curve-rates-2026.csv": "5cfc1f8719b7e969dfd3b3a697d98972c5cae35dfe07d01c535b9821754ec70c",
    "F-F_Research_Data_Factors_daily_CSV.zip": "967c7988de24815611baef7b75b68ac37b1400a4a3779457ccf88e9f62207875",
}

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


def treasury_filename(year: int) -> str:
    return f"par-yield-curve-rates-{year}.csv"


def validate_zip_members(zf: zipfile.ZipFile, expected_member: str) -> str:
    """Ensure every zip member name is safe and return the one expected member name."""
    names = zf.namelist()
    if not names:
        raise ValueError("French zip archive is empty")
    for name in names:
        if (
            not name
            or "\x00" in name
            or "\\" in name
            or name.startswith("/")
            or ":" in name
            or ".." in posixpath.normpath(name).split("/")
            or "/" in name
        ):
            raise ValueError(f"Unsafe zip member name: {name!r}")
    matches = [n for n in names if n.lower() == expected_member.lower()]
    if len(matches) != 1 or len(names) != 1:
        raise ValueError(f"Expected single member {expected_member!r}, found {names!r}")
    return matches[0]


def parse_treasury_date(raw: str) -> dt.date:
    s = raw.strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized Treasury date: {raw!r}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_treasury_normalized(path: Path, end_date: dt.date = SAMPLE_END) -> str:
    """Hash normalized Treasury rows (date + 8 required tenors) up to end_date."""
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.reader(io.StringIO(text))
    try:
        header = [c.strip().lower() for c in next(reader)]
    except StopIteration as exc:
        raise ValueError(f"Empty Treasury CSV: {path.name}") from exc

    if "date" not in header:
        raise ValueError(f"Missing Date header in {path.name}: {header!r}")
    date_idx = header.index("date")
    tenor_indices: list[int] = []
    for key, aliases in TREASURY_TENOR_ALIASES.items():
        idx = next((i for i, h in enumerate(header) if h in aliases), None)
        if idx is None:
            raise ValueError(f"Missing column {key} in {path.name}: {header!r}")
        tenor_indices.append(idx)

    rows: list[tuple[str, list[str]]] = []
    for row in reader:
        if not row or not any(c.strip() for c in row):
            continue
        d = parse_treasury_date(row[date_idx])
        if d > end_date:
            continue
        vals = [row[i].strip() if i < len(row) else "" for i in tenor_indices]
        rows.append((d.isoformat(), vals))

    rows.sort(key=lambda item: item[0])
    h = hashlib.sha256()
    for iso_date, vals in rows:
        h.update(f"{iso_date},{','.join(vals)}\n".encode())
    return h.hexdigest()


def sha256_french_normalized(zip_path: Path, end_date: dt.date = SAMPLE_END) -> str:
    """Hash normalized daily French rows up to end_date from the single safe zip member."""
    end_key = end_date.strftime("%Y%m%d")
    with zipfile.ZipFile(zip_path, "r") as zf:
        member = validate_zip_members(zf, FRENCH_MEMBER_NAME)
        text = zf.read(member).decode("utf-8-sig")

    rows: list[tuple[str, list[str]]] = []
    in_table = False
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if not in_table:
            if len(parts) >= 5 and parts[1].lower() == "mkt-rf" and parts[4].lower() == "rf":
                in_table = True
            continue
        if len(parts) < 5 or not parts[0]:
            if rows:
                break
            continue
        date_str = parts[0]
        if len(date_str) != 8 or not date_str.isdigit():
            break
        if date_str > end_key:
            continue
        rows.append((date_str, parts[1:5]))

    if not in_table or not rows:
        raise ValueError(f"No daily French rows found in {zip_path.name}")

    rows.sort(key=lambda item: item[0])
    h = hashlib.sha256()
    for date_str, vals in rows:
        h.update(f"{date_str},{','.join(vals)}\n".encode())
    return h.hexdigest()


def compute_checksum(raw_dir: Path, filename: str) -> str:
    path = raw_dir / filename
    if filename == FRENCH_ZIP_NAME:
        return sha256_french_normalized(path)
    if filename == treasury_filename(2026):
        return sha256_treasury_normalized(path)
    return sha256_file(path)


def fetch_url(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    tmp.write_bytes(data)
    os.replace(tmp, dest)


def expected_files() -> list[tuple[str, str]]:
    files = [(treasury_filename(y), TREASURY_URL.format(year=y)) for y in TREASURY_YEARS]
    files.append((FRENCH_ZIP_NAME, FRENCH_URL))
    return files


def verify_all(raw_dir: Path, accept_new_data: bool = False) -> list[str]:
    """Verify all expected files exist and match EXPECTED_SHA256. Returns mismatch messages."""
    missing: list[str] = []
    mismatches: list[str] = []
    for filename, _ in expected_files():
        path = raw_dir / filename
        if not path.exists():
            missing.append(filename)
            continue
        actual = compute_checksum(raw_dir, filename)
        expected = EXPECTED_SHA256.get(filename)
        if expected is None:
            mismatches.append(f"{filename}: no expected checksum recorded (actual={actual})")
        elif actual != expected:
            mismatches.append(f"{filename}: expected {expected}, got {actual}")

    if missing:
        raise FileNotFoundError(f"Missing files in {raw_dir}: {', '.join(missing)}")
    if mismatches and not accept_new_data:
        detail = "\n  ".join(mismatches)
        raise ValueError(
            "Checksum mismatch detected (upstream files may have been revised):\n"
            f"  {detail}\n"
            "Re-run with --accept-new-data to proceed; results may differ from the published ones."
        )
    return mismatches


def download_all(raw_dir: Path, pause_seconds: float = PAUSE_SECONDS) -> int:
    """Download any missing files into raw_dir one at a time. Returns count downloaded."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    downloaded = 0
    files = expected_files()
    for idx, (filename, url) in enumerate(files):
        dest = raw_dir / filename
        if dest.exists():
            continue
        fetch_url(url, dest)
        downloaded += 1
        if pause_seconds > 0 and idx < len(files) - 1:
            time.sleep(pause_seconds)
    return downloaded


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download and verify Late Alarm raw market data.")
    parser.add_argument("--check", action="store_true", help="Verify checksums without downloading.")
    parser.add_argument(
        "--accept-new-data",
        action="store_true",
        help="Continue on checksum mismatch (results may differ from the published ones).",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "raw",
        help="Target directory for raw files (default: repo raw/).",
    )
    args = parser.parse_args(argv)

    if not args.check:
        n = download_all(args.raw_dir)
        print(f"Downloaded {n} file(s) into {args.raw_dir}.")

    try:
        mismatches = verify_all(args.raw_dir, accept_new_data=args.accept_new_data)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if mismatches:
        print("WARNING: proceeding with --accept-new-data; results may differ from the published ones:")
        for msg in mismatches:
            print(f"  {msg}")
    else:
        print(f"Verified {len(expected_files())} files in {args.raw_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
