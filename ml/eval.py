"""
AirSense ML — evaluate the *saved* models against the naive baselines.

`train.py` and `device_model.py` retrain from scratch. This script instead loads
the committed model artifacts (`models/*.keras` plus their int8 TFLite twins) and
re-scores them on the held-out test set. Two reasons it exists:

  1. Reproducibility — anyone can regenerate the numbers in the README in seconds,
     without waiting on a full retrain.
  2. Edge sanity check — it confirms the int8 model that actually ships to the
     ESP32 keeps the accuracy of the float model it was quantized from.

Every prediction is a residual over persistence, so the forecast is reconstructed
as  last_observed_value + predicted_residual  (identical to training-time eval).

Run from anywhere in the repo:
    python ml/eval.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import tensorflow as tf
from sklearn.metrics import mean_absolute_error

# Make the pipeline modules in src/ importable regardless of the caller's cwd.
HERE = Path(__file__).resolve().parent            # ml/
sys.path.insert(0, str(HERE / "src"))

from prep import prepare, rmse, TARGET, FEATURE_COLS  # noqa: E402  (after sys.path tweak)
from quantize import tflite_predict, evaluate, kb      # noqa: E402

MODELS = HERE / "models"

# The real AirSense hardware emits only one gas signal + temperature + humidity,
# so the device-schema model is trained on exactly those inputs.
DEVICE_FEATURES = [TARGET, "T", "RH"]


def report(title: str, feature_cols: list[str], keras_name: str, int8_name: str) -> None:
    """Load one saved model and its int8 twin, score both on the test set, print a table."""
    p = prepare(feature_cols)
    yt = p.y_test
    persistence = p.base_test["persistence"]
    moving_avg = p.base_test["moving_avg"]

    model = tf.keras.models.load_model(MODELS / keras_name)
    k_mae, k_rmse = evaluate(model.predict(p.X_test, verbose=0).ravel(), persistence, yt)

    int8_bytes = (MODELS / int8_name).read_bytes()
    q_mae, q_rmse = evaluate(tflite_predict(int8_bytes, p.X_test), persistence, yt)

    base_mae = mean_absolute_error(yt, persistence)
    ma_mae = mean_absolute_error(yt, moving_avg)
    vs = lambda mae: (base_mae - mae) / base_mae * 100  # % improvement over persistence
    int8_label = f"1D-CNN int8 ({kb(len(int8_bytes)):.0f} KB)"

    print("\n" + "=" * 66)
    print(f"{title}   (test n={len(yt)}, {model.count_params():,} params)")
    print("=" * 66)
    print(f"{'model':26s} {'MAE':>7s} {'RMSE':>7s}   vs persistence")
    print(f"{'persistence baseline':26s} {base_mae:7.3f} {rmse(yt, persistence):7.3f}        —")
    print(f"{'moving-average baseline':26s} {ma_mae:7.3f} {rmse(yt, moving_avg):7.3f}   {vs(ma_mae):+5.1f}%")
    print(f"{'1D-CNN (keras)':26s} {k_mae:7.3f} {k_rmse:7.3f}   {vs(k_mae):+5.1f}%")
    print(f"{int8_label:26s} {q_mae:7.3f} {q_rmse:7.3f}   {vs(q_mae):+5.1f}%")
    print(f"\nint8 vs keras accuracy change: {(q_mae - k_mae) / k_mae * 100:+.1f}% MAE")


def main() -> None:
    # Full model: all 13 engineered features (5 gas sensors + T/RH/AH + target history + time).
    report("FULL MODEL — benzene forecast, 13 features",
           FEATURE_COLS, "cnn_benzene.keras", "cnn_benzene_int8.tflite")
    # Device model: only what the real hardware sends (gas + temp + humidity).
    report("DEVICE MODEL — gas + temp + humidity (served on-device)",
           DEVICE_FEATURES, "cnn_ppm_device.keras", "cnn_ppm_device_int8.tflite")


if __name__ == "__main__":
    main()
