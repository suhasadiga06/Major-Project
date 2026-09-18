"""FeatureFrame -- the one record type every detection stage consumes.

The pipeline assembles one FeatureFrame per tick (default 10 Hz). Fast signals
(RPM, coil state, packet-window stats) are current; slow signals (temp ~0.5 Hz,
PZEM ~1 Hz) carry an `*_age` field so a stage can discount a stale value.

`None` means "never observed yet" (e.g. PZEM absent) -- stages must treat a
missing signal as "cannot evaluate", not as zero.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class FeatureFrame:
    ts: float  # epoch seconds, frame-assembly time

    # --- commanded state (from the network) ---
    coil0_cmd: Optional[bool] = None          # last observed commanded SSR state
    coil0_cmd_age: float = float("inf")       # seconds since that observation
    coil0_edge: Optional[str] = None          # "off_to_on" | "on_to_off" this frame
    time_since_edge: float = float("inf")

    # --- heartbeat / liveness ---
    heartbeat: Optional[int] = None
    heartbeat_rate: Optional[float] = None    # increments per second
    heartbeat_frozen: bool = False

    # --- independent sensors: shaft speed (primary) ---
    rpm: Optional[float] = None
    rpm_age: float = float("inf")
    rpm_rate: Optional[float] = None          # d(rpm)/dt, rpm per second

    # --- independent sensors: temperature (slow corroborating) ---
    temp_c: Optional[float] = None
    humidity: Optional[float] = None
    temp_age: float = float("inf")
    temp_rate: Optional[float] = None         # deg C per second

    # --- independent sensors: electrical (Arduino hub: ZMPT101B + ACS712) ---
    # power_w/pf are not measured by the Arduino sketch (no true power-factor
    # calc) and stay None unless a collector adds a V*I apparent-power estimate.
    current_a: Optional[float] = None
    voltage_v: Optional[float] = None
    power_w: Optional[float] = None
    pf: Optional[float] = None
    pzem_age: float = float("inf")  # name kept for schema stability; PZEM itself is abandoned

    # --- Stage 6c/6e: PLC-reported copy of the same signals (FDIA target) ---
    # These are NOT ground truth -- they're what ids/bridge.py mirrored onto
    # the PLC's Modbus holding registers, read back over the network the same
    # way an attacker would reach them. Compare against the *_a/_v/_c fields
    # above (the real, direct-serial readings) for Stage 6e; compare against
    # each other for Stage 6c. See plc-config/README.md's "FDIA target".
    plc_voltage_v: Optional[float] = None
    plc_current_a: Optional[float] = None
    plc_rpm: Optional[float] = None
    plc_temp_c: Optional[float] = None
    plc_power_w: Optional[float] = None       # apparent power (V*I), no PF measured
    plc_mirror_age: float = float("inf")

    # --- network / protocol window stats (rolling ~1 s) ---
    pkt_rate: float = 0.0                     # all Modbus/TCP packets per second
    poll_rate: float = 0.0                    # read requests per second from the master
    write_rate: float = 0.0                   # writes to coil 0 per second
    unknown_src_pkts: int = 0                 # packets from a non-allowlisted source in window
    bad_fc_pkts: int = 0                      # disallowed function codes in window
    bad_addr_pkts: int = 0                    # out-of-range coil/register refs in window
    malformed_pkts: int = 0                   # unparseable / illegal-value PDUs in window
    duplicate_pkts: int = 0                   # exact (src, txn_id, payload) reseen within the replay window
    tcp_syn_rate: float = 0.0
    tcp_conns: int = 0

    # --- labelling (filled by the store from the active attack run, if any) ---
    attack_run_id: Optional[int] = None
    label: str = "normal"                     # "normal" or the attack_type

    def to_row(self) -> dict:
        return asdict(self)

    @classmethod
    def field_names(cls) -> list[str]:
        return [f.name for f in dataclasses.fields(cls)]
