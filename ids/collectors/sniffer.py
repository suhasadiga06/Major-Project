"""Passive Modbus/TCP sniffer -- Stage 1's actual eyes on the wire.

Runs a scapy AsyncSniffer on `network.sniff_interface` with the BPF filter
`network.sniff_bpf` (default "tcp port 502"), parses the Modbus/TCP MBAP
header + PDU of every captured segment, and publishes rolling ~1s window
counts that the frame assembler pulls at each tick: pkt_rate, poll_rate,
write_rate, unknown_src_pkts, bad_fc_pkts, bad_addr_pkts, malformed_pkts,
tcp_syn_rate, tcp_conns.

Policy, read entirely from ids/config.yaml (do not hardcode addresses here):

* Only requests TO the PLC (dst == plc.ip:plc.port) are policy-checked;
  responses FROM the PLC count toward pkt_rate only.
* This target's Modbus map has exactly two valid objects (see
  plc-config/README.md): coil `plc.coil_ssr` and holding register
  `plc.hr_heartbeat`, both address 0. Every request is address-range-checked
  against whichever of those its function code addresses -- e.g. a read-
  holding-registers request for address 5 is `bad_addr_pkts` even though
  FC3 itself is allowed. Function code 2 (read discrete inputs) has no valid
  target on this map at all and is always `bad_addr_pkts`.
* READS (FC 1/2/3/4) are allowed from any source -- `network.allowlist` is
  documented (in config.yaml) as gating WRITES only.
* WRITES (FC 5/15) are only allowed from a source IP in `network.allowlist`;
  anything else is `unknown_src_pkts`.
* Any function code outside {1,2,3,4,5,15} is `bad_fc_pkts` -- this target
  never uses another one, so we don't attempt to parse further.
* A segment too short for an MBAP header + function code, with a non-zero
  protocol ID, or whose length field doesn't match the payload, is
  `malformed_pkts` -- a structural failure, distinct from a well-formed but
  disallowed request.

Needs Npcap installed (in WinPcap-compatible mode) on the machine this runs
on -- without it, scapy raises "winpcap is not installed" the moment
sniffing actually starts. Confirmed on this dev machine: `get_if_list()`
returns interfaces fine, but `sniff()`/`AsyncSniffer` fails with exactly
that error -- meaning Npcap is not actually usable here. This module is
therefore untested against a live capture; verify it on the real IDS laptop.
"""
from __future__ import annotations

import logging
import struct
import threading
import time
from collections import deque

from scapy.all import AsyncSniffer, IP, Raw, TCP

from .base import Collector

log = logging.getLogger("collector.sniffer")

_READ_FCS = {1, 2, 3, 4}
_WRITE_FCS = {5, 15}
_WINDOW_S = 1.0
_SYN, _ACK = 0x02, 0x10


class SnifferCollector(Collector):
    name = "sniffer"

    def __init__(self, cfg: dict) -> None:
        super().__init__()
        net = cfg["network"]
        plc = cfg["plc"]
        self.iface = net["sniff_interface"]
        self.bpf = net.get("sniff_bpf", "tcp port 502")
        self.allowlist = set(net.get("allowlist", []))
        self.plc_ip = plc["ip"]
        self.plc_port = int(plc["port"])
        self.coil_ssr = int(plc["coil_ssr"])
        self.hr_heartbeat = int(plc["hr_heartbeat"])
        self.publish_hz = float(cfg["frame"]["rate_hz"])

        self._lock = threading.Lock()
        self._events: deque[tuple[float, str]] = deque()  # (ts, category)
        self._conns: dict[tuple, float] = {}  # 4-tuple -> last-seen ts
        self._sniffer: AsyncSniffer | None = None

    def _run(self) -> None:
        self._sniffer = AsyncSniffer(
            iface=self.iface, filter=self.bpf, prn=self._on_packet, store=False
        )
        self._sniffer.start()
        log.info("sniffing on %r (%s)", self.iface, self.bpf)
        try:
            period = 1.0 / self.publish_hz
            while not self._stop.is_set():
                # AsyncSniffer runs its capture on its OWN thread and swallows
                # failures into .exception rather than raising them here (e.g.
                # "winpcap is not installed" on Windows without Npcap) -- left
                # unchecked, this collector would silently report zero
                # violations forever instead of erroring. Surface it so the
                # base class's retry-with-backoff actually kicks in.
                if self._sniffer.exception is not None:
                    raise self._sniffer.exception
                self._publish_window()
                self._stop.wait(period)
        finally:
            try:
                self._sniffer.stop()
            except Exception:  # noqa: BLE001 -- already handled/propagating above
                pass

    # ---- packet callback: runs on scapy's own capture thread -------------
    def _on_packet(self, pkt) -> None:
        if IP not in pkt or TCP not in pkt:
            return
        now = time.time()
        ip, tcp = pkt[IP], pkt[TCP]

        with self._lock:
            self._events.append((now, "pkt"))
            if (tcp.flags & _SYN) and not (tcp.flags & _ACK):
                self._events.append((now, "syn"))
            self._conns[(ip.src, tcp.sport, ip.dst, tcp.dport)] = now

        if Raw in pkt and ip.dst == self.plc_ip and tcp.dport == self.plc_port:
            cat = self._classify_request(ip.src, bytes(pkt[Raw].load))
            if cat:
                with self._lock:
                    self._events.append((now, cat))

    def _classify_request(self, src: str, payload: bytes) -> str | None:
        if len(payload) < 8:
            return "malformed"
        _txn, proto_id, length, _unit = struct.unpack(">HHHB", payload[:7])
        if proto_id != 0 or length != len(payload) - 6:
            return "malformed"

        fc = payload[7]
        if fc not in _READ_FCS and fc not in _WRITE_FCS:
            return "bad_fc"

        if len(payload) < 10:
            return "malformed"  # every FC we accept carries a 2-byte address next
        (addr,) = struct.unpack(">H", payload[8:10])

        if fc in _WRITE_FCS and src not in self.allowlist:
            return "unknown_src"

        expected_addr = (
            self.coil_ssr if fc in (1, 5, 15) else self.hr_heartbeat if fc in (3, 4) else None
        )
        if expected_addr is None or addr != expected_addr:
            return "bad_addr"

        return "write" if fc in _WRITE_FCS else "poll"

    # ---- aggregation: runs on this collector's own _run() thread ---------
    def _publish_window(self) -> None:
        now = time.time()
        cutoff = now - _WINDOW_S
        with self._lock:
            while self._events and self._events[0][0] < cutoff:
                self._events.popleft()
            counts = dict.fromkeys(
                ("pkt", "syn", "poll", "write", "unknown_src", "bad_addr", "bad_fc", "malformed"), 0
            )
            for _, cat in self._events:
                counts[cat] += 1
            for key in [k for k, ts in self._conns.items() if ts < cutoff]:
                del self._conns[key]
            tcp_conns = len(self._conns)

        self._publish(
            pkt_rate=counts["pkt"] / _WINDOW_S,
            poll_rate=counts["poll"] / _WINDOW_S,
            write_rate=counts["write"] / _WINDOW_S,
            unknown_src_pkts=counts["unknown_src"],
            bad_fc_pkts=counts["bad_fc"],
            bad_addr_pkts=counts["bad_addr"],
            malformed_pkts=counts["malformed"],
            tcp_syn_rate=counts["syn"] / _WINDOW_S,
            tcp_conns=tcp_conns,
        )

    def stop(self) -> None:
        super().stop()
        if self._sniffer is not None:
            try:
                self._sniffer.stop()
            except Exception:  # noqa: BLE001 -- best-effort, we're shutting down
                pass
