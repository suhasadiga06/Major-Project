"""One command that fixes every per-machine address problem on THIS laptop.

    python -m ids.netfix

Why this exists: addresses drift between sessions (the Pi's DHCP lease, the IDS
laptop flipping Ethernet <-> Wi-Fi, the Arduino landing on another COM port,
which laptop runs the IDS), and hand-editing ids/config.yaml for that caused the
same four mistakes over and over -- a stale ids_host; ids_host and allowlist out
of sync; the wrong sniff_interface after a cable/Wi-Fi switch; a stale COM port.
This detects the real values and writes them to ids/config.local.yaml, which is
git-ignored and merged over the shared config.yaml by ids/config.py (the attack
scripts read it through the same loader).

Run it every session, on EVERY laptop:

  IDS/HMI laptop (the one running `python -m ids.run`): answer "y". Everything is
  auto-detected -- this laptop's IP (the address the OS uses to reach the PLC), the
  adapter that holds it, and the Arduino's COM port. Press Enter to accept each.

  Attack (Kali) laptop: answer "n". It can't detect another machine's address, so
  type the IDS laptop's current IP (the IDS dashboard shows it on the Security
  Gateway toggle, and `ids.netfix` prints it on the IDS laptop).

  Separate HMI laptop (hmi/app.py on a third machine): answer "n" like the attack
  laptop and type the IDS laptop's IP -- the HMI reaches the PLC through that
  laptop's Security Gateway. On the IDS laptop, give the HMI laptop's IP when asked
  (or `--hmi <ip>`): it is added to the allowlist and allowed to read the dashboard's
  /api/status (dashboard.host becomes 0.0.0.0; the gateway buttons stay local-only).

Either laptop: it only asks for the PLC's IP if the current one doesn't answer.

Non-interactive (scripts / CI):
    python -m ids.netfix --ids            # IDS laptop, accept every detected value
    python -m ids.netfix --ids --hmi 100.111.93.79   # IDS laptop with the HMI on another laptop
    python -m ids.netfix --attack 172.16.10.217        # attack laptop, or a separate HMI laptop
"""
from __future__ import annotations

import argparse
import sys

import yaml

from .config import LOCAL_CONFIG_PATH, deep_merge, load
from .netdetect import (
    find_arduino_port,
    interface_for_ip,
    outbound_ip,
    tcp_reachable,
)

_HEADER = (
    "# Machine-specific network/serial overrides -- git-ignored, merged over\n"
    "# config.yaml by ids/config.py. Generated/updated by `python -m ids.netfix`;\n"
    "# safe to hand-edit too. See ids/config.local.yaml.example.\n\n"
)


def _ask(prompt: str, default: str | None, assume_yes: bool) -> str:
    if assume_yes:
        return default or ""
    suffix = f" [{default}]" if default else ""
    return input(f"{prompt}{suffix}: ").strip() or (default or "")


def _valid_ipv4(s: str) -> bool:
    p = s.split(".")
    return len(p) == 4 and all(x.isdigit() and 0 <= int(x) <= 255 for x in p)


