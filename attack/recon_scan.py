"""Reconnaissance / register enumeration -- the "attacker probing the target
before doing anything else" attack from docs/detection-design.md's attack
suite table. Sweeps function codes and addresses this target does NOT use,
to see what's there. Entirely read-only and safe -- never writes anything,
never touches the SSR/motor.

Exercises Stage 1 (network_policy): every probe outside the real map (coil
plc.coil_ssr; holding registers plc.hr_heartbeat + the five FDIA-mirror
registers, see plc-config/README.md) is bad_fc_pkts or bad_addr_pkts.
Deliberately noisy and fast -- real reconnaissance looks like a burst of
policy violations from one source, not a single one.

    python attack/recon_scan.py --yes
"""
from __future__ import annotations

import argparse
import sys
import time

from lib import labelled_run, load_config, plc_client


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--addr-range", type=int, default=20, help="sweep register/coil addresses 0..N")
    p.add_argument("--delay", type=float, default=0.02, help="seconds between probes")
    p.add_argument("--yes", action="store_true",
                    help="actually run against the real PLC -- without this, dry-run only")
    return p.parse_args()


def scan(plc: dict, addr_range: int, delay: float) -> None:
    client, _ = plc_client({"plc": plc})
    sent = 0
    try:
        # FC2 (read discrete inputs) -- no valid target on this map at all
        for addr in range(addr_range):
            client.read_discrete_inputs(addr, count=1, device_id=plc["unit_id"])
            sent += 1
            time.sleep(delay)
        # FC3 (read holding registers) swept past the real register span --
        # legitimate reads stay inside it (see sniffer.py's reg_read_span)
        for addr in range(addr_range):
            client.read_holding_registers(addr, count=1, device_id=plc["unit_id"])
            sent += 1
            time.sleep(delay)
        # FC1 (read coils) swept past the one real coil
        for addr in range(addr_range):
            client.read_coils(addr, count=1, device_id=plc["unit_id"])
            sent += 1
            time.sleep(delay)
    finally:
        client.close()
    print(f"recon-scan: {sent} probes sent across FC1/FC2/FC3, addresses 0..{addr_range - 1}")


def main() -> int:
    args = parse_args()
    cfg = load_config()
    plc = cfg["plc"]

    if not args.yes:
        print(f"DRY RUN -- would sweep {args.addr_range * 3} probes (FC1/2/3, addr 0..{args.addr_range - 1}) "
              f"against {plc['ip']}:{plc['port']}")
        print("Pass --yes to actually run this against the hardware. Read-only, never touches the SSR/motor.")
        return 0

    with labelled_run("recon_scan", params=vars(args)):
        scan(plc, args.addr_range, args.delay)
    return 0


if __name__ == "__main__":
    sys.exit(main())
