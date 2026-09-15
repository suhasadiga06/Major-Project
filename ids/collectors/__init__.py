"""Collectors -- one per input source. Each runs its own thread, keeps the
latest reading (plus a short history for rate/edge features), and exposes a
snapshot the frame assembler pulls at each tick.

Section B:
  poller.py   -- pymodbus, active poll of coil 0 + heartbeat. DONE.
  arduino.py  -- pyserial, single combined sensor line (ZMPT101B voltage +
                 ACS712 current + DHT11 temp + IR speed sensor RPM). DONE,
                 verified against real hardware (COM13): all four fields
                 confirmed live, stable after the sketch's ~4-5s warm-up.
                 (PZEM-004T is abandoned -- see CLAUDE.md -- so there is no
                 separate pzem.py; V/I now come from this collector.)
  sniffer.py  -- scapy/Npcap, passive Modbus/TCP parse, feeds Stage 1. DONE,
                 classifier unit-tested against synthetic packets; not yet
                 run against a live capture -- this dev machine's Npcap
                 install can't actually sniff (see the module docstring).
                 Verify on the real IDS laptop before trusting it.
"""
from .base import Collector, Reading

__all__ = ["Collector", "Reading"]
