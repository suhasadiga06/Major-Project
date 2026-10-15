"""FDIA bridge -- mirrors real Arduino-hub sensor readings onto the PLC's
Modbus holding registers, so the PLC "reports" them like any other SCADA
point. See docs/detection-design.md Section 5 ("The FDIA target") and
plc-config/README.md's "FDIA target" section for why this exists: the real
sensors are on the IDS laptop's private serial lines, unreachable by a
network attacker, so on their own they give FDIA nothing to attack. This
bridge is what gives an attacker a copy worth corrupting, and Stage 6e is
what catches the corruption by comparing this mirrored copy against the
untouched ground-truth reading taken before the bridge ever runs.

This is a background writer, not a Collector (collectors bring data INTO the
pipeline; this pushes data OUT to the PLC) -- reads the SAME ArduinoCollector
instance ids/run.py already built for the pipeline, at its own independent
rate, and Modbus-writes scaled values to the registers plc-config/README.md
documents. Uses fixed-point INT registers (OpenPLC has no float registers
here) -- see scada_target.st's comment for the exact scale factors.

Started from ids/run.py's main() alongside the pipeline. Doesn't actually
need plc-config/scada_target.st's new registers formally deployed to work --
confirmed 2026-09-17 that OpenPLC's Modbus server accepts read/write on
%QW1-%QW5 as generic memory even before any ST program declares them (a
write persists and reads back correctly regardless). Deploying that file is
still worth doing for documentation/UI correctness, just not a functional
blocker.
"""
from __future__ import annotations

import logging
import threading
import time

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusIOException

from .collectors.arduino import ArduinoCollector

log = logging.getLogger("bridge.fdia")

_WRITE_HZ = 2.0  # sensor data itself is only ~5/s combined from the Arduino; no need to write faster


class FDIABridge:
    def __init__(self, cfg: dict, arduino: ArduinoCollector) -> None:
        plc = cfg["plc"]
        self.ip = plc["ip"]
        self.port = plc["port"]
        self.device_id = plc["unit_id"]
        self.hr_voltage = plc["hr_voltage"]
        self.hr_current = plc["hr_current"]
        self.hr_rpm = plc["hr_rpm"]
        self.hr_temp = plc["hr_temp"]
        self.hr_power = plc["hr_power"]

        self._arduino = arduino
        # reconnect_delay=0: pymodbus's own reconnect back-off grows to 300 s and never recovered after a Pi reboot
        self._client = ModbusTcpClient(self.ip, port=self.port, timeout=3, reconnect_delay=0)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._prev_write_ok: bool | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run_guarded, name="bridge.fdia", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        self._client.close()

    def _run_guarded(self) -> None:
        period = 1.0 / _WRITE_HZ
        while not self._stop.is_set():
            try:
                self._write_once()
            except Exception:  # noqa: BLE001 -- a bridge glitch must not kill the pipeline
                log.exception("bridge write failed; retrying next cycle")
                self._client.close()   # drop a dead socket so the next cycle reconnects
            self._stop.wait(period)

    def _write_once(self) -> None:
        reading = self._arduino.status()["values"]
        voltage = reading.get("voltage_v")
        current = reading.get("current_a")
        rpm = reading.get("rpm")
        temp = reading.get("temp_c")
        # All four come off one combined Arduino serial line, so in practice
        # they're present together within a couple seconds of startup; wait
        # for a fully valid reading rather than writing a fabricated 0 for a
        # signal that just hasn't arrived yet.
        if None in (voltage, current, rpm, temp):
            return

        if not self._client.connected and not self._client.connect():
            log.debug("PLC unreachable at %s:%s", self.ip, self.port)
            return

        power = voltage * current  # apparent power -- no PF measured, see frame.py

        def to_reg(value: float, scale: float) -> int:
            # INT holding register: 16-bit signed, clamp rather than wrap on overflow
            return max(-32768, min(32767, round(value * scale)))

        # The five mirror registers are contiguous (%QW1-%QW5) -- one
        # write_registers (FC16) call instead of five separate write_register
        # (FC6) calls. Keeps this bridge's own baseline write rate low
        # (1 packet/cycle instead of 5) so it doesn't need a Stage 4
        # write_rate_max_per_s ceiling loose enough to also miss a real
        # write-flood attack.
        base = min(self.hr_voltage, self.hr_current, self.hr_rpm, self.hr_temp, self.hr_power)
        values = [0] * 5
        values[self.hr_voltage - base] = to_reg(voltage, 10)
        values[self.hr_current - base] = to_reg(current, 100)
        values[self.hr_rpm - base] = to_reg(rpm, 1)
        values[self.hr_temp - base] = to_reg(temp, 10)
        values[self.hr_power - base] = to_reg(power, 10)

        result = self._client.write_registers(base, values, device_id=self.device_id)
        write_ok = not result.isError()
        if isinstance(result, ModbusIOException):
            self._client.close()
        # Transition-only logging, same reasoning as poller.py's mirror-read
        # log -- this was log.debug (invisible at default INFO level), so a
        # persistently failing bridge write looked identical to "no error at
        # all" from the console, even though it's the other half of why
        # poller.py's mirror-register READ never succeeds either.
        if write_ok != self._prev_write_ok:
            if write_ok:
                log.info("FDIA-mirror register write succeeded (regs %s-%s)", base, base + 4)
            else:
                log.warning(
                    "FDIA-mirror register write failed at block starting %s: %s -- "
                    "PLC-reported (plc_*) values will never populate until this succeeds",
                    base, result,
                )
            self._prev_write_ok = write_ok
