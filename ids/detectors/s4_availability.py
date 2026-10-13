"""Stage 4 -- availability / heartbeat.

Two families of check, both against thresholds in ids/config.yaml, and both
already fed by collectors verified against real hardware/traffic:

* **Liveness** (from poller.py): the heartbeat register must be
  incrementing at roughly the PLC's scan rate, and never "frozen" (unchanged
  for `heartbeat_frozen_after_s`). Catches a hung/crashed/rebooted PLC --
  frozen is the unambiguous case (confidence 1.0); an out-of-band rate is a
  softer anomaly (e.g. scan-cycle interference) since the PLC is still
  visibly running.
* **Flood/DoS** (from sniffer.py): poll rate, write rate, concurrent TCP
  connections, and SYN rate, each capped in config.yaml. Catches a
  read-flood, write-flood, or connection-exhaustion DoS -- exactly what
  attack/dos_flood.py's three modes are built to trigger.

Like Stage 1, one Verdict per frame -- if several checks fire at once (e.g.
a flood also disturbs the heartbeat rate), the worst one (by how far past
its threshold, as a ratio) is reported; `evidence` carries every raw value
so the others aren't lost.

heartbeat_rate/heartbeat_frozen can be momentarily unreliable right after
`ids.run` starts (poller.py needs a couple of readings to establish a
rate) -- frame.py's convention holds here too: a genuinely unavailable
signal is None, not zero, and this stage skips a check it can't evaluate
rather than guessing.
"""
from __future__ import annotations

import time

from ..frame import FeatureFrame
from .base import Detector, Verdict


class Availability(Detector):
    stage = "s4"
    name = "availability"
    HB_PERSIST_TICKS = 3  # ~300 ms at 10 Hz; see check() below
    _hb_streak = 0

    def __init__(self, cfg: dict) -> None:
        super().__init__(cfg)
        self._born = time.monotonic()

    def check(self, frame: FeatureFrame) -> Verdict:
        th = self.th
        severities: dict[str, float] = {}

        if frame.heartbeat_frozen:
            severities["heartbeat_frozen"] = 1.0

        # PLC unreachable: the poller keeps serving its last good reading and only ages it, so without this check a PLC
        # that has rebooted, crashed or dropped off the network leaves every stage reading OK on frozen data (found
        # 2026-10-13 after a Pi reboot; the recordings of 18-19 Sep also contain such stretches). The age is wall-clock
        # time, and the detector must have been alive for as long as the limit, so the first moments after start-up
        # (nothing read yet) are not an alert.
        limit = th.get("plc_unreachable_after_s", 0)
        age = frame.coil0_cmd_age
        if limit > 0 and age is not None and age > limit and (time.monotonic() - self._born) > limit:
            severities["plc_unreachable"] = 1.0

        # heartbeat_rate is measured per tick from poller.py's own poll timing,
        # which jitters. A single out-of-band tick is noise (it fired on lone
        # ticks in live runs), so require the rate to stay out of band for
        # several consecutive ticks before alerting. heartbeat_frozen stays
        # immediate -- a hung PLC is never noise.
        hb_out = None
        if frame.heartbeat_rate is not None:
            lo, hi = th["heartbeat_rate_min_per_s"], th["heartbeat_rate_max_per_s"]
            if frame.heartbeat_rate < lo:
                hb_out = ("heartbeat_rate_low", (lo - frame.heartbeat_rate) / lo)
            elif frame.heartbeat_rate > hi:
                hb_out = ("heartbeat_rate_high", (frame.heartbeat_rate - hi) / hi)
        self._hb_streak = (self._hb_streak + 1) if hb_out else 0
        if hb_out and self._hb_streak >= self.HB_PERSIST_TICKS:
            severities[hb_out[0]] = hb_out[1]

        self._over(severities, "poll_flood", frame.poll_rate, th["poll_rate_max_per_s"])
        self._over(severities, "write_flood", frame.write_rate, th["write_rate_max_per_s"])
        self._over(severities, "connection_flood", frame.tcp_conns, th["tcp_conns_max"])
        self._over(severities, "syn_flood", frame.tcp_syn_rate, th["tcp_syn_rate_max_per_s"])

        if not severities:
            return Verdict.ok(self.stage)

        worst_type, worst_severity = max(severities.items(), key=lambda kv: kv[1])
        confidence = min(1.0, worst_severity)
        return Verdict.alert(
            self.stage,
            alert_type=worst_type,
            confidence=confidence,
            heartbeat_rate=frame.heartbeat_rate,
            heartbeat_frozen=frame.heartbeat_frozen,
            plc_data_age_s=None if frame.coil0_cmd_age in (None, float("inf")) else round(frame.coil0_cmd_age, 1),
            poll_rate=frame.poll_rate,
            write_rate=frame.write_rate,
            tcp_conns=frame.tcp_conns,
            tcp_syn_rate=frame.tcp_syn_rate,
        )

    @staticmethod
    def _over(severities: dict[str, float], name: str, value: float, limit: float) -> None:
        if limit > 0 and value > limit:
            severities[name] = (value - limit) / limit
