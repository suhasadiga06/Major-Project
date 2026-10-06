"""Fusion -- turn per-stage verdicts into incidents.

Policy (deliberately simple; tune during evaluation):
* any single stage in "alert" -> an incident is logged
* if >=2 stages alert within the same frame, confidence is boosted and the
  incident is tagged multi_stage (useful for the dashboard and the report)
* every verdict (ok/alert/skip) is also written to stage_verdicts so the
  evaluation can compute per-stage detection/FP rates offline
* stages named in `shadow_stages` are logged like any other but EXCLUDED
  from incident-triggering -- see ids/detectors/s7_ml.py's own docstring
  for why Stage 7 starts here: still fully computed and visible every tick,
  just not trusted enough yet to raise a real incident on its own.

This module does not decide truth -- labelling comes from the active attack_run
in the store. Fusion just records what the stages said.
"""
from __future__ import annotations

from dataclasses import dataclass

from .detectors.base import Verdict
from .store import FrameStore


@dataclass
class Incident:
    ts: float
    stages: list[str]
    alert_types: list[str]
    confidence: float
    multi_stage: bool
    # False when every alert here is a continuation of a burst already logged
    # (same stage+type within BURST_GAP_S). The tick still returns an Incident so
    # the lockdown controller can count consecutive ticks, but it is not written
    # to the incident table or the dashboard list again.
    new_burst: bool = True


BURST_GAP_S = 3.0  # a same stage+type alert after a quieter gap than this starts a new incident


class Fusion:
    def __init__(self, store: FrameStore, shadow_stages: frozenset[str] = frozenset(),
                 burst_gap_s: float = BURST_GAP_S) -> None:
        self.store = store
        self.shadow_stages = shadow_stages
        self.burst_gap_s = burst_gap_s
        self._last_seen: dict[tuple[str, str], float] = {}

    def process(self, ts: float, verdicts: list[Verdict]) -> Incident | None:
        for v in verdicts:
            self.store.log_verdict(ts, v.stage, ok=(v.state == "ok"),
                                   alert_type=v.alert_type, confidence=v.confidence)

        alerts = [v for v in verdicts if v.is_alert and v.stage not in self.shadow_stages]
        if not alerts:
            return None

        multi = len(alerts) >= 2
        conf = max(v.confidence for v in alerts)
        if multi:
            conf = min(1.0, conf + 0.15)

        new_burst = False
        for v in alerts:
            key = (v.stage, v.alert_type or "unknown")
            prev = self._last_seen.get(key)
            self._last_seen[key] = ts
            if prev is not None and ts - prev <= self.burst_gap_s:
                continue  # same burst, already recorded when it started
            new_burst = True
            self.store.log_incident(
                ts, stage=v.stage, alert_type=v.alert_type or "unknown",
                confidence=(min(1.0, v.confidence + 0.15) if multi else v.confidence),
                evidence={**v.evidence, "multi_stage": multi,
                          "co_alerts": [a.stage for a in alerts if a is not v]},
            )

        return Incident(
            ts=ts,
            stages=[v.stage for v in alerts],
            alert_types=[v.alert_type or "unknown" for v in alerts],
            confidence=conf,
            multi_stage=multi,
            new_burst=new_burst,
        )
