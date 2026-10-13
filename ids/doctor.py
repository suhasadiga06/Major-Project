"""Preflight check for the three settings in ids/config.yaml that are
machine/environment-specific and silently break the pipeline with a
traceback instead of a clear message: plc.ip (which network you're on),
arduino.port (which USB port the Arduino landed on), network.sniff_interface
(this machine's adapter name). None of these can be "fixed" once in
config.yaml -- they're per-machine by nature -- so this just tells you, in
one glance, what's wrong and what to edit, before you're staring at a
Modbus timeout traceback mid-demo.

    python -m ids.doctor

If anything fails, `python -m ids.netfix` detects and writes the per-machine
values (ids/config.local.yaml) for you instead of editing config.yaml by hand.
"""
from __future__ import annotations

import pathlib
import socket

from .config import CONFIG, LOCAL_CONFIG_PATH
from .netdetect import interface_ips, interface_names, local_ipv4s


def _check_plc() -> None:
    ip, port = CONFIG["plc"]["ip"], CONFIG["plc"]["port"]
    try:
        with socket.create_connection((ip, port), timeout=3):
            print(f"[PASS] PLC reachable at {ip}:{port}")
    except OSError as e:
        print(f"[FAIL] PLC NOT reachable at {ip}:{port} ({e})")
        print("       -> are you on the same network as the Pi (GAT-Connect)?")
        print("       -> SSH to the Pi and run `hostname -I` -- if it differs from")
        print(f"          {ip}, run `python -m ids.netfix` and enter the new address")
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
        print("       -> run `python -m ids.netfix` (auto-detects it), or set serial.arduino.port")
        print("          in ids/config.local.yaml")


def _check_allowlist() -> None:
    ids_host = CONFIG["network"]["ids_host"]
    allowlist = CONFIG["network"]["allowlist"]
    local_ips = _local_ipv4s()

    if ids_host not in local_ips:
        print(f"[FAIL] network.ids_host {ids_host!r} is not one of this machine's own IPs")
        print(f"       -> this machine's IPv4 addresses: {', '.join(local_ips) or '(none found)'}")
        print("       -> run `python -m ids.netfix` -- it sets network.ids_host AND the matching")
        print("          allowlist entry together (if they drift apart the gateway rejects this")
        print("          laptop's OWN writes the moment Security Gateway is ON)")
    elif ids_host not in allowlist:
        print(f"[FAIL] network.ids_host {ids_host!r} matches this machine, but isn't in network.allowlist")
        print("       -> run `python -m ids.netfix` (or add it to network.allowlist in ids/config.local.yaml)")
    else:
        print(f"[PASS] network.ids_host {ids_host!r} matches this machine and is allowlisted")


def _local_ipv4s() -> list[str]:
    return local_ipv4s()


def _check_sniff_interface() -> None:
    configured = CONFIG["network"]["sniff_interface"]
    names = interface_names()
    if not names:
        print("[SKIP] could not enumerate network interfaces (is scapy/Npcap installed?)")
        return

    ids_host = CONFIG["network"]["ids_host"]
    if configured in names and ids_host in interface_ips(configured):
        print(f"[PASS] sniff_interface {configured!r} exists and holds {ids_host}")
    elif configured in names:
        # It exists, but an adapter that does not hold ids_host (e.g. an unplugged
        # "Ethernet" while the laptop is on Wi-Fi) captures nothing useful.
        print(f"[FAIL] sniff_interface {configured!r} exists but does NOT hold {ids_host} -- it is not the adapter")
        print("       carrying PLC traffic, so Stages 1/4/5 would see nothing")
        print("       -> run `python -m ids.netfix`")
    else:
        print(f"[FAIL] configured sniff_interface {configured!r} not found on this machine")
        print("       -> interfaces actually present right now:")
        for n in names:
            print(f"          {n!r}")
        print("       -> run `python -m ids.netfix` -- it picks the adapter that actually")
        print("          routes to plc.ip")


def _check_gateway_state() -> None:
    """The toggle and lockdown as the gateway will actually read them, plus the
    one allowlist entry that is easy to forget: the Pi's own address, which the
    IEC 104 outstation needs when it writes through the gateway (see
    outstation/README.md). Without it, every IEC command is refused by Rule A
    the moment the gateway is ON -- and the refusal looks like a protocol fault."""
    import json

    state_path = pathlib.Path(CONFIG["gateway"]["state_path"])
    if not state_path.exists():
        print(f"[INFO] no {state_path} yet -- the gateway starts OFF (pure passthrough)")
        enabled = lockdown = False
    else:
        try:
            state = json.loads(state_path.read_text())
        except (OSError, ValueError) as exc:
            print(f"[FAIL] {state_path} is unreadable ({exc}) -- the gateway would recreate it as OFF")
            return
        enabled = bool(state.get("security_enabled", False))
        lockdown = bool(state.get("lockdown", False))
        print(f"[INFO] Security Gateway is {'ON (enforcing)' if enabled else 'OFF (pure passthrough)'}"
              f"{', LOCKDOWN LATCHED -- all writes refused' if lockdown else ''}")
        if lockdown:
            print("       -> clear it from the dashboard, or switch the gateway OFF")

    plc_ip = CONFIG["plc"]["ip"]
    if plc_ip in CONFIG["network"]["allowlist"]:
        print(f"[PASS] the PLC's own IP {plc_ip!r} is allowlisted (the Pi's IEC 104 outstation can write"
              " through the gateway)")
    else:
        level = "FAIL" if enabled else "WARN"
        print(f"[{level}] the PLC's IP {plc_ip!r} is NOT in network.allowlist")
        print("       -> only matters if the Pi runs the IEC 104 outstation through the gateway;")
        print(f"          with the gateway ON, Rule A refuses its writes. Add {plc_ip!r} to")
        print("          network.allowlist in ids/config.local.yaml and restart `python -m ids.run`.")


def main() -> None:
    print("=== SCADA IDS preflight ===")
    if not LOCAL_CONFIG_PATH.exists():
        print("[FAIL] no ids/config.local.yaml on this laptop yet -> run `python -m ids.netfix`")
    _check_plc()
    _check_allowlist()
    _check_arduino()
    _check_sniff_interface()
    _check_gateway_state()
    print("============================")


if __name__ == "__main__":
    main()
