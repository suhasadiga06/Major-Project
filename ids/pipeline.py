"""Pipeline backbone: collectors -> feature frame -> detectors -> fusion -> store.

This is the skeleton wiring. Collectors and detectors are registered here as
they are implemented (section B onward); with empty lists the loop still runs
and just writes empty frames, which is enough to test the store and timing.
"""
from __future__ import annotations

import logging
import time

from .collectors.base import Collector
from .detectors.base import Detector
from .frame import FeatureFrame
from .fusion import Fusion
from .store import FrameStore

log = logging.getLogger("pipeline")


class Pipeline:
    def __init__(self, cfg: dict,
                 collectors: list[Collector] | None = None,
                 detectors: list[Detector] | None = None) -> None:
        self.cfg = cfg
        self.collectors = collectors or []
        self.detectors = detectors or []
        self.store = FrameStore(cfg)
        self.fusion = Fusion(self.store)
        self.period = 1.0 / float(cfg["frame"]["rate_hz"])
        self._running = False

    def _assemble(self) -> FeatureFrame:
        frame = FeatureFrame(ts=time.time())
        for c in self.collectors:
            snap = c.snapshot()
            for k, v in snap.items():
                if hasattr(frame, k):
                    setattr(frame, k, v)
        return frame

    def run(self) -> None:
        for c in self.collectors:
            c.start()
        self._running = True
        log.info("pipeline up: %d collectors, %d detectors, %.0f Hz",
                 len(self.collectors), len(self.detectors), self.cfg["frame"]["rate_hz"])
        try:
            next_tick = time.monotonic()
            while self._running:
                frame = self._assemble()
                verdicts = [d.check(frame) for d in self.detectors]
                incident = self.fusion.process(frame.ts, verdicts)
                if incident:
                    log.warning("INCIDENT %s %s conf=%.2f%s",
                                incident.stages, incident.alert_types, incident.confidence,
                                " [multi-stage]" if incident.multi_stage else "")
                self.store.append(frame)

                next_tick += self.period
                sleep = next_tick - time.monotonic()
                if sleep > 0:
                    time.sleep(sleep)
                else:
                    next_tick = time.monotonic()  # fell behind; resync
        finally:
            self.stop()

    def stop(self) -> None:
        if getattr(self, "_stopped", False):
            return
        self._stopped = True
        self._running = False
        for c in self.collectors:
            c.stop()
        self.store.close()
        log.info("pipeline down")
