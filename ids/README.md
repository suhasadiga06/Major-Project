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

## Status: section A (skeleton) complete

`python -m ids.run` runs the loop with **no collectors or detectors registered** —
it assembles empty frames at 10 Hz and writes them to Parquet, and creates
`data/gridshield.db` with the schema. That verifies the store and timing.

Section B adds the real collectors and Stages 1 + 4.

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
