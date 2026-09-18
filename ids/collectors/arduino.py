"""Arduino sensor-hub collector -- one combined Serial line per tick.

Parses the sketch's own output format (see plc-config's sibling hardware
docs / CLAUDE.md "Arduino Uno sensor hub"):

    [t=12345ms] Voltage: 226.84 V | Current: 1.23 A | Temp: 34.5 C | RPM: 15234.5

Temp and RPM can instead read "-- (warming up)" / "-- (noise, rejected)" --
the sketch's own validity gating. Those parse to None, which is exactly
FeatureFrame's "not observed / not valid yet" meaning; a stage must not
treat that as zero.

Voltage/current come from ZMPT101B + ACS712 on this same board -- PZEM-004T
is abandoned (see CLAUDE.md), so this collector is now the only source for
current_a/voltage_v as well as rpm/temp_c. power_w and pf are not computed
here (no true power-factor measurement) and stay None.

Also computes rpm_rate/temp_rate (simple delta/dt between consecutive valid
readings) -- FeatureFrame declares both and Stage 3 (rate_of_change) checks
them, but until this collector filled them in, nothing anywhere in the
codebase ever did; Stage 3 silently skipped every single frame regardless
of what the motor was doing. Same None-means-not-observed convention as
elsewhere: only computed once two consecutive valid readings exist.
"""
from __future__ import annotations

import logging
import re
import time

import serial

from .base import Collector

log = logging.getLogger("collector.arduino")

_FIELD_RE = {
    "voltage_v": re.compile(r"Voltage:\s*(-?[\d.]+)\s*V"),
    "current_a": re.compile(r"Current:\s*(-?[\d.]+)\s*A"),
    "temp_c": re.compile(r"Temp:\s*(-?[\d.]+)\s*C"),
    "rpm": re.compile(r"RPM:\s*(-?[\d.]+)(?!\w)"),
}


def _parse_line(line: str) -> dict:
    """Extract whichever fields are present/valid on this line. Missing or
    placeholder ("--") fields come back as None, never 0.0."""
    out: dict = {}
    for field, pattern in _FIELD_RE.items():
        m = pattern.search(line)
        out[field] = float(m.group(1)) if m else None
    return out


class ArduinoCollector(Collector):
    name = "arduino"

    def __init__(self, cfg: dict) -> None:
        super().__init__()
        s = cfg["serial"]["arduino"]
        self.port = s["port"]
        self.baud = int(s["baud"])
        self._prev_rpm: float | None = None
        self._prev_rpm_ts: float | None = None
        self._prev_temp: float | None = None
        self._prev_temp_ts: float | None = None

    # one physical link -> one age, mapped onto every frame field it feeds
    def snapshot(self) -> dict:
        snap = super().snapshot()
        age = snap.pop("arduino_age", float("inf"))
        snap["rpm_age"] = age
        snap["temp_age"] = age
        snap["pzem_age"] = age
        return snap

    def _run(self) -> None:
        with serial.Serial(self.port, baudrate=self.baud, timeout=1) as ser:
            log.info("connected to %s @ %d baud", self.port, self.baud)
            while not self._stop.is_set():
                raw = ser.readline()
                if not raw:
                    continue  # read timeout, no line yet -- loop to recheck _stop
                line = raw.decode("utf-8", errors="ignore").strip()
                if "Voltage:" not in line:
                    continue  # startup banner or a torn/partial line
                reading = _parse_line(line)
                if reading["voltage_v"] is None:
                    continue  # torn line mid-write; wait for the next one

                now = time.time()
                reading["rpm_rate"] = self._delta(reading["rpm"], now, "_prev_rpm", "_prev_rpm_ts")
                reading["temp_rate"] = self._delta(reading["temp_c"], now, "_prev_temp", "_prev_temp_ts")
                self._publish(**reading)

    def _delta(self, value: float | None, now: float, val_attr: str, ts_attr: str) -> float | None:
        """d(value)/dt since the last valid reading of this same signal."""
        prev_value, prev_ts = getattr(self, val_attr), getattr(self, ts_attr)
        rate = None
        if value is not None:
            if prev_value is not None and prev_ts is not None:
                dt = now - prev_ts
                if dt > 0:
                    rate = (value - prev_value) / dt
            setattr(self, val_attr, value)
            setattr(self, ts_attr, now)
        return rate
