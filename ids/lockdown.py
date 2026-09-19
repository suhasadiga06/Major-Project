"""Physics-triggered fail-safe -- the missing link between Stage 6
(alert-only) and ids/gateway.py (enforcement-only).

Stages 1-7 only ever ALERT after the fact; ids/gateway.py can actively
REJECT traffic, but only against Rule A (unauthorized-source writes) and
Rule C (replay) -- it has no sensor data, so it can't act on a physics
mismatch by itself. This module is the bridge: when Stage 6 raises an
FDIA-class incident, it flips `lockdown: true` in the SAME state file
(gateway.state_path) the dashboard's manual toggle already writes, which
ids/gateway.py already re-reads on every request. No change to the wire
protocol, no new process, no GPIO/coil access from here -- this only ever
blocks further WRITE commands at the gateway; it never asserts a coil
value itself.

Only FDIA-class alert types trigger it: power_inconsistent and the
fdia_*_mismatch family (ids/detectors/s6_physics.py's 6c/6e). Those can
only fire from a value landing on the FDIA mirror registers that disagrees
with ground truth or with the other mirrored values -- ids/bridge.py is the
only legitimate writer of those registers, so any such mismatch is an
unambiguous network-attack signal, not a sensor quirk.

State-consistency/transient alert types (state_mismatch_*, *_transient*)
are deliberately EXCLUDED from triggering lockdown: those can also fire from
a real hardware hiccup (see CLAUDE.md's stuck-RPM-sensor finding, which held
a false physics-mismatch reading for 15+ seconds after a switching burst) --
auto-locking all PLC writes on a sensor glitch would be a bad failure mode,
not a safety win. They stay alert-only, same as before.
"""
from __future__ import annotations

import json
import logging
import pathlib

from .fusion import Incident

log = logging.getLogger("lockdown")

TRIGGER_ALERT_TYPES = frozenset({
    "power_inconsistent",
    "fdia_voltage_mismatch",
    "fdia_current_mismatch",
    "fdia_temp_mismatch",
    "fdia_rpm_mismatch",
})


class LockdownController:
    def __init__(self, state_path: pathlib.Path, min_confidence: float = 0.3) -> None:
        self.state_path = state_path
        self.min_confidence = min_confidence

    def _read(self) -> dict:
        try:
            return json.loads(self.state_path.read_text())
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self, state: dict) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(state))

    def consider(self, incident: Incident | None) -> None:
        """Called once per pipeline tick with Fusion's incident (or None)."""
        if incident is None:
            return
        hit = any(
            stage == "s6" and alert_type in TRIGGER_ALERT_TYPES
            for stage, alert_type in zip(incident.stages, incident.alert_types)
        )
        if not hit or incident.confidence < self.min_confidence:
            return

        state = self._read()
        if not state.get("security_enabled", False):
            return  # gateway OFF = passthrough; don't latch a lockdown nobody asked for
        if state.get("lockdown"):
            return  # already engaged; avoid hammering the file every tick

        state["lockdown"] = True
        self._write(state)
        log.warning("LOCKDOWN engaged by physics incident: %s conf=%.2f",
                    incident.alert_types, incident.confidence)
