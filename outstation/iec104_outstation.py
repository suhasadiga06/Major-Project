"""IEC 60870-5-104 outstation (the "substation RTU") for the SCADA testbed.

    python -m outstation.iec104_outstation                       # serve on :2404, drive the real PLC's coil 0
    python -m outstation.iec104_outstation --backend sim         # no PLC at all: an in-memory coil, for tests/demos

OpenPLC serves Modbus TCP only, so this is a separate process that speaks IEC 104 to a control centre and
re-issues what it receives to the PLC as a Modbus coil write. The relay therefore still switches through
OpenPLC -- never by a bypass -- which keeps the project's commanded-vs-observed physics check meaningful.

Information objects (common address 1 by default; every IOA is overridable on the command line):
    IOA 100  C_SC_NA_1 (type 45)  single command   ON/OFF -> PLC coil 0 (SSR_Control)
    IOA   1  M_SP_NA_1 (type  1)  single point      the PLC's actual coil 0 state, reported spontaneously on change
                                                     and in answer to a general interrogation

Behaviour a real outstation would have, kept deliberately small:
  * Select-before-operate (--select-before-operate): the command is only executed after a SELECT for the same IOA.
  * Source allowlist (--allow IP ...): other control centres are refused at TCP accept time.
  * Command interlock (--min-interval-s, default 1.0): a second command inside this interval gets a negative
    confirmation instead of being forwarded. The SSR has no RC snubber (see CLAUDE.md), so this stops an
    IEC 104 write flood from cycling it as fast as the wire allows.
  * Every command and its outcome is logged, one line each.
"""
import argparse
import logging
import sys
import threading
import time
from typing import Optional

import c104

log = logging.getLogger("iec104")

DEFAULT_PORT = 2404
DEFAULT_CA = 1
DEFAULT_IOA_CMD = 100      # C_SC_NA_1 control point  -> coil 0
DEFAULT_IOA_STATE = 1      # M_SP_NA_1 monitoring point <- coil 0


# --------------------------------------------------------------------------------------------------- backends
class SimBackend:
    """An in-memory coil: lets the whole IEC 104 path be exercised with no PLC and no motor."""

    name = "sim"

    def __init__(self) -> None:
        self._coil = False
        self.writes: list = []

    def read(self) -> Optional[bool]:
        return self._coil

    def write(self, value: bool) -> bool:
        self._coil = value
        self.writes.append(value)
        return True

    def close(self) -> None:
        pass


class ModbusBackend:
    """The real PLC: coil `coil` of OpenPLC's Modbus TCP server."""

    name = "modbus"

    def __init__(self, host: str, port: int, unit_id: int, coil: int) -> None:
        from pymodbus.client import ModbusTcpClient

        self.host, self.port, self.unit_id, self.coil = host, port, unit_id, coil
        # reconnect_delay=0: pymodbus's own reconnect back-off grows to 300 s and never recovered after a PLC reboot
        self._client = ModbusTcpClient(host, port=port, timeout=2, reconnect_delay=0)
        self._lock = threading.Lock()

    def _ensure(self) -> bool:
        return bool(self._client.connected or self._client.connect())

    def read(self) -> Optional[bool]:
        with self._lock:
            try:
                if not self._ensure():
                    return None
                rr = self._client.read_coils(self.coil, count=1, device_id=self.unit_id)
                if rr.isError():
                    self._client.close()          # drop a dead socket; the next call reconnects
                    return None
                return bool(rr.bits[0])
            except Exception as exc:  # noqa: BLE001 -- a PLC glitch must not kill the outstation
                log.warning("PLC read failed: %s", exc)
                self._client.close()
                return None

    def write(self, value: bool) -> bool:
        with self._lock:
            try:
                if not self._ensure():
                    return False
                rr = self._client.write_coil(self.coil, value, device_id=self.unit_id)
                if rr.isError():
                    self._client.close()
                    return False
                return True
            except Exception as exc:  # noqa: BLE001
                log.warning("PLC write failed: %s", exc)
                self._client.close()
                return False

    def close(self) -> None:
        self._client.close()


