"""Stage 5 -- sequence / replay.

Two checks, both about the SHAPE and TIMING of otherwise well-formed,
correctly-addressed, correctly-sourced traffic -- the things Stage 1
(content policy) can't see because it only looks at one packet at a time
against static rules:

* **Replay**: collectors/sniffer.py's _is_replay() flags an exact (src,
  MBAP transaction ID, payload) reseen within `network.replay_window_s` as
  `duplicate_pkts` instead of `poll`/`write`. A captured-and-resent valid
  command is invisible to Stage 1 (it's a legitimate source, address, and
  function code) but never happens from a real Modbus client, since
  pymodbus increments the transaction ID every call.
* **No operator context**: this rig's only legitimate coil-0 writes come
  from a human clicking hmi/'s toggle -- two writes closer together than a
  person can plausibly click are a scripted/replayed command even if the
  source IP is allowlisted and under Stage 4's raw write-rate ceiling.
  Tracked from frame.coil0_edge (poller.py's observed state-change signal,
  fired regardless of who wrote it), which is why this detector keeps its
  own instance state (previous edge timestamp) instead of being a pure
  per-frame function like Stages 1-3.

STATUS: built 2026-09-17, once Stage 1's live-capture path was confirmed
working (this stage depends on it -- see docs/detection-design.md's build
order). `min_operator_gap_s` is a design estimate, not calibrated: the
data/normal/ recordings available so far have zero coil writes in them (the
SSR was never toggled during those sessions), so there's no real inter-click
timing to calibrate from yet.
"""
from __future__ import annotations

from ..frame import FeatureFrame
from .base import Detector, Verdict

_MAX_DUPLICATE_CONFIDENCE_AT = 3  # a window with this many duplicates maxes out confidence


class SequenceReplay(Detector):
    stage = "s5"
    name = "sequence_replay"

    def __init__(self, cfg: dict) -> None:
        super().__init__(cfg)
        self._last_edge_ts: float | None = None

    def check(self, frame: FeatureFrame) -> Verdict:
        severities: dict[str, float] = {}
        evidence: dict[str, float | int] = {}

        if frame.duplicate_pkts:
            severities["replay_duplicate_pdu"] = min(
                1.0, frame.duplicate_pkts / _MAX_DUPLICATE_CONFIDENCE_AT
            )
            evidence["duplicate_pkts"] = frame.duplicate_pkts

        if frame.coil0_edge is not None:
            if self._last_edge_ts is not None:
                gap = frame.ts - self._last_edge_ts
                min_gap = self.th.get("min_operator_gap_s", 1.0)
                if gap < min_gap:
                    severities["machine_speed_toggle"] = (min_gap - gap) / min_gap
                    evidence["edge_gap_s"] = gap
            self._last_edge_ts = frame.ts

        if not severities:
            return Verdict.ok(self.stage)

        worst_type, worst_severity = max(severities.items(), key=lambda kv: kv[1])
        return Verdict.alert(
            self.stage, alert_type=worst_type, confidence=min(1.0, worst_severity), **evidence
        )
