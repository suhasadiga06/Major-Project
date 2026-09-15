"""Active Modbus TCP poller -- coil 0 (SSR_Control) + the heartbeat register.

This is the IDS's own legitimate client. It has no visibility into anyone
else's traffic to the PLC (that is sniffer.py's job) -- it only reports what
the PLC currently says, at frame.rate_hz. Stage 1 (network policy) cannot be
built on this collector alone; it needs the passive sniffer.
"""
from __future__ import annotations

import logging
import time

from pymodbus.client import ModbusTcpClient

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

        self._client = ModbusTcpClient(self.ip, port=self.port)
        self._prev_coil: bool | None = None
        self._last_edge_ts: float | None = None
        self._prev_hb: int | None = None
        self._prev_hb_ts: float | None = None
        self._last_hb_change_ts: float | None = None

    # snapshot()'s generic f"{name}_age" (poller_age) doesn't match the
    # frame's field name -- rename it to what FeatureFrame actually expects.
    def snapshot(self) -> dict:
        snap = super().snapshot()
        snap["coil0_cmd_age"] = snap.pop("poller_age", float("inf"))
        return snap

    def _run(self) -> None:
        period = 1.0 / self.poll_hz
        while not self._stop.is_set():
            self._poll_once()
            self._stop.wait(period)

    def _poll_once(self) -> None:
        if not self._client.connected and not self._client.connect():
            log.debug("PLC unreachable at %s:%s", self.ip, self.port)
            return  # snapshot() keeps the last good reading, aging it

        coil = self._client.read_coils(self.coil_ssr, count=1, device_id=self.device_id)
        hb = self._client.read_holding_registers(
            self.hr_heartbeat, count=1, device_id=self.device_id
        )
        if coil.isError() or hb.isError():
            log.debug("Modbus read error: coil=%s heartbeat=%s", coil, hb)
            return

        now = time.time()
        coil0_cmd = bool(coil.bits[0])
        heartbeat = hb.registers[0]

        edge = None
        if self._prev_coil is not None and coil0_cmd != self._prev_coil:
            edge = "off_to_on" if coil0_cmd else "on_to_off"
            self._last_edge_ts = now
        self._prev_coil = coil0_cmd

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
            coil0_edge=edge,
            time_since_edge=(now - self._last_edge_ts) if self._last_edge_ts else float("inf"),
            heartbeat=heartbeat,
            heartbeat_rate=heartbeat_rate,
            heartbeat_frozen=heartbeat_frozen,
        )

    def stop(self) -> None:
        super().stop()
        self._client.close()
