"""Preflight check for the three settings in ids/config.yaml that are
machine/environment-specific and silently break the pipeline with a
traceback instead of a clear message: plc.ip (which network you're on),
arduino.port (which USB port the Arduino landed on), network.sniff_interface
(this machine's adapter name). None of these can be "fixed" once in
config.yaml -- they're per-machine by nature -- so this just tells you, in
one glance, what's wrong and what to edit, before you're staring at a
Modbus timeout traceback mid-demo.

    python -m ids.doctor
"""
from __future__ import annotations

import socket

from .config import CONFIG


def _check_plc() -> None:
    ip, port = CONFIG["plc"]["ip"], CONFIG["plc"]["port"]
    try:
        with socket.create_connection((ip, port), timeout=3):
            print(f"[PASS] PLC reachable at {ip}:{port}")
    except OSError as e:
        print(f"[FAIL] PLC NOT reachable at {ip}:{port} ({e})")
        print("       -> are you on the same network as the Pi (GAT-Connect)?")
        print("       -> SSH to the Pi and run `hostname -I` -- if it differs from")
        print(f"          {ip}, update plc.ip in ids/config.yaml")
        _print_local_ips()


def _print_local_ips() -> None:
    print("       -> this machine's own IPv4 addresses, for comparison:")
    for ip in _local_ipv4s():
        print(f"          {ip}")


def _check_arduino() -> None:
    try:
        import serial.tools.list_ports as lp
    except ImportError:
        print("[SKIP] pyserial not installed, can't check arduino.port")
        return

    configured = CONFIG["serial"]["arduino"]["port"]
    ports = list(lp.comports())
    match = next((p for p in ports if p.device == configured), None)
    if match:
        print(f"[PASS] Arduino port {configured} present ({match.description})")
    else:
        print(f"[FAIL] Configured arduino.port {configured!r} not found on this machine")
        if ports:
            print("       -> ports actually present right now:")
            for p in ports:
                print(f"          {p.device}  ({p.description})")
        else:
            print("       -> no serial ports detected at all -- is the Arduino plugged in?")
        print("       -> update serial.arduino.port in ids/config.yaml to match")


def _check_allowlist() -> None:
    ids_host = CONFIG["network"]["ids_host"]
    allowlist = CONFIG["network"]["allowlist"]
    local_ips = _local_ipv4s()

    if ids_host not in local_ips:
        print(f"[FAIL] network.ids_host {ids_host!r} is not one of this machine's own IPs")
        print(f"       -> this machine's IPv4 addresses: {', '.join(local_ips) or '(none found)'}")
        print("       -> update network.ids_host in ids/config.yaml, and make sure the")
        print("          matching entry in network.allowlist is updated too -- otherwise")
        print("          the gateway (Rule A) will reject this laptop's OWN writes as")
        print("          'unauthorized_write_rejected' the moment Security Gateway is ON")
    elif ids_host not in allowlist:
        print(f"[FAIL] network.ids_host {ids_host!r} matches this machine, but isn't in network.allowlist")
        print("       -> add it to network.allowlist in ids/config.yaml")
    else:
        print(f"[PASS] network.ids_host {ids_host!r} matches this machine and is allowlisted")


def _local_ipv4s() -> list[str]:
    hostname = socket.gethostname()
    try:
        return sorted({
            info[4][0]
            for info in socket.getaddrinfo(hostname, None, socket.AF_INET)
            if info[4][0] != "127.0.0.1"
        })
    except OSError:
        return []


def _check_sniff_interface() -> None:
    configured = CONFIG["network"]["sniff_interface"]
    try:
        from scapy.arch.windows import get_windows_if_list
        names = [i["name"] for i in get_windows_if_list()]
    except Exception as e:
        print(f"[SKIP] could not enumerate network interfaces ({e})")
        return

    if configured in names:
        print(f"[PASS] sniff_interface {configured!r} exists on this machine")
    else:
        print(f"[FAIL] configured sniff_interface {configured!r} not found on this machine")
        print("       -> interfaces actually present right now:")
        for n in names:
            print(f"          {n!r}")
        print("       -> update network.sniff_interface in ids/config.yaml,")
        print("          picking whichever adapter actually routes to plc.ip")


def main() -> None:
    print("=== SCADA IDS preflight ===")
    _check_plc()
    _check_allowlist()
    _check_arduino()
    _check_sniff_interface()
    print("============================")


if __name__ == "__main__":
    main()
