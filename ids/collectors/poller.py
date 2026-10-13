"""Active Modbus TCP poller -- coil 0 (SSR_Control) + the heartbeat register.

This is the IDS's own legitimate client. It has no visibility into anyone
else's traffic to the PLC (that is sniffer.py's job) -- it only reports what
the PLC currently says, at frame.rate_hz. Stage 1 (network policy) cannot be
built on this collector alone; it needs the passive sniffer.

Publishes raw coil0_cmd only -- NOT coil0_edge/time_since_edge. Those used to
be computed here, but this collector's own polling loop and the pipeline's
frame-assembly loop run at the same rate on two independent, unsynchronized
timers: a "just happened" edge published on one of this collector's internal
ticks can be silently overwritten by a later tick before the assembler's
snapshot() call ever sees it (confirmed in a real recording -- 3 of 4 actual
coil transitions never appeared as a coil0_edge in the frame stream). Edge
detection now happens in Pipeline._assemble() instead, comparing consecutive
ASSEMBLED frames' coil0_cmd -- since that runs on a single deterministic
clock with no second independent loop to race against, a transition can
never be dropped, only detected up to one tick (~1/frame.rate_hz) later than
it truly happened on the wire.
"""
from __future__ import annotations

import logging
import time

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusIOException

from .base import Collector

log = logging.getLogger("collector.poller")

HEARTBEAT_WRAP = 30000  # HR0 wraps 0..30000 -- see plc-config/README.md


