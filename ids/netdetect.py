"""Detect THIS machine's network / serial facts -- shared by `ids.netfix` (which
writes them), `ids.doctor` (which checks them) and `ids.run` (which warns at
startup). Stdlib + the scapy / pyserial the IDS already depends on; no new
packages, no admin rights, no parsing of `ipconfig` text.
"""
from __future__ import annotations

import socket


def outbound_ip(dest_ip: str) -> str | None:
    """The local IP the OS would use to reach `dest_ip` -- i.e. this laptop's
    address on whichever adapter (Ethernet or Wi-Fi) actually routes there.
    A UDP connect() only selects a route; no packet is sent."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.settimeout(2)
        s.connect((dest_ip, 9))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def local_ipv4s() -> list[str]:
    """Every non-loopback IPv4 address this machine holds right now."""
    ips: set[str] = set()
    for iface in _scapy_interfaces():
        for ip in iface.get("ips") or []:
            if _is_ipv4(ip) and not ip.startswith(("127.", "169.254.")):
                ips.add(ip)
    if not ips:  # scapy unavailable: fall back to the resolver
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                if info[4][0] != "127.0.0.1":
                    ips.add(info[4][0])
        except OSError:
            pass
    return sorted(ips)


def _is_ipv4(ip: str) -> bool:
    parts = ip.split(".")
    return len(parts) == 4 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts)


def _scapy_interfaces() -> list[dict]:
    """[{'name': 'Wi-Fi', 'ips': ['fe80::..', '172.16.10.217']}, ...]"""
    try:
        from scapy.arch.windows import get_windows_if_list
        return list(get_windows_if_list())
    except Exception:
        pass
    try:  # Linux / macOS
        from scapy.all import get_if_addr, get_if_list
        return [{"name": n, "ips": [get_if_addr(n)]} for n in get_if_list()]
    except Exception:
        return []


def interface_names() -> list[str]:
    return [i["name"] for i in _scapy_interfaces()]


def interface_for_ip(ip: str) -> str | None:
    """Name of the adapter that holds `ip` (what network.sniff_interface must be)."""
    for iface in _scapy_interfaces():
        if ip in (iface.get("ips") or []):
            return iface.get("name")
    return None


def interface_ips(name: str) -> list[str]:
    for iface in _scapy_interfaces():
        if iface.get("name") == name:
            return [ip for ip in (iface.get("ips") or []) if _is_ipv4(ip)]
    return []


def find_arduino_port() -> str | None:
    """The Arduino's serial port: a real Arduino VID first, then any USB-serial
    chip, never a Bluetooth virtual COM port."""
    try:
        import serial.tools.list_ports as lp
    except ImportError:
        return None
    ports = list(lp.comports())
    for p in ports:
        if p.vid == 0x2341 or "arduino" in (p.description or "").lower():
            return p.device
    for p in ports:
        desc = (p.description or "").lower()
        if "bluetooth" not in desc and (p.vid is not None or "usb" in desc or "ch340" in desc):
            return p.device
    return None


def tcp_reachable(ip: str, port: int, timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def network_problems(cfg: dict) -> list[str]:
    """Plain-English reasons this IDS laptop's config no longer matches reality.
    Empty list = fine. Used for the startup warning in `ids.run`."""
    problems: list[str] = []
    net = cfg["network"]
    ids_host = net["ids_host"]
    local = local_ipv4s()

    if ids_host == "REPLACE_ME" or net["sniff_interface"] == "REPLACE_ME":
        problems.append("NETWORK CONFIG IS UNSET: this laptop has no ids/config.local.yaml yet.")
    elif ids_host not in local:
        problems.append(
            f"NETWORK CONFIG IS STALE: network.ids_host={ids_host!r} is not an address this laptop has "
            f"({', '.join(local) or 'none found'}). The gateway would reject this laptop's own writes."
        )
    if ids_host not in net["allowlist"]:
        problems.append(f"network.ids_host {ids_host!r} is not in network.allowlist -- the gateway would block this laptop.")

    iface = net["sniff_interface"]
    names = interface_names()
    if names and iface != "REPLACE_ME":
        if iface not in names:
            problems.append(
                f"SNIFFER IS ON THE WRONG ADAPTER: sniff_interface={iface!r} does not exist here "
                f"(have: {', '.join(names)}); Stages 1/4/5 would see no traffic."
            )
        elif ids_host in local and ids_host not in interface_ips(iface):
            problems.append(
                f"SNIFFER IS ON THE WRONG ADAPTER: {iface!r} does not hold {ids_host}, so it is not the "
                f"adapter carrying PLC traffic (that is {interface_for_ip(ids_host)!r}); "
                "Stages 1/4/5 would see no traffic."
            )
    return problems
