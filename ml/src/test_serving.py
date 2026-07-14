"""Offline check: reproduce the Cloud Function's serving math from RAW data
(scale with exported stats -> int8 model -> reconstruct) and confirm the
forecast is sensible. Mirrors functions/main.py preprocessing exactly."""
import json, numpy as np, tensorflow as tf
from prep import build_features, TARGET, WINDOW, HORIZON

CFG = json.load(open("../../functions/serving_config.json"))
mean = np.asarray(CFG["scaler_mean"], np.float32)
scale = np.asarray(CFG["scaler_scale"], np.float32)

df = build_features([TARGET, "T", "RH"])          # raw features + time cols
order = CFG["feature_order"]

interp = tf.lite.Interpreter(model_path="../../functions/model_int8.tflite")
interp.allocate_tensors()
i_in = interp.get_input_details()[0]["index"]
i_out = interp.get_output_details()[0]["index"]

errs = []
for k in (1000, 3000, 5000, 7000):                # a few windows across the series
    raw = df[order].to_numpy(np.float32)[k:k+WINDOW]
    X = (raw - mean) / scale
    interp.set_tensor(i_in, X[np.newaxis].astype(np.float32))
    interp.invoke()
    delta = float(interp.get_tensor(i_out).ravel()[0])
    last_gas = float(raw[-1, 0])                   # C6H6 is feature 0
    pred = last_gas + delta
    actual = float(df[TARGET].iloc[k + WINDOW + HORIZON - 1])
    errs.append(abs(pred - actual))
    print(f"window@{k}: current={last_gas:6.2f}  predicted={pred:6.2f}  "
          f"actual_next={actual:6.2f}  abs_err={abs(pred-actual):.2f}")
print(f"\nmean abs error over samples: {np.mean(errs):.2f}  (sane if ~1-2, near test MAE)")