class PollerCollector(Collector):
    name = "poller"

    def __init__(self, cfg: dict) -> None:
        super().__init__()
        plc = cfg["plc"]
        self.ip = plc["ip"]
        self.port = plc["port"]
        self.device_id = plc["unit_id"]
        self.coil_ssr = plc["coil_ssr"]
        self.hr_heartbeat = plc["hr_heartbeat"]
        self.poll_hz = float(cfg["frame"]["rate_hz"])
        self.frozen_after_s = float(cfg["thresholds"]["heartbeat_frozen_after_s"])

        # FDIA-mirror registers (Stage 6c/6e, see ids/bridge.py + plc-config/
        # README.md's "FDIA target"). Read as one block spanning every
        # configured address (heartbeat + the five mirror registers), since
        # they're laid out contiguously (%QW0-%QW5) -- one Modbus round trip
        # instead of six.
        self._mirror_regs = {
            "hr_heartbeat": self.hr_heartbeat,
            "hr_voltage": plc["hr_voltage"],
            "hr_current": plc["hr_current"],
            "hr_rpm": plc["hr_rpm"],
            "hr_temp": plc["hr_temp"],
            "hr_power": plc["hr_power"],
        }
        self._block_base = min(self._mirror_regs.values())
        self._block_count = max(self._mirror_regs.values()) - self._block_base + 1

        # reconnect_delay=0 turns OFF pymodbus's own background reconnect, whose back-off doubles up to 300 s: after a
        # PLC outage of about a minute (a Pi reboot) it stopped retrying for minutes and the poller never recovered
        # (reproduced 2026-10-13: a 25 s outage recovered, a 90 s outage did not within 120 s). We reconnect ourselves,
        # once per poll, in _poll_once().
        self._client = ModbusTcpClient(self.ip, port=self.port, timeout=3, reconnect_delay=0)
        self._link_ok: bool | None = None
        self._prev_hb: int | None = None
        self._prev_hb_ts: float | None = None
        self._last_hb_change_ts: float | None = None
        self._prev_mirror_available: bool | None = None

    @staticmethod
    def _to_signed(value: int) -> int:
        return value - 65536 if value > 32767 else value

    # snapshot()'s generic f"{name}_age" (poller_age) doesn't match the
    # frame's field name -- rename it to what FeatureFrame actually expects.
    def snapshot(self) -> dict:
        snap = super().snapshot()
        age = snap.pop("poller_age", float("inf"))
        snap["coil0_cmd_age"] = age
        snap["plc_mirror_age"] = age
        return snap

    def _run(self) -> None:
        period = 1.0 / self.poll_hz
        while not self._stop.is_set():
            try:
                self._poll_once()
            except Exception as exc:  # noqa: BLE001 -- any link failure: drop the socket so the next poll reconnects
                self._link_failed(exc)
            self._stop.wait(period)

    def _link_failed(self, err) -> None:
        if self._link_ok is not False:           # log the transition, not every poll
            log.warning("PLC link lost (%s); closing the socket and reconnecting on every poll", err)
        self._link_ok = False
        self._client.close()

    def _link_up(self) -> None:
        if self._link_ok is False:
            log.info("PLC link restored")
        self._link_ok = True

    def _poll_once(self) -> None:
        if not self._client.connected and not self._client.connect():
            self._link_failed(f"cannot connect to {self.ip}:{self.port}")
            return  # snapshot() keeps the last good reading, aging it (Stage 4 alerts plc_unreachable once it is stale)

        coil = self._client.read_coils(self.coil_ssr, count=1, device_id=self.device_id)

        # Try the full FDIA-mirror block first; fall back to heartbeat alone
        # if it errors, e.g. "Illegal Data Address" because
        # plc-config/scada_target.st's new registers (%QW1-%QW5) haven't
        # been deployed to the Pi yet. Without this fallback, a Pi still
        # running the old program would silently break coil0_cmd/heartbeat
        # too -- everything already working, not just the new FDIA fields.
        regs = self._client.read_holding_registers(
            self._block_base, count=self._block_count, device_id=self.device_id
        )
        for resp in (coil, regs):                # a timeout/IO failure is a dead link, not "mirror registers unavailable"
            if isinstance(resp, ModbusIOException):
                self._link_failed(resp)
                return
        mirror_available = not regs.isError()
        # Logged only on a True<->False transition (not every tick at
        # poll_hz) -- this used to be silent (log.debug, invisible at the
        # default INFO level), which made "plc_* stuck at --" look like it
        # had no cause. Most likely reasons for False: scada_target.st's
        # mirror registers (%QW1-%QW5) genuinely aren't available on the Pi
        # right now (e.g. after a reboot/reflash -- see plc-config/README.md
        # "FDIA target"), or ids/bridge.py hasn't written them yet since its
        # own startup (first write initializes them as generic memory).
        if mirror_available != self._prev_mirror_available:
            if mirror_available:
                log.info("FDIA-mirror register block now readable (regs %s-%s)",
                          self._block_base, self._block_base + self._block_count - 1)
            else:
                log.warning(
                    "FDIA-mirror register block unreadable (regs %s-%s): %s -- "
                    "falling back to heartbeat-only; plc_* fields will stay None",
                    self._block_base, self._block_base + self._block_count - 1, regs,
                )
            self._prev_mirror_available = mirror_available
        if not mirror_available:
            regs = self._client.read_holding_registers(
                self.hr_heartbeat, count=1, device_id=self.device_id
            )

        if coil.isError() or regs.isError():
            log.debug("Modbus read error: coil=%s registers=%s", coil, regs)
            return

        self._link_up()
        now = time.time()
        coil0_cmd = bool(coil.bits[0])

        def reg(name: str) -> int:
            offset = 0 if not mirror_available else self._mirror_regs[name] - self._block_base
            return regs.registers[offset]

        heartbeat = reg("hr_heartbeat")
        # FDIA-mirror registers: whatever the PLC currently reports, which is
        # ids/bridge.py's last write UNLESS an attacker (or a wiring/scaling
        # bug) has since corrupted it -- compared against ground truth in
        # Stage 6e, never treated as ground truth itself. None (not zero)
        # until scada_target.st's new registers are actually on the Pi.
        if mirror_available:
            plc_voltage_v = self._to_signed(reg("hr_voltage")) / 10.0
            plc_current_a = self._to_signed(reg("hr_current")) / 100.0
            plc_rpm = float(self._to_signed(reg("hr_rpm")))
            plc_temp_c = self._to_signed(reg("hr_temp")) / 10.0
            plc_power_w = self._to_signed(reg("hr_power")) / 10.0
        else:
            plc_voltage_v = plc_current_a = plc_rpm = plc_temp_c = plc_power_w = None

        heartbeat_rate = None
        if self._prev_hb is not None and self._prev_hb_ts is not None:
            dt = now - self._prev_hb_ts
            if dt > 0:
                delta = heartbeat - self._prev_hb
                if delta < 0:  # wrapped HEARTBEAT_WRAP -> 0
                    delta += HEARTBEAT_WRAP
                heartbeat_rate = delta / dt

        if heartbeat != self._prev_hb:
            self._last_hb_change_ts = now
        self._prev_hb = heartbeat
        self._prev_hb_ts = now

        heartbeat_frozen = (
            self._last_hb_change_ts is not None
            and (now - self._last_hb_change_ts) >= self.frozen_after_s
        )

        self._publish(
            coil0_cmd=coil0_cmd,
            heartbeat=heartbeat,
            heartbeat_rate=heartbeat_rate,
            heartbeat_frozen=heartbeat_frozen,
            plc_voltage_v=plc_voltage_v,
            plc_current_a=plc_current_a,
            plc_rpm=plc_rpm,
            plc_temp_c=plc_temp_c,
            plc_power_w=plc_power_w,
        )

    def stop(self) -> None:
        super().stop()
        self._client.close()
