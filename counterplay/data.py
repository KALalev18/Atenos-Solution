"""Load the Vireon case data. One place that knows file names and parsing."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "vireon"
TODAY = pd.Timestamp("2026-11-23")  # "today" in the case


@lru_cache(maxsize=None)
def load(name: str) -> pd.DataFrame:
    """Load data/vireon/<name>.csv (name without extension)."""
    path = DATA_DIR / f"{name}.csv"
    df = pd.read_csv(path)
    if name == "fx_usd_eur_ecb":
        df = df[["TIME_PERIOD", "OBS_VALUE"]].rename(
            columns={"TIME_PERIOD": "date", "OBS_VALUE": "usd_per_eur"}
        )
    return df


def all_files() -> dict[str, pd.DataFrame]:
    return {p.stem: load(p.stem) for p in sorted(DATA_DIR.glob("*.csv"))}


def evidence_exists(ref: str) -> bool:
    """Check an evidence reference of the form 'file.csv:key' or 'file.csv'.

    The key must appear somewhere in the file (any cell, as text). This is the
    guard used to reject LLM actor outputs that cite rows that do not exist.
    """
    file_part, _, key = ref.partition(":")
    stem = file_part.strip().removesuffix(".csv")
    if not (DATA_DIR / f"{stem}.csv").exists():
        return False
    if not key.strip():
        return True
    df = load(stem)
    key = key.strip()
    if key in df.columns:
        return True
    return df.astype(str).apply(lambda col: col.str.contains(key, regex=False)).any().any()
