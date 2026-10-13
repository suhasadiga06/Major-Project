"""Stage 6 -- physics validation, sub-checks 6a (state consistency), 6b
(transient signature), 6c (electrical self-consistency), and 6e
(independent-vs-reported / FDIA). See docs/detection-design.md Section 5 for
the full five-sub-check design; 6d (thermal model) is out of scope (CLAUDE.md
"FINAL SCOPE": the DHT11 is too coarse to add independent evidence).

6a/6b (see their own comments below) cross-check frame.coil0_cmd against the
DIRECT sensor readings (current_a, rpm) -- signals a network attacker cannot
reach at all, since they come straight off the Arduino's serial line.

6c/6e instead use ids/bridge.py's mirrored copy of those same readings
(frame.plc_*), which DOES sit on the Modbus wire and so CAN be corrupted by
a network attacker (malicious write, ARP-MITM) -- that's the whole point of
the FDIA target, see plc-config/README.md. 6e is the direct comparison:
mirrored vs. ground-truth, any mismatch beyond tolerance is FDIA. 6c is
narrower: it only checks the mirrored values against EACH OTHER (does
reported apparent power match reported voltage * reported current), which
catches a naive attack that edits one register but not the others, even
without needing to know what the true values are. Both skip if the mirror
data is stale (plc_mirror_age past plc_mirror_max_age_s) -- a disconnected
bridge looks like every register frozen at its last value, which is a
liveness problem, not FDIA, and 6e would otherwise misread it as a mismatch
the instant ground truth moves on.

STATUS: 6a/6b built and live-verified 2026-09-17 (see ids/config.yaml's
comments -- a live run caught and fixed a grace-period gap replay/synthetic
testing missed). 6c/6e built the same day once ids/bridge.py existed;
verified live too (see CLAUDE.md) -- both the clean path (no false positives
while the bridge mirrors real idle-state readings) and a genuine live true
positive (a register corrupted directly over Modbus while the pipeline was
running, with no motor/hardware involved).
"""
from __future__ import annotations

from ..frame import FeatureFrame
from .base import Detector, Verdict


