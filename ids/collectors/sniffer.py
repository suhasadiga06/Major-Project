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
* This target's Modbus map (see plc-config/README.md) is coil `plc.coil_ssr`,
  and six holding registers: `plc.hr_heartbeat` plus the five FDIA-mirror
  registers (`hr_voltage`/`hr_current`/`hr_rpm`/`hr_temp`/`hr_power`, see
  ids/bridge.py) -- laid out contiguously so a coil/register READ is valid
  if its whole [addr, addr+count) range falls inside that span (this is what
  lets poller.py's one block read across all six registers pass, alongside
  a narrower single-register read). A coil/register WRITE must target
  `coil_ssr` (coil writes) or one of the five mirror registers (register
  writes) specifically -- `hr_heartbeat` itself is never a legitimate write
  target, since only the PLC's own scan increments it; an external write to
  it is `bad_addr_pkts` even though the address is "real." Function code 2
  (read discrete inputs) has no valid target on this map at all and is
  always `bad_addr_pkts`.
* READS (FC 1/2/3/4) are allowed from any source -- `network.allowlist` is
  documented (in config.yaml) as gating WRITES only.
* WRITES (FC 5/6/15/16) are only allowed from a source IP in
  `network.allowlist`; anything else is `unknown_src_pkts`.
* Any function code outside {1,2,3,4,5,6,15,16} is `bad_fc_pkts` -- this
  target never uses another one, so we don't attempt to parse further.
* A segment too short for an MBAP header + function code, with a non-zero
  protocol ID, or whose length field doesn't match the payload, is
  `malformed_pkts` -- a structural failure, distinct from a well-formed but
  disallowed request.
* An otherwise-valid poll/write whose exact (src IP, MBAP transaction ID,
  payload bytes) was already seen from the same source within
  `network.replay_window_s` is `duplicate_pkts` instead of `poll`/`write` --
  Stage 5's replay signature (a captured, valid-looking command resent
  verbatim). Checked only on requests that already passed every other
  policy check, since a captured-and-replayed frame is by definition a
  well-formed one.

Needs Npcap installed (in WinPcap-compatible mode) on the machine this runs
on -- without it, scapy raises "winpcap is not installed" the moment
sniffing actually starts. An earlier dev machine hit exactly that failure
(`get_if_list()` returned interfaces fine, but `sniff()`/`AsyncSniffer`
raised "winpcap is not installed").

