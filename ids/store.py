"""Persistence for the IDS.

Two stores, chosen for how the data is used later:

* **Parquet** for the high-rate FeatureFrame stream -- columnar, compresses well,
  loads straight into pandas/scikit-learn for Stage 7 and the evaluation.
  Each ``flush_seconds`` interval is written and closed as its own complete
  file under ``data/<run_label>/<date>/frames_<HHMMSS>.parquet`` -- not one
  long-lived writer spanning an hour. A ParquetWriter only writes a valid
  footer on close(); keeping one open across a whole rotation window meant
  any hard kill before that close() (a crash, a forced process kill, a power
  blip) corrupted however much had been buffered since the writer opened,
  not just since the last flush. Confirmed the hard way: 4 of 9 early
  recordings were lost to an uncaught-exception version of this (fixed
  separately in ids/run.py's shutdown path), and a 5th to a manual
  Stop-Process kill during a live sensor-check session. Closing every file
  after every flush means the absolute worst case is losing the current
  flush_seconds-sized buffer, never anything already on disk.

* **SQLite** (``data/ids.db``) for the low-rate relational records the
  dashboard and the report query: incidents, per-stage verdicts, and attack-run
  labels. ``attack_runs`` is what makes captures self-labelling -- an attack
  script opens a run, the store stamps every frame in that window with the
  attack type, the script closes the run.

Nothing here is IDS-specific beyond the schema; collectors/detectors/fusion just
call ``FrameStore.append`` and ``FrameStore.log_incident``.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import pathlib
import sqlite3
import threading
import time
import typing
from typing import Any, Optional

import pyarrow as pa
import pyarrow.parquet as pq

from .frame import FeatureFrame

_PA_TYPES = {bool: pa.bool_(), int: pa.int64(), float: pa.float64(), str: pa.string()}


def _frame_schema() -> pa.Schema:
    """A fixed Parquet schema derived from FeatureFrame's own type hints.

    Deliberately NOT pa.Table.from_pylist's default schema inference: that
    infers a batch's schema from whichever values happen to be non-null in
    it, so an all-None column (e.g. rpm before arduino.py exists, or any
    field before its collector's first successful reading) gets typed
    `null`. The next batch with a real value then conflicts with the
    already-created ParquetWriter's schema and crashes on write. A schema
    fixed once, from the dataclass itself, is immune to that.
    """
    hints = typing.get_type_hints(FeatureFrame)
    fields = []
    for f in dataclasses.fields(FeatureFrame):
        hint = hints[f.name]
        if typing.get_origin(hint) is typing.Union:
            hint = next(a for a in typing.get_args(hint) if a is not type(None))
        fields.append(pa.field(f.name, _PA_TYPES.get(hint, pa.string())))
    return pa.schema(fields)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS attack_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    attack_type TEXT    NOT NULL,
    params      TEXT,                       -- JSON
    start_ts    REAL    NOT NULL,
    end_ts      REAL,
    notes       TEXT
);

CREATE TABLE IF NOT EXISTS incidents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            REAL    NOT NULL,
    stage         TEXT    NOT NULL,
    alert_type    TEXT    NOT NULL,
    confidence    REAL    NOT NULL,
    evidence      TEXT,                     -- JSON
    attack_run_id INTEGER REFERENCES attack_runs(id)
);

CREATE TABLE IF NOT EXISTS stage_verdicts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            REAL    NOT NULL,
    stage         TEXT    NOT NULL,
    ok            INTEGER NOT NULL,
    alert_type    TEXT,
    confidence    REAL,
    attack_run_id INTEGER REFERENCES attack_runs(id)
);

CREATE INDEX IF NOT EXISTS ix_incidents_ts       ON incidents(ts);
CREATE INDEX IF NOT EXISTS ix_verdicts_ts        ON stage_verdicts(ts);
CREATE INDEX IF NOT EXISTS ix_runs_window        ON attack_runs(start_ts, end_ts);
"""


class FrameStore:
    def __init__(self, cfg: dict):
        s = cfg["storage"]
        self.data_dir = pathlib.Path(s["data_dir"])
        self.run_label = s.get("run_label", "normal")
        self.db_path = pathlib.Path(s["db_path"])
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.db_path, check_same_thread=False)
        # WAL lets an external reader (a debugging query, ids/ml/dataset.py)
        # run concurrently without blocking this writer -- the default
        # rollback-journal mode serializes them, and a reader holding the file
        # open across this writer's commit raised "database is locked" and
        # killed the live pipeline (2026-10-08). Set once; persists in the
        # database file itself, so this only needs to run here, ever.
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA busy_timeout=5000")  # wait rather than raise on brief contention
        self._db.executescript(_SCHEMA)
        self._db.commit()

        self.flush_seconds = 30  # cap data lost on a hard kill

        self._schema = _frame_schema()
        self._buf: list[dict] = []
        self._last_flush: float = time.time()
        self._active_run: Optional[tuple[int, str]] = None  # (id, attack_type)

    # ------------------------------------------------------------------ frames
    def append(self, frame: FeatureFrame) -> None:
        """Buffer one frame; write a complete, closed Parquet file every flush_seconds."""
        if self._active_run is not None:
            frame.attack_run_id, frame.label = self._active_run
        with self._lock:
            self._buf.append(frame.to_row())
            if frame.ts - self._last_flush >= self.flush_seconds:
                self._write_buf_locked()

    def flush(self) -> None:
        with self._lock:
            self._write_buf_locked()

    def _write_buf_locked(self) -> None:
        """Write the current buffer out as one complete, closed Parquet file.
        Open + write + close in one go so a kill between calls can never
        leave a footerless file -- see the module docstring."""
        if not self._buf:
            return
        table = pa.Table.from_pylist(self._buf, schema=self._schema)
        when = dt.datetime.fromtimestamp(self._buf[0]["ts"])
        out_dir = self.data_dir / self.run_label / when.strftime("%Y-%m-%d")
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"frames_{when.strftime('%H%M%S')}.parquet"
        with pq.ParquetWriter(path, self._schema, compression="zstd") as writer:
            writer.write_table(table)
        self._buf.clear()
        self._last_flush = dt.datetime.now().timestamp()

    # --------------------------------------------------------------- incidents
    def log_incident(self, ts: float, stage: str, alert_type: str,
                     confidence: float, evidence: dict[str, Any] | None = None) -> int:
        run_id = self._active_run[0] if self._active_run else None
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO incidents (ts, stage, alert_type, confidence, evidence, attack_run_id)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (ts, stage, alert_type, confidence,
                 json.dumps(evidence or {}), run_id),
            )
            self._db.commit()
            return int(cur.lastrowid)

    def log_verdict(self, ts: float, stage: str, ok: bool,
                    alert_type: str | None, confidence: float | None) -> None:
        run_id = self._active_run[0] if self._active_run else None
        with self._lock:
            self._db.execute(
                "INSERT INTO stage_verdicts (ts, stage, ok, alert_type, confidence, attack_run_id)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (ts, stage, int(ok), alert_type, confidence, run_id),
            )
            self._db.commit()

    # -------------------------------------------------------------- attack runs
    def start_attack_run(self, attack_type: str, params: dict | None = None,
                         notes: str | None = None) -> int:
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO attack_runs (attack_type, params, start_ts, notes)"
                " VALUES (?, ?, ?, ?)",
                (attack_type, json.dumps(params or {}), time.time(), notes),
            )
            self._db.commit()
            run_id = int(cur.lastrowid)
        self._active_run = (run_id, attack_type)
        return run_id

    def end_attack_run(self, run_id: int) -> None:
        with self._lock:
            self._db.execute(
                "UPDATE attack_runs SET end_ts = ? WHERE id = ?",
                (time.time(), run_id),
            )
            self._db.commit()
        if self._active_run and self._active_run[0] == run_id:
            self._active_run = None

    def close(self) -> None:
        with self._lock:
            if getattr(self, "_closed", False):
                return
            self._write_buf_locked()
            self._db.close()
            self._closed = True
