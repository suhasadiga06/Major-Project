"""Collectors -- one per input source. Each runs its own thread, keeps the
latest reading (plus a short history for rate/edge features), and exposes a
snapshot the frame assembler pulls at each tick.

Implemented in section B:
  arduino.py  -- pyserial, W104 RPM + DHT11 temp (CSV)
  sniffer.py  -- scapy/Npcap, passive Modbus/TCP parse
  poller.py   -- pymodbus, active poll of coil 0 + heartbeat
  pzem.py     -- pyserial Modbus-RTU, I/V/P/PF  (disabled until the module responds)
"""
from .base import Collector, Reading

__all__ = ["Collector", "Reading"]
