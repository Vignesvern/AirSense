"""
AirSense ML — Phase 4 prep: convert the trained Keras model to TFLite and
fully int8-quantize it for the ESP32 / TFLite Micro edge target.

Reports, honestly, on the held-out test set:
  - model size: Keras vs float32 TFLite vs int8 TFLite
  - accuracy: does int8 quantization cost us anything vs the float model?

The model predicts the RESIDUAL over persistence, so every prediction is
reconstructed as  forecast = last_observed_value + predicted_residual
(identical to training-time evaluation).
"""
from __future__ import annotations

import os
import numpy as np
import tensorflow as tf
from sklearn.metrics import mean_absolute_error

from prep import prepare, rmse

KERAS_PATH = "models/cnn_benzene.keras"
FLOAT_TFLITE = "models/cnn_benzene_float32.tflite"
INT8_TFLITE = "models/cnn_benzene_int8.tflite"


def convert_float(model) -> bytes:
    """Plain TFLite conversion (float32 weights), no quantization."""
    conv = tf.lite.TFLiteConverter.from_keras_model(model)
    return conv.convert()


def convert_int8(model, x_train) -> bytes:
    """Full integer (int8) quantization using a representative dataset.

    The representative samples let the converter calibrate activation ranges so
    weights AND activations become int8 — the form TFLite Micro runs on an MCU.
    I/O is kept float32 so Python evaluation stays simple.
    """
    def representative_dataset():
        # A few hundred real training windows are plenty for calibration.
        for i in range(0, min(300, len(x_train))):
            yield [x_train[i:i + 1].astype(np.float32)]

    conv = tf.lite.TFLiteConverter.from_keras_model(model)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    conv.representative_dataset = representative_dataset
    conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    return conv.convert()


def tflite_predict(model_bytes: bytes, X: np.ndarray) -> np.ndarray:
    """Run a TFLite model over X (one sample at a time) and return raw outputs."""
    interp = tf.lite.Interpreter(model_content=model_bytes)
    interp.allocate_tensors()
    in_idx = interp.get_input_details()[0]["index"]
    out_idx = interp.get_output_details()[0]["index"]
    out = np.empty(len(X), dtype=np.float32)
    for i in range(len(X)):
        interp.set_tensor(in_idx, X[i:i + 1].astype(np.float32))
        interp.invoke()
        out[i] = interp.get_tensor(out_idx).ravel()[0]
    return out


def evaluate(delta_pred, persistence, y_true):
    """Reconstruct forecast from residual + persistence, return (MAE, RMSE)."""
    pred = persistence + delta_pred
    return mean_absolute_error(y_true, pred), rmse(y_true, pred)


def kb(n_bytes: int) -> float:
    return n_bytes / 1024.0


def main():
    p = prepare()
    model = tf.keras.models.load_model(KERAS_PATH)

    float_bytes = convert_float(model)
    int8_bytes = convert_int8(model, p.X_train)
    with open(FLOAT_TFLITE, "wb") as f:
        f.write(float_bytes)
    with open(INT8_TFLITE, "wb") as f:
        f.write(int8_bytes)

    persistence = p.base_test["persistence"]
    yt = p.y_test

    # Keras (reference)
    keras_delta = model.predict(p.X_test, verbose=0).ravel()
    keras_mae, keras_rmse = evaluate(keras_delta, persistence, yt)
    # TFLite float32
    f_delta = tflite_predict(float_bytes, p.X_test)
    f_mae, f_rmse = evaluate(f_delta, persistence, yt)
    # TFLite int8
    q_delta = tflite_predict(int8_bytes, p.X_test)
    q_mae, q_rmse = evaluate(q_delta, persistence, yt)

    keras_size = os.path.getsize(KERAS_PATH)
    base_mae = mean_absolute_error(yt, persistence)

    print("\n" + "=" * 60)
    print("SIZE  (smaller = better for the ESP32)")
    print("=" * 60)
    print(f"{'Keras .keras':22s} {kb(keras_size):8.1f} KB")
    print(f"{'TFLite float32':22s} {kb(len(float_bytes)):8.1f} KB")
    print(f"{'TFLite int8':22s} {kb(len(int8_bytes)):8.1f} KB"
          f"   ({len(float_bytes)/len(int8_bytes):.1f}x smaller than float32)")

    print("\n" + "=" * 60)
    print("ACCURACY on test (benzene units; lower MAE = better)")
    print("=" * 60)
    print(f"{'persistence baseline':22s} MAE={base_mae:6.3f}")
    print(f"{'Keras (reference)':22s} MAE={keras_mae:6.3f}  RMSE={keras_rmse:6.3f}")
    print(f"{'TFLite float32':22s} MAE={f_mae:6.3f}  RMSE={f_rmse:6.3f}")
    print(f"{'TFLite int8':22s} MAE={q_mae:6.3f}  RMSE={q_rmse:6.3f}")
    drop = (q_mae - keras_mae) / keras_mae * 100
    print(f"\nint8 accuracy change vs Keras: {drop:+.1f}% MAE")
    print(f"int8 still beats baseline by {(base_mae - q_mae)/base_mae*100:.1f}% MAE")
    print(f"\nsaved -> {FLOAT_TFLITE}\nsaved -> {INT8_TFLITE}")


if __name__ == "__main__":
    main()
