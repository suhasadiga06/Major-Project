"""Write-flood DoS attack -- exercises Stage 4 (availability). Targets ONLY
the PLC address from ids/config.yaml -- there is no way to point this at
another host, deliberately, since this is meant to test your own testbed,
not anything else on GAT-Connect.

Writes coil 0 repeatedly, to blow past `write_rate_max_per_s`
(config.yaml, currently 5/s). This physically cycles the real SSR/motor --
rate is HARD-CAPPED at 5/s regardless of what you ask for, to avoid
actually wearing out the relay.

read-flood and conn-flood modes were removed (2026-09-18): both depend on
the passive sniffer seeing an external host's traffic on the wire, which
this testbed's network topology can't reliably guarantee outside the IDS
laptop's own segment (no mirrored switch port -- see CLAUDE.md). Confirmed
correct via a controlled same-laptop test (Stage 5's replay check fired
instantly against identical traffic), so the removal is about live-testing
reliability from Kali, not a detector bug.

Bounded by default (5s) so a mistyped command doesn't hammer the Pi
indefinitely. Increase --duration deliberately once you know what you're
testing for.

    python attack/dos_flood.py --duration 5 --yes   # physically cycles the SSR
"""
from __future__ import annotations

import argparse
import sys
import time

from lib import is_gateway_block, labelled_run, load_config, plc_client

_WRITE_FLOOD_MAX_HZ = 5.0  # hard cap -- see module docstring


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--duration", type=float, default=5.0, help="seconds to run")
    p.add_argument("--yes", action="store_true",
                    help="actually run against the real PLC -- without this, dry-run only")
    return p.parse_args()


def write_flood(cfg: dict, duration: float) -> None:
    plc = cfg["plc"]
    client, _ = plc_client(cfg)
    period = 1.0 / _WRITE_FLOOD_MAX_HZ
    sent = blocked = 0
    state = False
    t0 = time.monotonic()
    try:
        while time.monotonic() - t0 < duration:
            state = not state
            result = client.write_coil(plc["coil_ssr"], state, device_id=plc["unit_id"])
            sent += 1
            if is_gateway_block(result):
                blocked += 1
            time.sleep(period)
    finally:
        client.write_coil(plc["coil_ssr"], False, device_id=plc["unit_id"])  # leave it off
        client.close()
    elapsed = time.monotonic() - t0
    landed = sent - blocked
    print(f"write-flood: {sent} writes in {elapsed:.1f}s (capped at {_WRITE_FLOOD_MAX_HZ}/s), "
          f"{landed} reached the PLC, {blocked} BLOCKED BY SECURITY GATEWAY, coil left OFF")


def main() -> int:
    args = parse_args()
    cfg = load_config()
    plc = cfg["plc"]

    if not args.yes:
        print(f"DRY RUN -- would write-flood {plc['ip']}:{plc['port']} for {args.duration}s")
        print(f"  (write rate hard-capped at {_WRITE_FLOOD_MAX_HZ}/s -- physically cycles the SSR)")
        print("Pass --yes to actually run this against the hardware.")
        return 0

    with labelled_run("dos_write_flood", params=vars(args)):
        write_flood(cfg, args.duration)
    return 0


if __name__ == "__main__":
    sys.exit(main())