class PhysicsValidation(Detector):
    stage = "s6"
    name = "physics_validation"

    def __init__(self, cfg: dict) -> None:
        super().__init__(cfg)
        # Has |rpm_rate| shown real movement since the last coil0_edge?
        self._transient_seen = False
        # Has the FDIA mirror ever held a non-zero value this session? At
        # IDS start-up (or after a PLC reboot zeroes %QW1-%QW5) the poller
        # reads all-zero mirror registers until the bridge's first write,
        # which 6c/6e saw as a multi-tick fdia_temp_mismatch and could latch
        # the gateway lockdown (seen live 2026-10-13 at 14:22 and 15:51).
        # Only the session's FIRST all-zero stretch is skipped: once a real
        # value has been seen, an all-zero mirror is checked like any other
        # (so an attacker zeroing the registers later is still caught).
        self._mirror_written = False

    def _settling_grace(self, cmd: bool) -> float:
        key = "state_grace_rpm_up_s" if cmd else "state_grace_rpm_down_s"
        return self.th[key]

    @staticmethod
    def _mismatch(reported: float | None, truth: float | None, floor: float, pct: float) -> float | None:
        """Severity (0..1+) of `reported` vs `truth` outside max(floor, truth*pct), or None if within tolerance / not comparable."""
        if reported is None or truth is None:
            return None
        tol = max(floor, abs(truth) * pct)
        diff = abs(reported - truth)
        return (diff - tol) / tol if diff > tol else None

    def check(self, frame: FeatureFrame) -> Verdict:
        th = self.th
        severities: dict[str, float] = {}
        evidence: dict[str, float | str] = {}
        cmd = frame.coil0_cmd
        tse = frame.time_since_edge

        if frame.coil0_edge is not None:
            self._transient_seen = False

        transient_floor = th["transient_rpm_rate_min"]
        real_movement_now = frame.rpm_rate is not None and abs(frame.rpm_rate) > transient_floor
        if real_movement_now:
            self._transient_seen = True

        if cmd is not None:
            # --- 6a: state consistency, each signal past its own settling grace ---
            if frame.current_a is not None and tse > th["state_grace_current_s"]:
                current_says_on = frame.current_a > th["current_on_min_a"]
                if cmd != current_says_on:
                    severities["state_mismatch_current"] = 1.0
                    evidence["current_a"] = frame.current_a

            past_rpm_grace = tse > self._settling_grace(cmd)
            if frame.rpm is not None and past_rpm_grace:
                rpm_says_on = frame.rpm > th["rpm_on_min"]
                if cmd != rpm_says_on:
                    severities["state_mismatch_rpm"] = 1.0
                    evidence["rpm"] = frame.rpm

            # --- 6b: transient signature, evaluated once past the settling window ---
            if past_rpm_grace:
                # rpm_rate is None whenever the Arduino hub is disconnected or still
                # warming up. "No movement observed" is only a finding if we could
                # actually have observed movement -- with no sensor data it's
                # unknowable, and alerting every tick (15k+ false incidents once,
                # on a laptop with no Arduino attached) is noise, not detection.
                # Only an ON command must produce visible movement. An OFF command
                # to an already-stopped motor correctly produces none, so flagging
                # it used to alert on every tick until the next edge (the 6b latch).
                if (cmd is True and frame.rpm_rate is not None and not self._transient_seen
                        and tse != float("inf")):
                    severities["no_transient_after_command"] = 1.0
                if real_movement_now:
                    severities["unexpected_transient"] = min(1.0, abs(frame.rpm_rate) / transient_floor / 3)
                    evidence["rpm_rate"] = frame.rpm_rate

        # --- 6c/6e: only meaningful once the bridge has written something recent ---
        if not self._mirror_written:
            mirror = (frame.plc_voltage_v, frame.plc_current_a, frame.plc_rpm, frame.plc_temp_c, frame.plc_power_w)
            self._mirror_written = any(v not in (None, 0, 0.0) for v in mirror)
        if self._mirror_written and frame.plc_mirror_age <= th["plc_mirror_max_age_s"]:
            # 6c -- reported apparent power vs reported voltage * reported current
            if frame.plc_power_w is not None and frame.plc_voltage_v is not None and frame.plc_current_a is not None:
                expected_power = frame.plc_voltage_v * frame.plc_current_a
                sev = self._mismatch(frame.plc_power_w, expected_power, th["fdia_power_tol_w"], th["fdia_power_tol_pct"])
                if sev is not None:
                    severities["power_inconsistent"] = min(1.0, sev)
                    evidence["plc_power_w"] = frame.plc_power_w
                    evidence["expected_power_w"] = expected_power

            # 6e -- mirrored (network-reachable) vs ground truth (direct serial).
            # Voltage, current and temperature are skipped for `fdia_edge_grace_s`
            # after a coil edge: the mirrored copy travels Arduino -> bridge (2 Hz)
            # -> PLC -> poller and lags the direct reading by 0.1-0.6 s, which at a
            # legitimate start/stop looks like a 2-6 frame mismatch (and would latch
            # the gateway lockdown). Trade-off: injections of these three registers
            # are not checked in that one-second window (RPM has its own, longer grace).
            past_edge_grace = tse > th["fdia_edge_grace_s"]
            for name, reported, truth, floor, pct in (
                ("voltage", frame.plc_voltage_v, frame.voltage_v, th["fdia_voltage_tol_v"], th["fdia_voltage_tol_pct"]),
                ("current", frame.plc_current_a, frame.current_a, th["fdia_current_tol_a"], th["fdia_current_tol_pct"]),
                ("temp", frame.plc_temp_c, frame.temp_c, th["fdia_temp_tol_c"], 0.0),
            ):
                sev = self._mismatch(reported, truth, floor, pct) if past_edge_grace else None
                if sev is not None:
                    severities[f"fdia_{name}_mismatch"] = min(1.0, sev)
                    evidence[f"plc_{name}"] = reported
                    evidence[f"true_{name}"] = truth

            # rpm's mismatch is only meaningful past its own settling grace
            # (same asymmetric spin-up/coast-down reasoning as 6a) -- the
            # bridge's 2Hz cadence can legitimately lag a fast rpm swing.
            if cmd is not None and tse > self._settling_grace(cmd):
                sev = self._mismatch(frame.plc_rpm, frame.rpm, th["fdia_rpm_tol_rpm"], th["fdia_rpm_tol_pct"])
                if sev is not None:
                    severities["fdia_rpm_mismatch"] = min(1.0, sev)
                    evidence["plc_rpm"] = frame.plc_rpm
                    evidence["true_rpm"] = frame.rpm

        if not severities:
            return Verdict.ok(self.stage)

        worst_type, worst_confidence = max(severities.items(), key=lambda kv: kv[1])
        evidence["why"] = self._explain(worst_type, evidence, cmd)
        return Verdict.alert(self.stage, alert_type=worst_type, confidence=worst_confidence, **evidence)

    @staticmethod
    def _explain(alert_type: str, evidence: dict[str, float], cmd: bool | None) -> str:
        """Human-readable one-liner for the dashboard's incident feed --
        without this, the UI falls back to 'No data yet' even though the
        actual mismatched numbers are already sitting in `evidence`."""
        cmd_word = "on" if cmd else "off"
        if alert_type == "state_mismatch_current":
            return f"commanded {cmd_word} but current reads {evidence['current_a']:.2f}A"
        if alert_type == "state_mismatch_rpm":
            return f"commanded {cmd_word} but RPM reads {evidence['rpm']:.0f}"
        if alert_type == "no_transient_after_command":
            return f"commanded {cmd_word} but no real movement followed"
        if alert_type == "unexpected_transient":
            return f"real movement (rpm_rate={evidence['rpm_rate']:.0f}/s) with no recent command"
        if alert_type == "power_inconsistent":
            return (f"PLC reports {evidence['plc_power_w']:.1f}W, but its own "
                    f"voltage*current implies {evidence['expected_power_w']:.1f}W")
        if alert_type.startswith("fdia_") and alert_type.endswith("_mismatch"):
            name = alert_type.removeprefix("fdia_").removesuffix("_mismatch")
            return f"PLC reports {name} = {evidence[f'plc_{name}']:.1f}, but the real sensor reads {evidence[f'true_{name}']:.1f}"
        return alert_type
