"""Stage 2 -- threshold.

Static physical bounds on the independent sensor signals (RPM, temperature,
current, voltage) from ids/config.yaml. Catches crude value spoofing and
out-of-range readings -- the "somebody just wrote a wild number" case that
Stage 6 (physics validation) doesn't need to be reached for.

Each signal is checked independently and only when present (frame.py's
"None = not observed" convention holds here: a signal the collector hasn't
reported yet is not evaluated, not treated as in- or out-of-bounds). If none
of the four signals are currently observable, the stage returns
Verdict.skip() rather than a false "ok".

Thresholds are PLACEHOLDERS pending a normal-operation recording (see
ids/config.yaml and docs/detection-design.md build-order step 4).
"""
from __future__ import annotations

from ..frame import FeatureFrame
from .base import Detector, Verdict

# (frame field, alert name, lower bound -- literal or a thresholds.yaml key, upper bound key)
_BOUNDS = (
    ("rpm", "rpm_out_of_range", 0.0, "rpm_max"),
    ("temp_c", "temp_out_of_range", "temp_c_min", "temp_c_max"),
    ("current_a", "current_out_of_range", 0.0, "current_a_max"),
    ("voltage_v", "voltage_out_of_range", "voltage_v_min", "voltage_v_max"),
)


class Threshold(Detector):
    stage = "s2"
    name = "threshold"

    def check(self, frame: FeatureFrame) -> Verdict:
        th = self.th
        severities: dict[str, float] = {}
        evaluated = 0

        for field, alert_name, lo, hi in _BOUNDS:
            value = getattr(frame, field)
            if value is None:
                continue
            evaluated += 1
            lo_val = th[lo] if isinstance(lo, str) else lo
            hi_val = th[hi] if isinstance(hi, str) else hi
            if value < lo_val:
                severities[alert_name] = (lo_val - value) / max(abs(lo_val), 1e-6)
            elif value > hi_val:
                severities[alert_name] = (value - hi_val) / max(abs(hi_val), 1e-6)

        if evaluated == 0:
            return Verdict.skip(self.stage, "no sensor signals observed yet")
        if not severities:
            return Verdict.ok(self.stage)

        worst_type, worst_severity = max(severities.items(), key=lambda kv: kv[1])
        return Verdict.alert(
            self.stage,
            alert_type=worst_type,
            confidence=min(1.0, worst_severity),
            rpm=frame.rpm,
            temp_c=frame.temp_c,
            current_a=frame.current_a,
            voltage_v=frame.voltage_v,
        )
