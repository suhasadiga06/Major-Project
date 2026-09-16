"""Stage 3 -- rate-of-change.

Maximum plausible d/dt per signal, catching values that "teleport" between
physically implausible points faster than the plant's real inertia allows
(e.g. RPM jumping straight to full speed in one frame instead of ramping
over the spin-up time constant). Complements Stage 2 (static bounds): a
spoofed value can sit inside the static bounds and still be flagged here if
it got there too fast.

Only rpm_rate and temp_rate are checked -- frame.py does not currently
compute current_a/voltage_v derivatives (no *_rate field for them), so
electrical rate-of-change isn't available without a collector/pipeline
change; out of scope for this step.

Same None-means-not-observed convention as Stage 2: a rate is only
evaluated once the pipeline has computed it (needs two consecutive
readings), otherwise it's skipped rather than assumed zero.

Thresholds are PLACEHOLDERS pending a normal-operation recording (see
ids/config.yaml and docs/detection-design.md build-order step 4).
"""
from __future__ import annotations

from ..frame import FeatureFrame
from .base import Detector, Verdict

# (frame field, alert name, thresholds.yaml key for the max |rate|)
_RATES = (
    ("rpm_rate", "rpm_rate_exceeded", "rpm_rate_max_per_s"),
    ("temp_rate", "temp_rate_exceeded", "temp_rate_max_per_s"),
)


class RateOfChange(Detector):
    stage = "s3"
    name = "rate_of_change"

    def check(self, frame: FeatureFrame) -> Verdict:
        th = self.th
        severities: dict[str, float] = {}
        evaluated = 0

        for field, alert_name, limit_key in _RATES:
            value = getattr(frame, field)
            if value is None:
                continue
            evaluated += 1
            limit = th[limit_key]
            if limit > 0 and abs(value) > limit:
                severities[alert_name] = (abs(value) - limit) / limit

        if evaluated == 0:
            return Verdict.skip(self.stage, "no rate signals observed yet")
        if not severities:
            return Verdict.ok(self.stage)

        worst_type, worst_severity = max(severities.items(), key=lambda kv: kv[1])
        return Verdict.alert(
            self.stage,
            alert_type=worst_type,
            confidence=min(1.0, worst_severity),
            rpm_rate=frame.rpm_rate,
            temp_rate=frame.temp_rate,
        )