def _write_local(new: dict) -> None:
    existing: dict = {}
    if LOCAL_CONFIG_PATH.exists():
        existing = yaml.safe_load(LOCAL_CONFIG_PATH.read_text(encoding="utf-8")) or {}
    merged = deep_merge(existing, new)
    LOCAL_CONFIG_PATH.write_text(_HEADER + yaml.safe_dump(merged, sort_keys=False), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Detect and write this laptop's per-machine config.")
    role = ap.add_mutually_exclusive_group()
    role.add_argument("--ids", action="store_true", help="this is the IDS/HMI laptop; accept every detected value")
    role.add_argument("--attack", metavar="IDS_IP", help="this is the attack (or separate HMI) laptop; the IDS laptop's IP")
    ap.add_argument("--hmi", metavar="HMI_IP", help="IDS laptop only: the separate HMI laptop's IP")
    args = ap.parse_args(argv)
    auto = args.ids or args.attack is not None

    print("=== ids.netfix: per-machine config for THIS laptop ===")
    shared = load(merge_local=False)          # shared defaults only
    current = load()                          # shared + whatever local file exists now
    plc_ip, plc_port = current["plc"]["ip"], current["plc"]["port"]

    local: dict = {}

    # ---- the PLC: only ask if it does not answer ----
    if tcp_reachable(plc_ip, plc_port):
        print(f"[ok] PLC answers at {plc_ip}:{plc_port}")
    else:
        print(f"[!!] PLC does NOT answer at {plc_ip}:{plc_port}.")
        print("     On the Pi run `hostname -I`. (Real fix: give the Pi a static IP / DHCP reservation.)")
        if auto:
            print("     (non-interactive: keeping the configured address)")
        else:
            new_ip = input("New PLC IP (Enter to keep the current one): ").strip()
            if new_ip:
                if not _valid_ipv4(new_ip):
                    print(f"     {new_ip!r} is not an IPv4 address -- ignoring.")
                else:
                    plc_ip = new_ip
                    local["plc"] = {"ip": new_ip}
                    print(f"[ok] PLC {'answers' if tcp_reachable(plc_ip, plc_port) else 'STILL does not answer'} at {plc_ip}:{plc_port}")

    # ---- which laptop is this ----
    if args.ids:
        is_ids = True
    elif args.attack is not None:
        is_ids = False
    else:
        is_ids = input("\nIs this the IDS/HMI laptop (the one that runs `python -m ids.run`)? [y/n]: ").strip().lower().startswith("y")

    if is_ids:
        detected = outbound_ip(plc_ip) or ""
        ids_host = _ask("This laptop's IP (the address that routes to the PLC)", detected, auto)
        if not _valid_ipv4(ids_host):
            print(f"[!!] {ids_host!r} is not a usable IPv4 address -- is this laptop on the PLC's network?")
            return 1
        sniff_if = _ask("Network adapter holding that IP", interface_for_ip(ids_host), auto)
        arduino = _ask("Arduino COM port", find_arduino_port(), auto)

        # Keep any extra allowlist entries added by hand (e.g. the Pi's
        # tailnet IP, which the IEC 104 outstation's gateway route needs);
        # only the PREVIOUS ids_host is dropped, since that is the stale one.
        old_net = {}
        if LOCAL_CONFIG_PATH.exists():
            old_net = (yaml.safe_load(LOCAL_CONFIG_PATH.read_text(encoding="utf-8")) or {}).get("network") or {}
        extras = [ip for ip in old_net.get("allowlist") or []
                  if ip not in (old_net.get("ids_host"), ids_host)]
        old_hmi = list((current.get("dashboard") or {}).get("remote_clients") or [])
        if args.hmi is not None:
            hmi_ip = args.hmi
        elif auto:
            hmi_ip = old_hmi[0] if old_hmi else ""
        else:
            hmi_ip = _ask("Separate HMI laptop's IP (Enter = the HMI runs on this laptop)", old_hmi[0] if old_hmi else "", False)
        if hmi_ip and hmi_ip != ids_host:
            if not _valid_ipv4(hmi_ip):
                print(f"[!!] {hmi_ip!r} is not an IPv4 address.")
                return 1
            if hmi_ip not in extras:
                extras.append(hmi_ip)
            local["dashboard"] = {"host": "0.0.0.0", "remote_clients": [hmi_ip]}
            print(f"[ok] HMI laptop {hmi_ip}: allowlisted, may read the dashboard's /api/status")
            print("     (admin, once: netsh advfirewall firewall add rule name=\"IDS dashboard 5051\" dir=in"
                  f" action=allow protocol=TCP localport=5051 remoteip={hmi_ip})")
        if extras:
            print(f"[..] keeping extra allowlist entries: {', '.join(extras)}  (remove by hand if stale)")
        local.setdefault("network", {}).update(
            ids_host=ids_host,
            allowlist=[ids_host, *extras],  # ids_host always first, by construction
            sniff_interface=sniff_if,
        )
        if arduino:
            local.setdefault("serial", {}).setdefault("arduino", {})["port"] = arduino
        else:
            print("[..] no Arduino found -- leaving serial.arduino.port as is (physics checks will skip)")
        print(f"\n>>> Tell the attack laptop: the IDS laptop is {ids_host}  (gateway {ids_host}:{shared['gateway']['listen_port']})")
    else:
        ids_host = args.attack or _ask("IDS laptop's CURRENT IP (shown on its dashboard toggle)", None, False)
        if not _valid_ipv4(ids_host):
            print(f"[!!] {ids_host!r} is not an IPv4 address.")
            return 1
        local.setdefault("network", {})["ids_host"] = ids_host
        port = shared["gateway"]["listen_port"]
        if tcp_reachable(ids_host, port):
            print(f"[ok] the gateway answers at {ids_host}:{port}")
        else:
            print(f"[!!] nothing answers at {ids_host}:{port} yet -- is `python -m ids.run` running there, and is")
            print("     inbound TCP 5502 allowed in the IDS laptop's Windows Firewall (admin: netsh advfirewall")
            print(f"     firewall add rule name=\"SCADA gateway {port}\" dir=in action=allow protocol=TCP localport={port})?")

    _write_local(local)
    print(f"\nWrote {LOCAL_CONFIG_PATH}")
    print("Check it with:  python -m ids.doctor")
    return 0


if __name__ == "__main__":
    sys.exit(main())
