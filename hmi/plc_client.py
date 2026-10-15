"""Thin Modbus TCP wrapper the HMI uses to read/write the PLC.

Reads connection details from ids/config.yaml (single source of truth shared
with the IDS and attack scripts) so the HMI never hardcodes the PLC address.

With `hmi.via_gateway` (the default) it dials the Security Gateway on the IDS
laptop (`network.ids_host:gateway.listen_port`) instead of the PLC itself, so
the HMI works the same whether it runs on the IDS laptop or a separate one,
and its writes are subject to Rule A/C/L like every other client's.
"""
from __future__ import annotations

import pathlib
import sys
import threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from ids.config import load as load_config  # noqa: E402
from pymodbus.client import ModbusTcpClient  # noqa: E402


def _to_signed(value: int) -> int:
    """Same decode as ids/collectors/poller.py -- kept identical so the HMI's
    gauges and the IDS's own PLC-mirror reading never silently disagree."""
    return value - 65536 if value > 32767 else value


def plc_target(cfg: dict) -> tuple[str, int]:
    """(host, port) the HMI's Modbus client should dial."""
    if cfg.get("hmi", {}).get("via_gateway", True):
        return cfg["network"]["ids_host"], int(cfg["gateway"]["listen_port"])
    return cfg["plc"]["ip"], int(cfg["plc"]["port"])


class PLCClient:
    # Same scale factors ids/bridge.py encodes with (Voltage_x10 etc.) --
    # see plc-config/README.md's "FDIA target" section.
    _SCALES = {"voltage_v": 10.0, "current_a": 100.0, "rpm": 1.0, "temp_c": 10.0, "power_w": 10.0}

    def __init__(self, config_path: str | None = None):
        full = load_config(config_path)
        cfg = full["plc"]
        self.ip, self.port = plc_target(full)
        self.device_id = cfg["unit_id"]
        self.coil_ssr = cfg["coil_ssr"]
        self.hr_heartbeat = cfg["hr_heartbeat"]
        self.hr_voltage = cfg["hr_voltage"]
        self.hr_current = cfg["hr_current"]
        self.hr_rpm = cfg["hr_rpm"]
        self.hr_temp = cfg["hr_temp"]
        self.hr_power = cfg["hr_power"]
        # reconnect_delay=0: pymodbus's own reconnect back-off grows to 300 s and never recovered after a Pi reboot
        self._client = ModbusTcpClient(self.ip, port=self.port, timeout=3, reconnect_delay=0)
        self._lock = threading.Lock()

    def _ensure_connected(self) -> bool:
        return self._client.connected or self._client.connect()

    def _read_sensors(self) -> dict:
        """Reads the 5 FDIA-mirror registers (ids/bridge.py's contiguous
        %QW1-%QW5 block). Best-effort: a read error here just means no
        gauge data, not a connection failure -- the coil/heartbeat read is
        what decides `connected`."""
        base = min(self.hr_voltage, self.hr_current, self.hr_rpm, self.hr_temp, self.hr_power)
        result = self._client.read_holding_registers(base, count=5, device_id=self.device_id)
        if result.isError():
            return {"voltage_v": None, "current_a": None, "rpm": None, "temp_c": None, "power_w": None}

        def reg(addr: int) -> int:
            return result.registers[addr - base]

        return {
            "voltage_v": _to_signed(reg(self.hr_voltage)) / self._SCALES["voltage_v"],
            "current_a": _to_signed(reg(self.hr_current)) / self._SCALES["current_a"],
            "rpm": float(_to_signed(reg(self.hr_rpm))),
            "temp_c": _to_signed(reg(self.hr_temp)) / self._SCALES["temp_c"],
            "power_w": _to_signed(reg(self.hr_power)) / self._SCALES["power_w"],
        }

    def status(self) -> dict:
        try:
            return self._status()
        except Exception:  # noqa: BLE001 -- a dead link must show as "not connected", not an HTTP 500
            self._client.close()
            return {"connected": False, "running": None, "heartbeat": None,
                    "voltage_v": None, "current_a": None, "rpm": None, "temp_c": None, "power_w": None}

    def _status(self) -> dict:
        with self._lock:
            empty_sensors = {"voltage_v": None, "current_a": None, "rpm": None, "temp_c": None, "power_w": None}
            if not self._ensure_connected():
                return {"connected": False, "running": None, "heartbeat": None, **empty_sensors}

            coil = self._client.read_coils(
                self.coil_ssr, count=1, device_id=self.device_id
            )
            hb = self._client.read_holding_registers(
                self.hr_heartbeat, count=1, device_id=self.device_id
            )
            if coil.isError() or hb.isError():
                return {"connected": False, "running": None, "heartbeat": None, **empty_sensors}

            return {
                "connected": True,
                "running": bool(coil.bits[0]),
                "heartbeat": hb.registers[0],
                **self._read_sensors(),
            }

    def set_motor(self, on: bool) -> bool:
        try:
            with self._lock:
                if not self._ensure_connected():
                    return False
                result = self._client.write_coil(
                    self.coil_ssr, on, device_id=self.device_id
                )
                return not result.isError()
        except Exception:  # noqa: BLE001
            self._client.close()
            return False

    def close(self) -> None:
        self._client.close()


class MockPLCClient:
    """Drop-in stand-in for PLCClient — no PLC needed, for UI dev/demo."""

    def __init__(self, config_path: str | None = None):
        self._running = False
        self._heartbeat = 0

    def status(self) -> dict:
        self._heartbeat = (self._heartbeat + 1) % 30000
        if self._running:
            sensors = {"voltage_v": 226.5, "current_a": 1.21, "rpm": 16500.0, "temp_c": 34.1, "power_w": 274.0}
        else:
            sensors = {"voltage_v": 226.0, "current_a": 0.08, "rpm": 0.0, "temp_c": 28.4, "power_w": 0.4}
        return {
            "connected": True,
            "running": self._running,
            "heartbeat": self._heartbeat,
            **sensors,
        }

    def set_motor(self, on: bool) -> bool:
        self._running = on
        return True

    def close(self) -> None:
        pass
