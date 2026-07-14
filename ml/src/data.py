"""
AirSense ML — data loading & cleaning for the UCI Air Quality dataset.

The UCI Air Quality CSV has several quirks we handle here:
  - semicolon-separated, with European decimals ("2,6" means 2.6)
  - Date as DD/MM/YYYY, Time as HH.MM.SS  -> combined into a datetime index
  - missing values encoded as the sentinel -200 (NOT blank)  -> converted to NaN
  - two empty trailing columns from stray semicolons              -> dropped

Sensor columns map onto AirSense's hardware:
  - PT08.S1..S5  -> metal-oxide gas sensors  (analogous to the MQ-135)
  - T            -> temperature              (DHT11)
  - RH           -> relative humidity        (DHT11)
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

# Sentinel used by UCI to mark a missing reading.
MISSING_SENTINEL = -200

# Default location of the unzipped CSV.
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "AirQualityUCI.csv"


def load_raw(path: Path = DATA_PATH) -> pd.DataFrame:
    """Read the raw CSV, fixing separators, decimals, and the datetime index."""
    df = pd.read_csv(
        path,
        sep=";",
        decimal=",",            # European decimal comma -> proper floats
        na_values=[],           # we handle -200 ourselves, explicitly
    )

    # Drop the two empty trailing columns produced by stray ";;" at line ends.
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]

    # Drop fully-empty trailing rows (the file ends with blank lines).
    df = df.dropna(how="all")

    # Build a single datetime index from the Date + Time columns.
    # Time uses dots ("18.00.00"), so normalise to colons before parsing.
    ts = df["Date"].str.strip() + " " + df["Time"].str.strip().str.replace(".", ":", regex=False)
    df.index = pd.to_datetime(ts, format="%d/%m/%Y %H:%M:%S")
    df.index.name = "timestamp"
    df = df.drop(columns=["Date", "Time"])

    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Replace the -200 sentinel with NaN and ensure a regular hourly index."""
    # Coerce every column to numeric (any stray non-numeric becomes NaN), then
    # turn the -200 sentinel into a real NaN so it's excluded from stats/training.
    df = df.apply(pd.to_numeric, errors="coerce")
    df = df.replace(MISSING_SENTINEL, np.nan)

    # The series is hourly; reindex to a complete hourly range so any
    # entirely-absent hours become explicit NaN rows (no silent gaps).
    full_index = pd.date_range(df.index.min(), df.index.max(), freq="h")
    df = df.reindex(full_index)
    df.index.name = "timestamp"
    return df


def missingness(df: pd.DataFrame) -> pd.DataFrame:
    """Per-column missing count and percentage, sorted worst-first."""
    n = len(df)
    miss = df.isna().sum()
    out = pd.DataFrame({"missing": miss, "pct": (miss / n * 100).round(1)})
    return out.sort_values("pct", ascending=False)


def load_clean(path: Path = DATA_PATH) -> pd.DataFrame:
    """Convenience: raw load + clean in one call."""
    return clean(load_raw(path))


if __name__ == "__main__":
    df = load_clean()
    print("=== shape ===")
    print(df.shape)
    print("\n=== date range ===")
    print(f"{df.index.min()}  ->  {df.index.max()}  ({len(df)} hourly rows)")
    print("\n=== columns ===")
    print(list(df.columns))
    print("\n=== missingness (after -200 -> NaN) ===")
    print(missingness(df).to_string())
    print("\n=== head ===")
    print(df.head().to_string())
