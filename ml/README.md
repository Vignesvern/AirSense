# AirSense ML - Predictive Air Quality

The machine-learning pipeline that makes AirSense predictive: it forecasts the
air-quality (gas) reading ~1 hour ahead from a window of recent sensor history,
so the app can warn *before* air quality degrades.

The trained, quantized model produced here is served by the Firebase Cloud
Function in [`../functions`](../functions).

## Results (held-out test set, real units)

| Model | MAE | vs. baseline |
|---|---|---|
| Persistence baseline (repeat last value) | 2.19 | - |
| 1D-CNN (device schema: gas + temp + humidity) | **1.63** | **~26% better** |
| Same model, int8-quantized (~35 KB) | 1.63 | ~0% accuracy loss |

## Pipeline (files in `src/`)

| File | What it does |
|---|---|
| `data.py` | Loads and cleans the UCI Air Quality CSV (handles the `-200` missing-value sentinel, European decimals, timestamp parsing). |
| `prep.py` | Feature engineering, imputation, cyclical time features, **leakage-free chronological split**, train-only scaling, sliding windows, and naive baselines. |
| `train.py` | Trains a small 1D-CNN using **residual-over-persistence** framing; compares against baselines. |
| `quantize.py` | Converts to TensorFlow Lite and int8-quantizes for edge/microcontroller use. |
| `device_model.py` | Retrains on the **real device schema** (gas + temp + humidity) and exports `serving_config.json` for the Cloud Function. |
| `test_serving.py` | Offline check that the serving math (scale -> model -> reconstruct) reproduces sensible forecasts. |

`make_report.py`, `make_cheatsheet.py`, `make_diagram.py` generate the project
documentation and architecture diagram.

## Key design decisions (the "why")

- **UCI Air Quality dataset**: its metal-oxide gas sensors + temperature + humidity mirror AirSense's MQ-135 + DHT11, so the model is relevant to the real device.
- **Chronological split, train-only scaling**: prevents data leakage (future information contaminating training) - essential for honest time-series evaluation.
- **Baselines first**: a model is only worth shipping if it beats "just repeat the last value."
- **Residual-over-persistence**: predict the *change* from the last value, making the baseline a floor the model can only improve on. (This is also what turned an early model that *lost* to the baseline into a ~26% win.)
- **int8 quantization**: ~3.3x smaller with ~0% accuracy loss, so the model can run on an ESP32 via TensorFlow Lite Micro.
- **Match the model to the real hardware**: the device produces one gas signal + temp + humidity; the simpler model matching that was actually *more* accurate than a richer one.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# dataset CSV is included under data/; then:
cd src
python prep.py          # baselines + data report
python train.py         # train the 1D-CNN
python quantize.py      # TFLite + int8
python device_model.py  # device-schema model + serving_config.json
```

## Notes / future work
- Trained on the public UCI dataset as a proxy; next step is to collect real device history and retrain.
- The firmware currently samples every ~2s while the model expects hourly data; sample hourly or retrain at the device cadence before a live deployment.
