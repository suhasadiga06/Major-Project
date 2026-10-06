"""Pipeline backbone: collectors -> feature frame -> detectors -> fusion -> store.

This is the skeleton wiring. Collectors and detectors are registered here as
they are implemented (section B onward); with empty lists the loop still runs
and just writes empty frames, which is enough to test the store and timing.

Also keeps the live state (`snapshot()`) that ids/dashboard/server.py polls --
the dashboard runs in its own thread, so every write here happens under
`_state_lock` and every read is a shallow copy taken under the same lock.
"""
from __future__ import annotations

import logging
import pathlib
import threading
import time
from collections import deque

from .collectors.base import Collector
from .detectors.base import Detector, Verdict
from .frame import FeatureFrame
from .fusion import BURST_GAP_S, Fusion
from .lockdown import LockdownController
from .store import FrameStore

log = logging.getLogger("pipeline")


class Pipeline:
    def __init__(self, cfg: dict,
                 collectors: list[Collector] | None = None,
                 detectors: list[Detector] | None = None,
                 shadow_stages: frozenset[str] = frozenset()) -> None:
        self.cfg = cfg
        self.collectors = collectors or []
        self.detectors = detectors or []
        self.store = FrameStore(cfg)
        self.fusion = Fusion(self.store, shadow_stages=shadow_stages)
        self.lockdown = LockdownController(pathlib.Path(cfg["gateway"]["state_path"]))
        self.period = 1.0 / float(cfg["frame"]["rate_hz"])
        self._running = False

        self._detector_names = {d.stage: d.name for d in self.detectors}
        self._state_lock = threading.Lock()
        self._latest_frame: FeatureFrame | None = None
        self._latest_verdicts: list[Verdict] = []
        self._recent_incidents: deque[dict] = deque(maxlen=50)
        self._gw_last_seen: dict[tuple[str, str], float] = {}
        self._tick_count = 0
        self._started_at: float | None = None

        # coil0_edge/time_since_edge computed here, not in poller.py -- see
        # that collector's docstring for why per-collector edge detection is
        # racy (two independent unsynchronized polling loops can silently
        # drop a single-tick edge). Comparing consecutive ASSEMBLED frames on
        # this one deterministic loop can't drop a transition, only detect
        # it up to one tick late.
        self._prev_coil0_cmd: bool | None = None
        self._last_edge_ts: float | None = None

    def _assemble(self) -> FeatureFrame:
        frame = FeatureFrame(ts=time.time())
        for c in self.collectors:
            snap = c.snapshot()
            for k, v in snap.items():
                if hasattr(frame, k):
                    setattr(frame, k, v)

        if frame.coil0_cmd is not None:
            if self._prev_coil0_cmd is not None and frame.coil0_cmd != self._prev_coil0_cmd:
                frame.coil0_edge = "off_to_on" if frame.coil0_cmd else "on_to_off"
                self._last_edge_ts = frame.ts
            self._prev_coil0_cmd = frame.coil0_cmd
        frame.time_since_edge = (
            (frame.ts - self._last_edge_ts) if self._last_edge_ts is not None else float("inf")
        )
        return frame

    def run(self) -> None:
        for c in self.collectors:
            c.start()
        self._running = True
        self._started_at = time.time()
        log.info("pipeline up: %d collectors, %d detectors, %.0f Hz",
                 len(self.collectors), len(self.detectors), self.cfg["frame"]["rate_hz"])
        try:
            next_tick = time.monotonic()
            while self._running:
                frame = self._assemble()
                # Sequential, not a flat list comprehension, so a detector
                # with needs_prior_verdicts=True (Stage 7) can see THIS
                # SAME TICK's earlier verdicts -- see Detector.needs_prior_verdicts.
                verdicts: list[Verdict] = []
                verdicts_by_stage: dict[str, Verdict] = {}
                for d in self.detectors:
                    v = d.check(frame, verdicts_by_stage) if d.needs_prior_verdicts else d.check(frame)
                    verdicts.append(v)
                    verdicts_by_stage[d.stage] = v
                incident = self.fusion.process(frame.ts, verdicts)
                # Lockdown sees every tick (it counts consecutive ticks); the log
                # and dashboard list see only the start of each burst.
                new_incident = incident if (incident and incident.new_burst) else None
                if new_incident:
                    log.warning("INCIDENT %s %s conf=%.2f%s",
                                new_incident.stages, new_incident.alert_types, new_incident.confidence,
                                " [multi-stage]" if new_incident.multi_stage else "")
                self.lockdown.consider(incident)
                self.store.append(frame)
                self._update_state(frame, verdicts, new_incident)

                next_tick += self.period
                sleep = next_tick - time.monotonic()
                if sleep > 0:
                    time.sleep(sleep)
                else:
                    next_tick = time.monotonic()  # fell behind; resync
        finally:
            self.stop()

    def _update_state(self, frame: FeatureFrame, verdicts: list[Verdict], incident) -> None:
        with self._state_lock:
            self._latest_frame = frame
            self._latest_verdicts = verdicts
            self._tick_count += 1
            if incident:
                self._recent_incidents.appendleft({
                    "ts": incident.ts,
                    "stages": incident.stages,
                    "alert_types": incident.alert_types,
                    "confidence": incident.confidence,
                    "multi_stage": incident.multi_stage,
                })

    def record_gateway_block(self, reason: str, src_ip: str, function_code: int, txn_id: int) -> None:
        """Called by the security gateway (ids/gateway.py) on every rejection,
        from its own thread. Writes the block to the incident table and the
        dashboard's recent list, so enforcement is visible on the IDS, not only
        in the gateway's log."""
        ts = time.time()
        key = (reason, src_ip)
        prev = self._gw_last_seen.get(key)
        self._gw_last_seen[key] = ts
        if prev is not None and ts - prev <= BURST_GAP_S:
            return  # same burst of rejections already recorded; the gateway log has every one
        evidence = {"src": src_ip, "function_code": function_code, "txn_id": txn_id,
                    "why": "rejected by the security gateway before reaching the PLC"}
        self.store.log_incident(ts, "gateway", reason, 1.0, evidence)
        with self._state_lock:
            self._recent_incidents.appendleft({
                "ts": ts,
                "stages": ["gateway"],
                "alert_types": [reason],
                "confidence": 1.0,
                "multi_stage": False,
            })

    def snapshot(self) -> dict:
        """Everything ids/dashboard/server.py needs for one /api/status response.
        Safe to call from another thread at any time, including before run()."""
        with self._state_lock:
            frame = self._latest_frame
            verdicts = list(self._latest_verdicts)
            incidents = list(self._recent_incidents)
            tick_count = self._tick_count
            started_at = self._started_at
        return {
            "running": self._running,
            "started_at": started_at,
            "uptime_s": (time.time() - started_at) if started_at else 0.0,
            "tick_count": tick_count,
            "rate_hz": self.cfg["frame"]["rate_hz"],
            "frame": frame.to_row() if frame else None,
            "verdicts": [
                {
                    "stage": v.stage,
                    "name": self._detector_names.get(v.stage, v.stage),
                    "state": v.state,
                    "alert_type": v.alert_type,
                    "confidence": v.confidence,
                    "evidence": v.evidence,
                }
                for v in verdicts
            ],
            "incidents": incidents,
            "collectors": [c.status() for c in self.collectors],
        }

    def stop(self) -> None:
        if getattr(self, "_stopped", False):
            return
        self._stopped = True
        self._running = False
        for c in self.collectors:
            c.stop()
        self.store.close()
        log.info("pipeline down")
