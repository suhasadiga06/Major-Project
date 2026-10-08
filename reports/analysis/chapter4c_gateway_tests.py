"""Reproducible tests of the Security Gateway and lockdown controller for report Chapter 4C.

    python reports/analysis/chapter4c_gateway_tests.py

Needs no hardware and no network: the gateway is pointed at a fake Modbus/TCP upstream on 127.0.0.1.
  Part 1  rule matrix       -- Gateway._evaluate() over every combination of switch / source / function code / lockdown / replay
  Part 2  lockdown trigger  -- LockdownController.consider() over the alert types that should and should not latch it
  Part 3  end to end        -- real pymodbus clients through a live gateway instance (allowed request, blocked request, exception code)
  Part 4  added latency     -- direct-to-upstream versus through-the-gateway round trips on loopback (NOT a WiFi/PLC measurement)
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import socket
import statistics
import struct
import sys
import tempfile
import threading
import time
import warnings

warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from pymodbus.client import ModbusTcpClient  # noqa: E402

from ids.config import CONFIG  # noqa: E402
from ids.fusion import Incident  # noqa: E402
from ids.gateway import GATEWAY_REJECT_CODE, Gateway  # noqa: E402
from ids.lockdown import LockdownController  # noqa: E402

TMP = pathlib.Path(tempfile.mkdtemp(prefix="gwtest_"))


def make_cfg(state_name: str, allow: list[str], listen_port: int, up_port: int) -> dict:
    cfg = copy.deepcopy(CONFIG)
    cfg["network"]["allowlist"] = allow
    cfg["network"]["ids_host"] = allow[0] if allow else "REPLACE_ME"
    cfg["plc"]["ip"] = "127.0.0.1"
    cfg["plc"]["port"] = up_port
    cfg["gateway"]["listen_host"] = "127.0.0.1"
    cfg["gateway"]["listen_port"] = listen_port
    cfg["gateway"]["state_path"] = str(TMP / state_name)
    return cfg


def set_state(gw: Gateway, enabled: bool, lockdown: bool = False) -> None:
    gw.state.path.write_text(json.dumps({"security_enabled": enabled, "lockdown": lockdown}))


def pdu(fc: int) -> bytes:
    if fc in (1, 2, 3, 4):
        return struct.pack(">BHH", fc, 0, 1)
    if fc == 5:
        return struct.pack(">BHH", fc, 0, 0xFF00)
    if fc == 6:
        return struct.pack(">BHH", fc, 1, 2500)
    return struct.pack(">BHHBH", fc, 1, 1, 2, 7)


def part1() -> None:
    print("=== Part 1: rule matrix (Gateway._evaluate) ===")
    gw = Gateway(make_cfg("s1.json", ["10.0.0.1"], 0, 0))
    ALLOWED, BAD = "10.0.0.1", "10.0.0.99"
    rows = []

    def case(label, expect, *, enabled, lock=False, src=ALLOWED, fc=1, txn=1, port=5000, first=False, pre=None):
        gw.replay_guard = type(gw.replay_guard)(60.0)  # fresh replay memory per case
        set_state(gw, enabled, lock)
        if pre:
            gw._evaluate(*pre)
        got = gw._evaluate(src, txn, pdu(fc), port, first)
        ok = (got == expect)
        rows.append((label, expect, got, ok))

    for fc in (1, 3, 5, 6, 15, 16):
        case(f"OFF, non-allowlisted, FC{fc}", None, enabled=False, src=BAD, fc=fc)
    case("OFF, allowlisted, FC5, lockdown latched", None, enabled=False, lock=True, fc=5)
    for fc in (1, 3):
        case(f"ON, non-allowlisted READ FC{fc}", "unauthorized_source_rejected", enabled=True, src=BAD, fc=fc)
    for fc in (5, 6, 15, 16):
        case(f"ON, non-allowlisted WRITE FC{fc}", "unauthorized_write_rejected", enabled=True, src=BAD, fc=fc)
    for fc in (1, 3, 5, 6):
        case(f"ON, allowlisted FC{fc}", None, enabled=True, fc=fc)
    case("ON, allowlisted WRITE, lockdown", "lockdown_rejected", enabled=True, lock=True, fc=5)
    case("ON, allowlisted READ, lockdown", None, enabled=True, lock=True, fc=3)
    case("ON, non-allowlisted READ, lockdown (Rule A wins)", "unauthorized_source_rejected", enabled=True, lock=True, src=BAD, fc=3)
    case("ON, same connection repeats (src,port,txn,PDU)", "replay_rejected", enabled=True, fc=1, txn=7, port=5001,
         pre=(ALLOWED, 7, pdu(1), 5001, False))
    case("ON, different txn on same connection", None, enabled=True, fc=1, txn=8, port=5001,
         pre=(ALLOWED, 7, pdu(1), 5001, False))
    case("ON, fresh connection, first request, txn!=1, seen from other port", "replay_rejected", enabled=True, fc=1,
         txn=0xBEEF, port=6002, first=True, pre=(ALLOWED, 0xBEEF, pdu(1), 6001, True))
    case("ON, fresh connection, first request, txn==1 (legit clients)", None, enabled=True, fc=1, txn=1, port=6002,
         first=True, pre=(ALLOWED, 1, pdu(1), 6001, True))
    w = max(len(r[0]) for r in rows)
    for label, expect, got, ok in rows:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label:<{w}}  expected={str(expect):<30} got={got}")
    print(f"  {sum(r[3] for r in rows)}/{len(rows)} cases as designed")


def part2() -> None:
    print("\n=== Part 2: lockdown trigger (LockdownController.consider) ===")
    path = TMP / "lock.json"
    results = []

    def run(label, expect_latched, *, enabled, stages, types, conf, pattern="111"):
        """`pattern` is the tick sequence: '1' = the incident is present, '0' = a clean tick. The controller needs
        `persist_ticks` (3) consecutive incident ticks, so the default is three in a row."""
        ctl = LockdownController(path)
        path.write_text(json.dumps({"security_enabled": enabled, "lockdown": False}))
        for ch in pattern:
            inc = Incident(ts=0.0, stages=stages, alert_types=types, confidence=conf, multi_stage=len(stages) > 1) if ch == "1" else None
            ctl.consider(inc)
        latched = json.loads(path.read_text()).get("lockdown", False)
        results.append((label, expect_latched, latched, latched == expect_latched))

    run("s6 fdia_voltage_mismatch, conf 1.0, gateway ON", True, enabled=True, stages=["s6"], types=["fdia_voltage_mismatch"], conf=1.0)
    run("s6 power_inconsistent, conf 1.0, gateway ON", True, enabled=True, stages=["s6"], types=["power_inconsistent"], conf=1.0)
    run("s6 fdia_rpm_mismatch, conf 0.5, gateway ON", True, enabled=True, stages=["s6"], types=["fdia_rpm_mismatch"], conf=0.5)
    run("s6 fdia_voltage_mismatch, conf 1.0, gateway OFF", False, enabled=False, stages=["s6"], types=["fdia_voltage_mismatch"], conf=1.0)
    run("s6 fdia_voltage_mismatch, a single tick (blip)", False, enabled=True, stages=["s6"], types=["fdia_voltage_mismatch"], conf=1.0, pattern="1")
    run("s6 fdia_voltage_mismatch, 2 ticks, clean tick, 2 ticks", False, enabled=True, stages=["s6"], types=["fdia_voltage_mismatch"], conf=1.0, pattern="11011")
    run("s6 fdia_voltage_mismatch, conf 0.2 (below 0.3)", False, enabled=True, stages=["s6"], types=["fdia_voltage_mismatch"], conf=0.2)
    run("s6 state_mismatch_rpm (sensor-glitch class)", False, enabled=True, stages=["s6"], types=["state_mismatch_rpm"], conf=1.0)
    run("s6 unexpected_transient", False, enabled=True, stages=["s6"], types=["unexpected_transient"], conf=1.0)
    run("s4 write_flood only", False, enabled=True, stages=["s4"], types=["write_flood"], conf=1.0)
    run("s5 replay_duplicate_pdu only", False, enabled=True, stages=["s5"], types=["replay_duplicate_pdu"], conf=1.0)
    run("s7 predicted fdia_inject only", False, enabled=True, stages=["s7"], types=["fdia_inject"], conf=1.0)
    w = max(len(r[0]) for r in results)
    for label, expect, got, ok in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label:<{w}}  latches={got} (expected {expect})")
    print(f"  {sum(r[3] for r in results)}/{len(results)} cases as designed")


class FakeUpstream(threading.Thread):
    """Answers FC1/FC3 reads and echoes FC5/FC6/FC15/FC16 -- enough for pymodbus."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.srv = socket.socket()
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(16)
        self.port = self.srv.getsockname()[1]
        self.writes_seen = 0

    def run(self) -> None:
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _client(self, c: socket.socket) -> None:
        try:
            while True:
                h = c.recv(7)
                if len(h) < 7:
                    return
                txn, _, ln, unit = struct.unpack(">HHHB", h)
                body = b""
                while len(body) < ln - 1:
                    body += c.recv(ln - 1 - len(body))
                fc = body[0]
                if fc == 1:
                    resp = bytes([1, 1, 0])
                elif fc == 3:
                    n = struct.unpack(">H", body[3:5])[0]
                    resp = bytes([3, 2 * n]) + b"\x00\x32" * n
                else:
                    self.writes_seen += 1
                    resp = body[:5] if fc in (5, 6, 15, 16) else body
                c.sendall(struct.pack(">HHHB", txn, 0, len(resp) + 1, unit) + resp)
        except OSError:
            pass


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def part3_4() -> None:
    print("\n=== Part 3: end to end through a live gateway (loopback, fake upstream) ===")
    up = FakeUpstream()
    up.start()
    gp = free_port()
    # 127.0.0.1 is deliberately NOT on the allowlist: every client below is an untrusted source.
    gw = Gateway(make_cfg("e2e.json", ["10.9.9.9"], gp, up.port))
    gw.start_in_thread()
    time.sleep(0.3)

    def client(port):
        c = ModbusTcpClient("127.0.0.1", port=port)
        assert c.connect()
        return c

    set_state(gw, False)
    c = client(gp)
    r = c.write_coil(0, True, device_id=1)
    print(f"  OFF: write_coil from untrusted source -> isError={r.isError()} (reaches upstream; upstream writes seen: {up.writes_seen})")
    c.close()
    set_state(gw, True)
    before = up.writes_seen
    c = client(gp)
    r = c.write_coil(0, True, device_id=1)
    code = getattr(r, "exception_code", None)
    print(f"  ON : write_coil from untrusted source -> isError={r.isError()} exception_code={code!r} "
          f"(gateway reject code = {GATEWAY_REJECT_CODE}); upstream saw {up.writes_seen - before} new writes")
    r = c.read_coils(0, count=1, device_id=1)
    print(f"  ON : read_coils from untrusted source -> isError={r.isError()} exception_code={getattr(r, 'exception_code', None)!r}")
    c.close()
    gw.stop()

    gp2 = free_port()
    gw2 = Gateway(make_cfg("e2e2.json", ["127.0.0.1"], gp2, up.port))   # now 127.0.0.1 IS allowlisted
    gw2.start_in_thread()
    time.sleep(0.3)
    set_state(gw2, True)
    c = client(gp2)
    r1 = c.write_coil(0, True, device_id=1)
    r2 = c.read_holding_registers(0, count=6, device_id=1)
    print(f"  ON, allowlisted source: write_coil isError={r1.isError()}; read_holding_registers isError={r2.isError()} "
          f"registers={list(r2.registers) if not r2.isError() else None}")
    set_state(gw2, True, lockdown=True)
    r3 = c.write_coil(0, False, device_id=1)
    r4 = c.read_coils(0, count=1, device_id=1)
    print(f"  ON + lockdown, allowlisted source: write_coil isError={r3.isError()} exception_code={getattr(r3, 'exception_code', None)!r}; "
          f"read_coils isError={r4.isError()}")
    c.close()

    print("\n=== Part 4: added latency, loopback (a lower bound: no WiFi, no real PLC) ===")
    N = 3000
    set_state(gw2, True, lockdown=False)

    def time_reads(port):
        c = client(port)
        c.read_coils(0, count=1, device_id=1)
        t = []
        for _ in range(N):
            t0 = time.perf_counter()
            c.read_coils(0, count=1, device_id=1)
            t.append((time.perf_counter() - t0) * 1000)
        c.close()
        return t

    direct = time_reads(up.port)
    via = time_reads(gp2)
    set_state(gw2, False)
    via_off = time_reads(gp2)

    def q(v, p):
        s = sorted(v)
        return s[int(len(s) * p) - 1]

    print(f"  {'path':<30}{'median ms':>10}{'p95 ms':>10}{'p99 ms':>10}   (n={N} sequential reads)")
    for name, v in (("direct to upstream", direct), ("via gateway, switch OFF", via_off), ("via gateway, switch ON", via)):
        print(f"  {name:<30}{statistics.median(v):>10.3f}{q(v, .95):>10.3f}{q(v, .99):>10.3f}")
    print(f"  added by the gateway (median): OFF {statistics.median(via_off) - statistics.median(direct):.3f} ms, "
          f"ON {statistics.median(via) - statistics.median(direct):.3f} ms")
    gw2.stop()


if __name__ == "__main__":
    part1()
    part2()
    part3_4()
