"""Collector base class.

A collector owns one input source. It runs a background thread, updates
``self._latest`` under a lock, and the frame assembler calls ``snapshot()`` at
each tick to get a plain dict merged into the FeatureFrame.

Contract:
* ``snapshot()`` never blocks and never raises -- if the source is dead it
  returns whatever it has, with ``age`` reflecting staleness.
* ``start()`` / ``stop()`` are idempotent.
* a collector that cannot open its device logs a warning and keeps retrying;
  the pipeline still runs (degraded), which is what "PZEM absent" looks like.
"""
from __future__ import annotations

import abc
import threading
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Reading:
    """Latest value(s) from a source, with the time they were taken."""
    ts: float = 0.0
    values: dict[str, Any] = field(default_factory=dict)

    @property
    def age(self) -> float:
        return float("inf") if self.ts == 0.0 else time.time() - self.ts


class Collector(abc.ABC):
    name: str = "collector"

    def __init__(self) -> None:
        self._latest = Reading()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    # ---- lifecycle -------------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run_guarded, name=self.name, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    # ---- for the frame assembler --------------------------------------
    def snapshot(self) -> dict[str, Any]:
        """Return {field: value, ..., f'{prefix}_age': seconds}. Never raises."""
        with self._lock:
            r = self._latest
        out = dict(r.values)
        out[f"{self.name}_age"] = r.age
        return out

    # ---- for the dashboard -------------------------------------------
    def status(self) -> dict[str, Any]:
        """Connectivity view, independent of how a subclass reshapes snapshot()
        for the frame (e.g. ArduinoCollector renames its age key). Never raises."""
        with self._lock:
            r = self._latest
        return {"name": self.name, "age": r.age, "values": dict(r.values)}

    # ---- for subclasses ---------------------------------------------------
    def _publish(self, **values: Any) -> None:
        with self._lock:
            self._latest = Reading(ts=time.time(), values=values)

    @abc.abstractmethod
    def _run(self) -> None:
        """Loop until self._stop is set. Call self._publish(...) with new data."""

    def _run_guarded(self) -> None:
        import logging

        log = logging.getLogger(f"collector.{self.name}")
        last_err: str | None = None
        while not self._stop.is_set():
            try:
                self._run()
                return
            except Exception as e:  # noqa: BLE001 -- a collector must not kill the pipeline
                # Full traceback once per distinct error; a persistent one (e.g.
                # the Arduino's COM port missing) would otherwise dump a stack
                # every 2s forever and bury every other log line.
                err = f"{type(e).__name__}: {e}"
                if err != last_err:
                    log.exception("%s crashed; retrying every 2s", self.name)
                    last_err = err
                else:
                    log.warning("%s still failing (%s); retrying", self.name, err)
                time.sleep(2.0)