VERIFIED 2026-09-17 on the real IDS laptop (interface "Ethernet",
172.16.22.102): AsyncSniffer captures real Modbus/TCP traffic to the PLC
with no exception, and SnifferCollector correctly classified a live mix of
a legit poll, a legit allowlisted write, and two policy-violating requests
(FC2 read_discrete_inputs and an out-of-range holding-register read, both
counted as bad_addr_pkts) -- confirmed all the way through NetworkPolicy
returning the expected alert verdict.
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
_WRITE_FCS = {5, 6, 15, 16}
_COIL_FCS = {1, 5, 15}
_REGISTER_FCS = {3, 4, 6, 16}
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
        # FDIA-mirror registers (ids/bridge.py, plc-config/README.md) --
        # legitimate WRITE targets, unlike hr_heartbeat (PLC-owned, never
        # externally written). All are legitimate READ targets, hr_heartbeat
        # included, since poller.py reads the whole contiguous block.
        self.mirror_regs = {
            int(plc["hr_voltage"]), int(plc["hr_current"]), int(plc["hr_rpm"]),
            int(plc["hr_temp"]), int(plc["hr_power"]),
        }
        all_regs = self.mirror_regs | {self.hr_heartbeat}
        self.reg_read_span = (min(all_regs), max(all_regs))
        self.publish_hz = float(cfg["frame"]["rate_hz"])
        self.replay_window_s = float(net.get("replay_window_s", 60.0))

        self._lock = threading.Lock()
        self._events: deque[tuple[float, str]] = deque()  # (ts, category)
        self._conns: dict[tuple, float] = {}  # 4-tuple -> last-seen ts
        self._sniffer: AsyncSniffer | None = None

        # Replay/duplicate cache -- (src, txn_id) -> (payload, ts). Only ever
        # touched from _on_packet's thread (scapy's capture thread), so it
        # needs no lock, unlike _events/_conns which the aggregator thread
        # also reads.
        # Keyed by (src, src_port, txn_id): txn IDs are only unique per TCP
        # connection, and several legitimate clients on one host (poller,
        # bridge, HMI) each count from 1 on their own connection.
        self._seen_pdus: dict[tuple[str, int, int], tuple[bytes, float]] = {}
        # TCP segments already counted, so a retransmit or a doubled capture
        # (same seq) isn't mistaken for a replay (a real replay is a NEW segment).
        self._seen_segs: dict[tuple[str, int, int], float] = {}
        # Cross-connection replays: an attacker resending one captured request
        # over FRESH connections (attack/replay.py does exactly this) never
        # repeats (src, sport, txn), so the per-connection key above misses it.
        # Legit clients on one host also collide on (src, txn, payload) across
        # their own long-lived connections, so a cross-connection match only
        # counts when it is the FIRST request on a connection whose SYN we saw
        # (legit pymodbus clients open with txn 1, which is excluded).
        self._seen_xconn: dict[tuple[str, int, bytes], tuple[int, float]] = {}
        self._conn_reqs: dict[tuple[str, int], int] = {}
        self._last_prune_ts = 0.0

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
                if ip.dst == self.plc_ip and tcp.dport == self.plc_port:
                    self._conn_reqs[(ip.src, tcp.sport)] = 0
                    if len(self._conn_reqs) > 5000:  # bound memory: drop oldest half
                        for k in list(self._conn_reqs)[:2500]:
                            del self._conn_reqs[k]
            self._conns[(ip.src, tcp.sport, ip.dst, tcp.dport)] = now

        if Raw in pkt and ip.dst == self.plc_ip and tcp.dport == self.plc_port:
            if self._is_retransmit(ip.src, tcp.sport, tcp.seq, now):
                return
            with self._lock:
                n = self._conn_reqs.get((ip.src, tcp.sport))
                if n is not None:
                    self._conn_reqs[(ip.src, tcp.sport)] = n + 1
            fresh_first = n == 0
            cat = self._classify_request(ip.src, bytes(pkt[Raw].load), tcp.sport, fresh_first)
            if cat:
                with self._lock:
                    self._events.append((now, cat))

    def _is_retransmit(self, src: str, sport: int, seq: int, now: float) -> bool:
        key = (src, sport, seq)
        with self._lock:
            if key in self._seen_segs:
                return True
            self._seen_segs[key] = now
            if len(self._seen_segs) > 5000:
                cutoff = now - 10.0
                for k in [k for k, ts in self._seen_segs.items() if ts < cutoff]:
                    del self._seen_segs[k]
        return False

    def _classify_request(self, src: str, payload: bytes, sport: int = 0, fresh_first: bool = False) -> str | None:
        if len(payload) < 8:
            return "malformed"
        txn, proto_id, length, _unit = struct.unpack(">HHHB", payload[:7])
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

        if fc == 2:
            valid = False  # read discrete inputs -- no valid target on this map at all
        elif fc in _COIL_FCS:
            valid = addr == self.coil_ssr
        elif fc in _WRITE_FCS:  # register write (FC6/16) -- mirror registers only, never heartbeat
            valid = addr in self.mirror_regs
        else:  # FC3/4 register read -- whole [addr, addr+count) must fall inside the known register span
            if len(payload) < 12:
                return "malformed"  # FC3/4 carry a 2-byte count after the address
            (count,) = struct.unpack(">H", payload[10:12])
            lo, hi = self.reg_read_span
            valid = count > 0 and addr >= lo and addr + count - 1 <= hi

        if not valid:
            return "bad_addr"

        if self._is_replay(src, sport, txn, payload, fresh_first):
            return "duplicate"

        return "write" if fc in _WRITE_FCS else "poll"

    def _is_replay(self, src: str, sport: int, txn: int, payload: bytes, fresh_first: bool = False) -> bool:
        """True if this exact (src, txn_id, payload) was already seen within
        replay_window_s -- a captured request resent verbatim."""
        now = time.time()
        key = (src, sport, txn)
        prev = self._seen_pdus.get(key)
        self._seen_pdus[key] = (payload, now)

        if now - self._last_prune_ts > self.replay_window_s:
            cutoff = now - self.replay_window_s
            for k, (_, ts) in list(self._seen_pdus.items()):
                if ts < cutoff:
                    del self._seen_pdus[k]
            self._last_prune_ts = now

        xkey = (src, txn, payload)
        xprev = self._seen_xconn.get(xkey)
        self._seen_xconn[xkey] = (sport, now)
        if len(self._seen_xconn) > 5000:
            cutoff = now - self.replay_window_s
            for k in [k for k, (_, ts) in self._seen_xconn.items() if ts < cutoff]:
                del self._seen_xconn[k]

        if prev is not None:
            prev_payload, prev_ts = prev
            if (now - prev_ts) <= self.replay_window_s and prev_payload == payload:
                return True
        if fresh_first and txn != 1 and xprev is not None:
            prev_sport, prev_ts = xprev
            return prev_sport != sport and (now - prev_ts) <= self.replay_window_s
        return False

    # ---- aggregation: runs on this collector's own _run() thread ---------
    def _publish_window(self) -> None:
        now = time.time()
        cutoff = now - _WINDOW_S
        with self._lock:
            while self._events and self._events[0][0] < cutoff:
                self._events.popleft()
            counts = dict.fromkeys(
                ("pkt", "syn", "poll", "write", "unknown_src", "bad_addr", "bad_fc",
                 "malformed", "duplicate"), 0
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
            duplicate_pkts=counts["duplicate"],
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
