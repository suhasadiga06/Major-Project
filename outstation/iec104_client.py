"""A minimal IEC 104 control centre: sends a single command (type 45) or reads the outstation's status.

    python -m outstation.iec104_client status --host 127.0.0.1
    python -m outstation.iec104_client off    --host 127.0.0.1               # always safe
    python -m outstation.iec104_client on     --host 127.0.0.1 --yes         # starts the motor: needs --yes

`on` switches the real motor when the outstation is wired to the real PLC, so it refuses to run without --yes.
The default host is plc.ip from ids/config.yaml (the outstation is meant to run beside the PLC).
"""
import argparse
import sys
import time
from typing import Optional

import c104

from .iec104_outstation import DEFAULT_CA, DEFAULT_IOA_CMD, DEFAULT_IOA_STATE, DEFAULT_PORT


class ControlCentre:
    """Context manager: connects, runs the start-up interrogation, and exposes command() / state()."""

    def __init__(self, host: str, port: int = DEFAULT_PORT, ca: int = DEFAULT_CA, ioa_cmd: int = DEFAULT_IOA_CMD,
                 ioa_state: int = DEFAULT_IOA_STATE, select: bool = False, timeout_s: float = 5.0) -> None:
        self.timeout_s = timeout_s
        self.client = c104.Client(tick_rate_ms=50, command_timeout_ms=int(timeout_s * 1000))
        self.conn = self.client.add_connection(ip=host, port=port, init=c104.Init.ALL)
        self.station = self.conn.add_station(common_address=ca)
        mode = c104.CommandMode.SELECT_AND_EXECUTE if select else c104.CommandMode.DIRECT
        self.cmd = self.station.add_point(io_address=ioa_cmd, type=c104.Type.C_SC_NA_1, command_mode=mode)
        self.status = self.station.add_point(io_address=ioa_state, type=c104.Type.M_SP_NA_1)
        self.status_seen = False
        self.status.on_receive(callable=self._on_status)

    def _on_status(self, point: c104.Point, previous_info: c104.Information, message: c104.IncomingMessage) -> c104.ResponseState:
        self.status_seen = True
        return c104.ResponseState.SUCCESS

    def __enter__(self) -> "ControlCentre":
        self.client.start()
        deadline = time.time() + self.timeout_s
        next_retry = time.time() + 1.0
        while time.time() < deadline and self.conn.state != c104.ConnectionState.OPEN:   # OPEN = STARTDT confirmed, data transfer active
            if time.time() > next_retry:
                if self.conn.state in (c104.ConnectionState.CLOSED, c104.ConnectionState.CLOSED_AWAIT_RECONNECT):
                    self.conn.connect()                   # the library's own reconnect back-off is slow; nudge it
                elif self.conn.state == c104.ConnectionState.OPEN_MUTED:
                    self.conn.unmute()                    # a STARTDT sent too early can be lost; send it again
                next_retry = time.time() + 1.0
            time.sleep(0.05)
        if self.conn.state != c104.ConnectionState.OPEN:
            self.client.stop()
            raise ConnectionError(f"could not connect to {self.conn.ip}:{self.conn.port}")
        return self

    def __exit__(self, *exc) -> None:
        self.client.stop()

    def wait_state(self) -> Optional[bool]:
        """The outstation's reported coil state (from the start-up interrogation), or None if nothing arrived."""
        deadline = time.time() + self.timeout_s
        while time.time() < deadline and not self.status_seen:
            time.sleep(0.05)
        return bool(self.status.value) if self.status_seen else None

    def command(self, on: bool) -> bool:
        """Send C_SC_NA_1 and wait for the confirmation. True = positive confirmation from the outstation."""
        self.cmd.value = on
        return bool(self.cmd.transmit(cause=c104.Cot.ACTIVATION))


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("status", "on", "off"))
    ap.add_argument("--host", help="outstation address (default: plc.ip from ids/config.yaml)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--ca", type=int, default=DEFAULT_CA)
    ap.add_argument("--ioa-cmd", type=int, default=DEFAULT_IOA_CMD)
    ap.add_argument("--ioa-state", type=int, default=DEFAULT_IOA_STATE)
    ap.add_argument("--select", action="store_true", help="use select-before-operate (the outstation must be started with it)")
    ap.add_argument("--yes", action="store_true", help="required for `on`: confirms you really want to start the motor")
    args = ap.parse_args(argv)

    if args.action == "on" and not args.yes:
        print("refusing to send ON without --yes (this starts the motor when the outstation drives the real PLC)", file=sys.stderr)
        return 2
    host = args.host
    if not host:
        from ids.config import CONFIG
        host = CONFIG["plc"]["ip"]
    try:
        with ControlCentre(host, args.port, args.ca, args.ioa_cmd, args.ioa_state, args.select) as cc:
            state = cc.wait_state()
            print(f"outstation {host}:{args.port} CA {args.ca}: coil 0 is {'ON' if state else 'OFF' if state is not None else 'unknown'}")
            if args.action != "status":
                ok = cc.command(args.action == "on")
                print(f"C_SC_NA_1 {args.action.upper()} -> {'positive confirmation' if ok else 'NEGATIVE confirmation / refused'}")
                time.sleep(1.2)
                print(f"coil 0 reported by the outstation is now {'ON' if cc.status.value else 'OFF'}")
                return 0 if ok else 1
    except ConnectionError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
