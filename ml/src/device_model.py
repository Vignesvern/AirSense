"""
AirSense ML — device-schema model.

The real AirSense device only produces ONE gas signal + temperature + humidity.
So we retrain the forecaster on exactly that schema (gas + T + RH), using the
analogous UCI columns, so the served model's inputs == what the device sends.

Mapping (UCI -> AirSense Firebase field):
    C6H6(GT)  ->  reading['ppm']   (the metal-oxide gas / air-quality value)
    T         ->  reading['temp']
    RH        ->  reading['humid']

Produces:
    models/cnn_ppm_device.keras / _float32.tflite / _int8.tflite
    models/serving_config.json   (feature order + scaler stats for the Cloud Function)
"""
from __future__ import annotations

import json
import os
import numpy as np
import tensorflow as tf
from sklearn.metrics import mean_absolute_error

from prep import prepare, rmse, TIME_COLS, TARGET, WINDOW, HORIZON
from train import build_model
from quantize import convert_float, convert_int8, tflite_predict, evaluate, kb

# Device's real signals (gas analog + temp + humidity). Target keeps its history.
DEVICE_FEATURES = [TARGET, "T", "RH"]
# Maps each model feature to the Firebase field the device writes.
FIELD_MAP = {TARGET: "ppm", "T": "temp", "RH": "humid"}
# Forecast "unhealthy" alert boundary (configurable; matches the app's Unhealthy band).
UNHEALTHY_THRESHOLD = 100.0

KERAS_PATH = "models/cnn_ppm_device.keras"
FLOAT_TFLITE = "models/cnn_ppm_device_float32.tflite"
INT8_TFLITE = "models/cnn_ppm_device_int8.tflite"
CONFIG_PATH = "models/serving_config.json"


def main():
    p = prepare(DEVICE_FEATURES)
    n_features = p.X_train.shape[-1]
    print(f"device-schema features ({n_features}): {p.feature_names}")

    model = build_model(WINDOW, n_features)

    # Residual-over-persistence framing (same as the full model).
    dy_train = p.y_train - p.persist_train
    dy_val = p.y_val - p.persist_val
    early = tf.keras.callbacks.EarlyStopping(
        monitor="val_loss", patience=8, restore_best_weights=True)
    model.fit(p.X_train, dy_train, validation_data=(p.X_val, dy_val),
              epochs=100, batch_size=64, callbacks=[early], verbose=2)

    # Quantize.
    os.makedirs("models", exist_ok=True)
    model.save(KERAS_PATH)
    float_bytes = convert_float(model)
    int8_bytes = convert_int8(model, p.X_train)
    with open(FLOAT_TFLITE, "wb") as f:
        f.write(float_bytes)
    with open(INT8_TFLITE, "wb") as f:
        f.write(int8_bytes)

    # Evaluate (real units), reconstructing forecast = persistence + residual.
    yt = p.y_test
    persistence = p.base_test["persistence"]
    base_mae = mean_absolute_error(yt, persistence)
    k_mae, k_rmse = evaluate(model.predict(p.X_test, verbose=0).ravel(), persistence, yt)
    q_mae, q_rmse = evaluate(tflite_predict(int8_bytes, p.X_test), persistence, yt)

    # Export everything the Cloud Function needs to reproduce preprocessing.
    config = {
        "feature_order": p.feature_names,          # exact column order fed to the model
        "field_map": FIELD_MAP,                     # model feature -> Firebase field
        "time_cols": TIME_COLS,                     # derived from the reading timestamp
        "target": TARGET,
        "window": WINDOW,
        "horizon": HORIZON,
        "scaler_mean": p.scaler.mean_.tolist(),
        "scaler_scale": p.scaler.scale_.tolist(),
        "unhealthy_threshold": UNHEALTHY_THRESHOLD,
        "residual_over_persistence": True,
    }
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)

    print("\n" + "=" * 56)
    print("DEVICE-SCHEMA MODEL (gas + temp + humid)")
    print("=" * 56)
    print(f"{'persistence':16s} MAE={base_mae:6.3f}")
    print(f"{'1D-CNN (keras)':16s} MAE={k_mae:6.3f}  RMSE={k_rmse:6.3f}")
    print(f"{'1D-CNN (int8)':16s} MAE={q_mae:6.3f}  RMSE={q_rmse:6.3f}")
    print(f"int8 size: {kb(len(int8_bytes)):.1f} KB | beats baseline by "
          f"{(base_mae - q_mae)/base_mae*100:.1f}% MAE")
    print(f"\nsaved -> {INT8_TFLITE}\nsaved -> {CONFIG_PATH}")


if __name__ == "__main__":
    main()
