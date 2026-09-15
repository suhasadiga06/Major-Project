# ids/

The IDS host software. See [../docs/detection-design.md](../docs/detection-design.md) for the design.

## Layout

| Path | Role |
|---|---|
| `config.yaml` | Single source of truth — PLC address, allowlist, serial ports, thresholds. Edited by hand. |
| `config.py` | Loads `config.yaml`, warns on `REPLACE_ME` placeholders. |
| `frame.py` | `FeatureFrame` — the record every detection stage consumes. |
| `store.py` | `FrameStore` — Parquet for the frame stream, SQLite for incidents / verdicts / attack-run labels. |
| `collectors/` | One per input source (Arduino, sniffer, poller, PZEM). Thread + `snapshot()`. — *section B* |
| `detectors/` | Stages 1–7, each a function of one `FeatureFrame`. — *section B onward* |
| `fusion.py` | Per-stage verdicts → incidents. |
| `pipeline.py` | Backbone: collectors → frame → detectors → fusion → store, at `frame.rate_hz`. |
| `run.py` | Entrypoint: `python -m ids.run` |
| `dashboard/` | Live view — *section B* |

## Status: section A complete; section B in progress

`python -m ids.run` now runs `poller.py`, `arduino.py`, `sniffer.py`, and
Stage 1 (`s1_network.py`, network policy).

Verified against real hardware, not mocked:
* `poller.py` — heartbeat increments at ~50/s matching the 20ms scan cycle,
  `coil0_cmd` reads correctly.
* `arduino.py` — all four sensor fields confirmed live over COM13: voltage
  (~7V floating-node noise with the SSR open, matches the known/documented
  issue), current (~0.06A idle), temp (stable, realistic drift), RPM
  (correctly settles to 0.0 once the sketch's ~4-5s warm-up — DHT11 gating +
  the 3-second RPM median filter — completes; briefly `None` on every
  (re)connect since opening the serial port resets the Arduino, which is
  normal Arduino behaviour, not a bug here).
* Both confirmed together in the full pipeline, writing correctly-typed
  Parquet frames throughout a 16s run (46 warm-up rows, then 115 stable
  ones).

**Not yet verified**: `sniffer.py`'s actual packet capture. Its classifier
logic is unit-tested against synthetic packets (all 8 cases correct — valid
read/write, unauthorised source, wrong address, bad function code,
malformed, discrete-input-no-target), and it correctly surfaces a capture
failure instead of silently doing nothing (see the module docstring for a
bug that was found and fixed here). But Npcap on this dev machine doesn't
actually work (`winpcap is not installed`), so live capture needs
confirming on the real IDS laptop before Stage 1 output can be trusted.

Stage 1 is logic-complete but its "ok" verdicts don't mean much until the
sniffer's live capture is confirmed — see above.

Next: confirm `sniffer.py` on real Npcap, then Stage 4 (availability).

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Then fill the `REPLACE_ME` values in `config.yaml` (PLC IP from `hostname -I` on
the Pi, this laptop's IP, the Npcap interface name).

## Data store schema (SQLite)

- `attack_runs(id, attack_type, params, start_ts, end_ts, notes)` — an attack
  script opens a run; the store stamps every frame in that window with the
  attack type, making captures self-labelling.
- `incidents(id, ts, stage, alert_type, confidence, evidence, attack_run_id)`
- `stage_verdicts(id, ts, stage, ok, alert_type, confidence, attack_run_id)` —
  every verdict, for offline per-stage detection / false-positive rates.

Frame stream: `data/<run_label>/<date>/frames_<HHMMSS>.parquet` (zstd), rotated
hourly.
