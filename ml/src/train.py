"""
AirSense ML — Phase 2: train a small 1D-CNN to forecast benzene one hour ahead.

Kept intentionally small (a few thousand params) so it:
  - trains fast on CPU,
  - resists overfitting on ~6.5k training windows,
  - quantizes cleanly to int8 for the ESP32 edge phase later.

Success = test MAE meaningfully below the persistence baseline (~2.19).
"""
from __future__ import annotations

import os
import numpy as np
import tensorflow as tf
from sklearn.metrics import mean_absolute_error

from prep import prepare, rmse, WINDOW, HORIZON, TARGET

# Reproducibility — fixed seeds so runs are comparable.
SEED = 42
np.random.seed(SEED)
tf.random.set_seed(SEED)

MODEL_PATH = "models/cnn_benzene.keras"


def build_model(window: int, n_features: int) -> tf.keras.Model:
    """Two Conv1D blocks over the time axis -> Flatten -> dense head.

    Flatten (not global pooling) keeps each timestep's position, so the model
    can still 'see' the most recent hours — the signal that makes persistence strong.
    The model predicts the RESIDUAL over the last observed value (see main()).
    """
    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(window, n_features)),
        tf.keras.layers.Conv1D(32, kernel_size=3, padding="causal", activation="relu"),
        tf.keras.layers.Conv1D(32, kernel_size=3, padding="causal", activation="relu"),
        tf.keras.layers.Flatten(),
        tf.keras.layers.Dense(32, activation="relu"),
        tf.keras.layers.Dense(1),                    # predicts (benzene[t+H] - benzene[t])
    ])
    model.compile(optimizer="adam", loss="mse", metrics=["mae"])
    return model


def main():
    p = prepare()
    n_features = p.X_train.shape[-1]
    model = build_model(WINDOW, n_features)
    model.summary()

    # Residual framing: train on the CHANGE from the last observed value.
    # Persistence becomes the floor (predict 0 -> match persistence); the model
    # only has to learn the correction on top of it.
    dy_train = p.y_train - p.persist_train
    dy_val = p.y_val - p.persist_val

    early = tf.keras.callbacks.EarlyStopping(
        monitor="val_loss", patience=8, restore_best_weights=True)

    model.fit(
        p.X_train, dy_train,
        validation_data=(p.X_val, dy_val),
        epochs=100, batch_size=64, callbacks=[early], verbose=2,
    )

    # ---- honest evaluation on the held-out test set, in real units ----
    # Reconstruct the actual forecast = last observed value + predicted residual.
    delta_pred = model.predict(p.X_test, verbose=0).ravel()
    pred = p.base_test["persistence"] + delta_pred
    yt = p.y_test
    model_mae, model_rmse = mean_absolute_error(yt, pred), rmse(yt, pred)

    base = p.base_test
    print("\n" + "=" * 56)
    print(f"RESULTS  (target={TARGET}, horizon=+{HORIZON}h, test n={len(yt)})")
    print("=" * 56)
    print(f"{'model':16s} {'MAE':>8s} {'RMSE':>8s}")
    print(f"{'persistence':16s} {mean_absolute_error(yt, base['persistence']):8.3f} "
          f"{rmse(yt, base['persistence']):8.3f}")
    print(f"{'moving_avg':16s} {mean_absolute_error(yt, base['moving_avg']):8.3f} "
          f"{rmse(yt, base['moving_avg']):8.3f}")
    print(f"{'1D-CNN':16s} {model_mae:8.3f} {model_rmse:8.3f}")

    base_mae = mean_absolute_error(yt, base["persistence"])
    improve = (base_mae - model_mae) / base_mae * 100
    print(f"\n1D-CNN vs persistence: {improve:+.1f}% MAE "
          f"({'BEATS baseline' if model_mae < base_mae else 'does NOT beat baseline'})")

    os.makedirs("models", exist_ok=True)
    model.save(MODEL_PATH)
    print(f"\nsaved -> {MODEL_PATH}")


if __name__ == "__main__":
    main()
