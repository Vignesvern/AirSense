"""
AirSense ML — Phase 1 feature prep, windowing, time-split, and baselines.

Pipeline (order matters to avoid leakage):
  1. load + clean (data.py)
  2. select clean columns, impute small gaps, add time-of-day features
  3. split chronologically into train / val / test  (NEVER random — that leaks the future)
  4. fit the feature scaler on TRAIN ONLY, apply to all splits
  5. build sliding windows within each split (windows never cross split boundaries)
  6. compute naive baselines (persistence, moving average) on the same targets

Target : C6H6(GT)  (benzene concentration — an interpretable pollutant level)
The model must beat these baselines or it isn't earning its keep.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error

from data import load_clean

# ---- configuration (tweak these to experiment) -----------------------------
TARGET = "C6H6(GT)"
# Clean sensor + environment columns used as inputs (all ~3.9% missing).
FEATURE_COLS = [
    "PT08.S1(CO)", "PT08.S2(NMHC)", "PT08.S3(NOx)",
    "PT08.S4(NO2)", "PT08.S5(O3)", "T", "RH", "AH",
    TARGET,                      # the target's own history is a strong predictor
]
TIME_COLS = ["hour_sin", "hour_cos", "dow_sin", "dow_cos"]
WINDOW = 24                      # hours of history fed to the model
HORIZON = 1                      # predict the target this many hours ahead
MA_K = 3                         # moving-average baseline window
SPLITS = (0.70, 0.15, 0.15)      # train / val / test, chronological
# ----------------------------------------------------------------------------


def build_features(feature_cols=FEATURE_COLS) -> pd.DataFrame:
    """Clean data -> selected columns, imputed, with cyclical time features."""
    df = load_clean()[feature_cols].copy()

    # Impute the ~3.9% scattered gaps: linear interpolation along the time axis,
    # then fill any leading/trailing edges interpolation can't reach.
    df = df.interpolate(method="time").bfill().ffill()

    # Cyclical encodings so the model sees that 23:00 and 00:00 are adjacent
    # (and likewise for the weekly cycle).
    hour = df.index.hour
    dow = df.index.dayofweek
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    df["dow_sin"] = np.sin(2 * np.pi * dow / 7)
    df["dow_cos"] = np.cos(2 * np.pi * dow / 7)
    return df


def chrono_split(df: pd.DataFrame, splits=SPLITS):
    """Split rows chronologically — earliest -> train, latest -> test."""
    n = len(df)
    i_tr = int(n * splits[0])
    i_va = int(n * (splits[0] + splits[1]))
    return df.iloc[:i_tr], df.iloc[i_tr:i_va], df.iloc[i_va:]


def make_windows(feat_df: pd.DataFrame, target: pd.Series,
                 window=WINDOW, horizon=HORIZON):
    """Sliding windows over one split.

    X[i] = scaled features over [i, i+window)
    y[i] = UNSCALED target at i + window + horizon - 1   (real units, for interpretable error)

    Also returns the inputs the naive baselines need, in real units:
      - persistence : the most recent target in the window
      - moving_avg  : mean of the last MA_K targets in the window
    """
    feats = feat_df.to_numpy(dtype="float32")
    tgt = target.to_numpy(dtype="float32")
    X, y, persistence, moving_avg = [], [], [], []
    for i in range(len(feat_df) - window - horizon + 1):
        X.append(feats[i:i + window])
        y.append(tgt[i + window + horizon - 1])
        persistence.append(tgt[i + window - 1])
        moving_avg.append(tgt[i + window - MA_K:i + window].mean())
    return (np.asarray(X), np.asarray(y),
            np.asarray(persistence), np.asarray(moving_avg))


@dataclass
class Prepared:
    X_train: np.ndarray
    y_train: np.ndarray
    X_val: np.ndarray
    y_val: np.ndarray
    X_test: np.ndarray
    y_test: np.ndarray
    persist_train: np.ndarray    # last observed target per train window (for residual targets)
    persist_val: np.ndarray
    base_test: dict              # baseline predictions on the test set, real units
    feature_names: list
    scaler: object               # fitted StandardScaler (needed to serve the model)


def prepare(feature_cols=FEATURE_COLS) -> Prepared:
    df = build_features(feature_cols)
    all_features = feature_cols + TIME_COLS
    train, val, test = chrono_split(df)

    # Fit the scaler on TRAIN ONLY (no peeking at val/test), then reuse it.
    scaler = StandardScaler().fit(train[all_features])

    def windows_for(part: pd.DataFrame):
        scaled = part.copy()
        scaled[all_features] = scaler.transform(part[all_features])
        # Features are scaled; y/baselines come from the UNSCALED target column.
        return make_windows(scaled[all_features], part[TARGET])

    Xtr, ytr, persist_tr, _ = windows_for(train)
    Xva, yva, persist_va, _ = windows_for(val)
    Xte, yte, persist, ma = windows_for(test)

    return Prepared(
        X_train=Xtr, y_train=ytr,
        X_val=Xva, y_val=yva,
        X_test=Xte, y_test=yte,
        persist_train=persist_tr, persist_val=persist_va,
        base_test={"persistence": persist, "moving_avg": ma, "y_true": yte},
        feature_names=all_features,
        scaler=scaler,
    )


def rmse(a, b) -> float:
    return float(np.sqrt(mean_squared_error(a, b)))


if __name__ == "__main__":
    p = prepare()
    print("=== window tensors (samples, timesteps, features) ===")
    print("train", p.X_train.shape, "val", p.X_val.shape, "test", p.X_test.shape)
    print("features:", p.feature_names)
    print(f"\nTarget = {TARGET} | window = {WINDOW}h | horizon = +{HORIZON}h")

    yt = p.base_test["y_true"]
    print("\n=== BASELINES on test (real units; the bar the model must beat) ===")
    for name in ("persistence", "moving_avg"):
        pred = p.base_test[name]
        print(f"{name:12s}  MAE={mean_absolute_error(yt, pred):.3f}  RMSE={rmse(yt, pred):.3f}")
    print(f"\ntest target range: {yt.min():.1f} .. {yt.max():.1f} (mean {yt.mean():.2f})")