# --------------------------------------------------------------------------------------------------- outstation
class Outstation:
    def __init__(self, backend, *, listen_ip: str = "0.0.0.0", port: int = DEFAULT_PORT, ca: int = DEFAULT_CA,
                 ioa_cmd: int = DEFAULT_IOA_CMD, ioa_state: int = DEFAULT_IOA_STATE, select_before_operate: bool = False,
                 allow: Optional[list] = None, min_interval_s: float = 1.0, select_timeout_ms: int = 10000) -> None:
        self.backend = backend
        self.allow = None if not allow or "any" in allow else set(allow)
        self.min_interval_s = min_interval_s
        self._last_cmd = float("-inf")
        self._lock = threading.Lock()
        self._first_report = True
        self.commands: list = []     # (time, value, outcome) -- for tests and the log
        self.refused_connections: list = []

        self.server = c104.Server(ip=listen_ip, port=port, select_timeout_ms=select_timeout_ms)
        self.station = self.server.add_station(common_address=ca)
        mode = c104.CommandMode.SELECT_AND_EXECUTE if select_before_operate else c104.CommandMode.DIRECT
        self.cmd_point = self.station.add_point(io_address=ioa_cmd, type=c104.Type.C_SC_NA_1, command_mode=mode)
        self.state_point = self.station.add_point(io_address=ioa_state, type=c104.Type.M_SP_NA_1)
        self.state_point.value = False
        self.cmd_point.on_receive(callable=self._on_command)
        self.server.on_connect(callable=self._on_connect)
        self.server.on_unexpected_message(callable=self._on_unexpected)
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # -- c104 callbacks (run on the library's threads)
    def _on_connect(self, server: c104.Server, ip: str) -> bool:
        ok = self.allow is None or ip in self.allow
        if not ok:
            self.refused_connections.append(ip)
        log.log(logging.INFO if ok else logging.WARNING, "control centre %s %s", ip, "connected" if ok else "REFUSED (not in --allow)")
        return ok

    def _on_unexpected(self, server: c104.Server, message: c104.IncomingMessage, cause: c104.Umc) -> None:
        log.warning("unexpected message: type=%s ioa=%s cot=%s cause=%s", message.type, message.io_address, message.cot, cause)

    def _on_command(self, point: c104.Point, previous_info: c104.Information, message: c104.IncomingMessage) -> c104.ResponseState:
        value = bool(point.value)
        word = "ON" if value else "OFF"
        if message.is_select_command:
            log.info("SELECT   ioa=%d %s (no actuation yet)", point.io_address, word)
            return c104.ResponseState.SUCCESS
        now = time.monotonic()
        with self._lock:
            if now - self._last_cmd < self.min_interval_s:
                self._record(value, "rejected: interlock")
                log.warning("EXECUTE  ioa=%d %s REJECTED (interlock: under %.1fs since the last command)",
                            point.io_address, word, self.min_interval_s)
                return c104.ResponseState.FAILURE
            self._last_cmd = now
            ok = self.backend.write(value)
        self._record(value, "ok" if ok else "failed: PLC write")
        log.info("EXECUTE  ioa=%d %s -> coil0 %s", point.io_address, word, "written" if ok else "WRITE FAILED")
        if ok:
            self._report_state()
        return c104.ResponseState.SUCCESS if ok else c104.ResponseState.FAILURE

    def _record(self, value: bool, outcome: str) -> None:
        self.commands.append((time.time(), value, outcome))

    # -- state reporting
    def _report_state(self) -> None:
        actual = self.backend.read()
        if actual is None:
            return
        if bool(self.state_point.value) != actual or self._first_report:
            self.state_point.value = actual
            self.state_point.transmit(cause=c104.Cot.SPONTANEOUS)
            log.info("STATE    ioa=%d coil0 is %s", self.state_point.io_address, "ON" if actual else "OFF")
        self._first_report = False

    def _poll_loop(self, period_s: float) -> None:
        while not self._stop.wait(period_s):
            try:
                self._report_state()
            except Exception:  # noqa: BLE001
                log.exception("state poll failed")

    def start(self, poll_period_s: float = 1.0) -> None:
        actual = self.backend.read()
        self.state_point.value = bool(actual)
        self.server.start()
        for _ in range(40):                       # wait until the listening socket is really up
            if self.server.is_running:
                break
            time.sleep(0.05)
        self._thread = threading.Thread(target=self._poll_loop, args=(poll_period_s,), name="iec104.poll", daemon=True)
        self._thread.start()
        log.info("IEC 104 outstation listening on %s:%d, CA %d; backend=%s; select-before-operate=%s; allow=%s; interlock=%.1fs",
                 self.server.ip, self.server.port, self.station.common_address, self.backend.name,
                 self.cmd_point.command_mode == c104.CommandMode.SELECT_AND_EXECUTE,
                 "any" if self.allow is None else sorted(self.allow), self.min_interval_s)

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        self.server.stop()
        self.backend.close()


# --------------------------------------------------------------------------------------------------- CLI
def build_backend(args):
    if args.backend == "sim":
        return SimBackend()
    from ids.config import CONFIG

    plc = CONFIG["plc"]
    return ModbusBackend(args.plc_host or plc["ip"], args.plc_port or plc["port"], plc["unit_id"], plc["coil_ssr"])


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=("modbus", "sim"), default="modbus", help="modbus = the real PLC (default); sim = in-memory coil")
    ap.add_argument("--plc-host", help="PLC address (default: plc.ip from ids/config.yaml; use 127.0.0.1 when running on the Pi)")
    ap.add_argument("--plc-port", type=int, help="PLC Modbus port (default: plc.port)")
    ap.add_argument("--listen-ip", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--ca", type=int, default=DEFAULT_CA, help="common address of the station")
    ap.add_argument("--ioa-cmd", type=int, default=DEFAULT_IOA_CMD, help="IOA of the single command point")
    ap.add_argument("--ioa-state", type=int, default=DEFAULT_IOA_STATE, help="IOA of the single-point status")
    ap.add_argument("--select-before-operate", action="store_true", help="require SELECT before EXECUTE")
    ap.add_argument("--allow", nargs="*", default=["any"], metavar="IP", help="control-centre IPs allowed to connect (default: any)")
    ap.add_argument("--min-interval-s", type=float, default=1.0, help="minimum seconds between executed commands (0 disables the interlock)")
    ap.add_argument("-v", "--verbose", action="store_true", help="also print the library's protocol trace")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    if args.verbose:
        c104.set_debug_mode(c104.Debug.Server | c104.Debug.Point | c104.Debug.Message)
    if "any" in args.allow:
        log.warning("no source allowlist: any host that can reach port %d may send commands (use --allow IP ...)", args.port)

    out = Outstation(build_backend(args), listen_ip=args.listen_ip, port=args.port, ca=args.ca, ioa_cmd=args.ioa_cmd,
                     ioa_state=args.ioa_state, select_before_operate=args.select_before_operate, allow=args.allow,
                     min_interval_s=args.min_interval_s)
    out.start()
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        log.info("stopping")
    finally:
        out.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
