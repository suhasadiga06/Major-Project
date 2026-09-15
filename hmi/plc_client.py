"""Thin Modbus TCP wrapper the HMI uses to read/write the PLC.

Reads connection details from ids/config.yaml (single source of truth shared
with the IDS and attack scripts) so the HMI never hardcodes the PLC address.
"""
from __future__ import annotations

import pathlib
import sys
import threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from ids.config import load as load_config  # noqa: E402
from pymodbus.client import ModbusTcpClient  # noqa: E402


class PLCClient:
    def __init__(self, config_path: str | None = None):
        cfg = load_config(config_path)["plc"]
        self.ip = cfg["ip"]
        self.port = cfg["port"]
        self.device_id = cfg["unit_id"]
        self.coil_ssr = cfg["coil_ssr"]
        self.hr_heartbeat = cfg["hr_heartbeat"]
        self._client = ModbusTcpClient(self.ip, port=self.port)
        self._lock = threading.Lock()

    def _ensure_connected(self) -> bool:
        return self._client.connected or self._client.connect()

    def status(self) -> dict:
        with self._lock:
            if not self._ensure_connected():
                return {"connected": False, "running": None, "heartbeat": None}

            coil = self._client.read_coils(
                self.coil_ssr, count=1, device_id=self.device_id
            )
            hb = self._client.read_holding_registers(
                self.hr_heartbeat, count=1, device_id=self.device_id
            )
            if coil.isError() or hb.isError():
                return {"connected": False, "running": None, "heartbeat": None}

            return {
                "connected": True,
                "running": bool(coil.bits[0]),
                "heartbeat": hb.registers[0],
            }

    def set_motor(self, on: bool) -> bool:
        with self._lock:
            if not self._ensure_connected():
                return False
            result = self._client.write_coil(
                self.coil_ssr, on, device_id=self.device_id
            )
            return not result.isError()

    def close(self) -> None:
        self._client.close()


class MockPLCClient:
    """Drop-in stand-in for PLCClient — no PLC needed, for UI dev/demo."""

    def __init__(self, config_path: str | None = None):
        self._running = False
        self._heartbeat = 0

    def status(self) -> dict:
        self._heartbeat = (self._heartbeat + 1) % 30000
        return {
            "connected": True,
            "running": self._running,
            "heartbeat": self._heartbeat,
        }

    def set_motor(self, on: bool) -> bool:
        self._running = on
        return True

    def close(self) -> None:
        pass
