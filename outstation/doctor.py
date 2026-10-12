"""Read-only checks before running the outstation. Sends NO command and writes nothing to the PLC.

    python -m outstation.doctor                  # PLC address from ids/config.yaml (+ config.local.yaml)
    python -m outstation.doctor --plc-host 127.0.0.1 --port 2404

Checks: the c104 library, the PLC's Modbus port, a READ of coil 0, and that the IEC 104 port is free.
Exit code 0 = ready, 1 = something above failed.
"""
import argparse
import socket
import sys
from typing import Optional


def _row(ok: Optional[bool], label: str, detail: str = "") -> None:
    mark = {True: "OK  ", False: "FAIL", None: "info"}[ok]
    print(f"[{mark}] {label}" + (f" -- {detail}" if detail else ""))


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--plc-host", help="PLC address (default: plc.ip from ids/config.yaml; 127.0.0.1 when run on the Pi)")
    ap.add_argument("--plc-port", type=int)
    ap.add_argument("--port", type=int, default=2404, help="IEC 104 listen port to test")
    args = ap.parse_args(argv)
    failed = False

    print(f"python {sys.version.split()[0]} on {sys.platform}")
    try:
        import platform
        _row(None, "machine", platform.machine())
    except Exception:  # noqa: BLE001
        pass

    try:
        import c104
        from importlib.metadata import version
        _row(True, "c104 library", version("c104"))
    except Exception as exc:  # noqa: BLE001
        _row(False, "c104 library", f"{exc} -- pip install c104 (no 32-bit ARM wheel: see outstation/README.md)")
        failed = True

    try:
        from ids.config import CONFIG
        plc = CONFIG["plc"]
    except Exception as exc:  # noqa: BLE001
        _row(False, "ids/config.yaml", str(exc))
        return 1
    host, port = args.plc_host or plc["ip"], args.plc_port or plc["port"]

    try:
        from pymodbus.client import ModbusTcpClient
        client = ModbusTcpClient(host, port=port, timeout=3)
        if not client.connect():
            _row(False, f"PLC Modbus {host}:{port}", "cannot connect (wrong IP? Pi off? different network?)")
            failed = True
        else:
            _row(True, f"PLC Modbus {host}:{port}", "connected")
            rr = client.read_coils(plc["coil_ssr"], count=1, device_id=plc["unit_id"])
            if rr.isError():
                _row(False, f"read coil {plc['coil_ssr']}", str(rr))
                failed = True
            else:
                _row(True, f"read coil {plc['coil_ssr']} (SSR_Control)", "ON" if rr.bits[0] else "OFF")
            client.close()
    except Exception as exc:  # noqa: BLE001
        _row(False, "pymodbus", str(exc))
        failed = True

    s = socket.socket()
    try:
        s.bind(("0.0.0.0", args.port))
        _row(True, f"IEC 104 port {args.port}", "free")
    except OSError as exc:
        _row(False, f"IEC 104 port {args.port}", f"{exc} (already in use, or in TIME_WAIT after a recent run)")
        failed = True
    finally:
        s.close()

    print("\nready to run: python -m outstation.iec104_outstation" if not failed else "\nfix the FAIL lines above first")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
