"""Single entry point for every attack/ script -- pick one by subcommand or
from an interactive menu, instead of remembering each script's file name.

Delegates to each attack's own main()/parse_args() UNCHANGED (temporarily
swaps sys.argv so that script's own argparse runs exactly as it would if
invoked directly) -- no attack logic is duplicated here, so nothing can
drift from what's already tested and documented in attack/README.md. Every
safety gate (dry-run by default, --yes required for anything that touches
the real PLC) still applies exactly as before; this is a dispatcher, not a
replacement.

Scriptable (same flags as running the script directly):
    python attack/menu.py unauthorized-write --state toggle --count 3 --interval 2 --yes
    python attack/menu.py dos-flood --mode write-flood --yes
    python attack/menu.py recon-scan --addr-range 20 --yes
    python attack/menu.py replay --repeats 5 --interval 1 --yes
    python attack/menu.py fdia-inject --register voltage --value 250 --yes
    python attack/menu.py stealthy-creep --register temp --target 80 --duration 20 --yes

Interactive (no subcommand given): shows a numbered menu, then that attack's
own --help text, then prompts for the flags to pass -- so this can't get out
of sync with each script's own arguments either.
"""
from __future__ import annotations

import shlex
import sys
from importlib import import_module

_ATTACKS = {
    "unauthorized-write": ("unauthorized_write", "baseline coil-0 write -- physically switches the real SSR/motor"),
    "dos-flood": ("dos_flood", "read-flood / write-flood / conn-flood availability attacks"),
    "recon-scan": ("recon_scan", "sweep register/coil addresses the target doesn't use"),
    "replay": ("replay", "resend a captured legitimate request verbatim"),
    "fdia-inject": ("fdia_inject", "corrupt an FDIA-mirror holding register directly"),
    "stealthy-creep": ("stealthy_creep", "slowly drift a mirror register toward a fake value"),
}


def _dispatch(name: str, argv: list[str]) -> int:
    module_name, _ = _ATTACKS[name]
    module = import_module(module_name)
    old_argv = sys.argv
    sys.argv = [module_name, *argv]
    try:
        return module.main()
    finally:
        sys.argv = old_argv


def _print_menu() -> None:
    print("Select an attack to run:\n")
    for i, (name, (_, summary)) in enumerate(_ATTACKS.items(), start=1):
        print(f"  {i}) {name:<18} {summary}")
    print()


def _interactive() -> int:
    _print_menu()
    names = list(_ATTACKS)
    choice = input(f"Choice [1-{len(names)}]: ").strip()
    try:
        name = names[int(choice) - 1]
    except (ValueError, IndexError):
        print(f"Invalid choice: {choice!r}", file=sys.stderr)
        return 1

    module_name, _ = _ATTACKS[name]
    module = import_module(module_name)
    print()

    # Show that attack's own --help (built fresh from its live parser, so
    # it can't go stale relative to this dispatcher).
    old_argv = sys.argv
    sys.argv = [module_name, "--help"]
    try:
        module.parse_args()
    except SystemExit:
        pass
    finally:
        sys.argv = old_argv

    print(f"\nEnter flags for {name} (blank = dry run with defaults; include --yes to actually run it):")
    raw = input("> ").strip()
    return _dispatch(name, shlex.split(raw))


def main() -> int:
    argv = sys.argv[1:]
    if not argv:
        return _interactive()

    name, rest = argv[0], argv[1:]
    if name in ("-h", "--help") or name not in _ATTACKS:
        if name not in ("-h", "--help"):
            print(f"Unknown attack: {name!r}\n", file=sys.stderr)
        print(__doc__)
        print("Available attacks:\n")
        _print_menu()
        return 0 if name in ("-h", "--help") else 1

    return _dispatch(name, rest)


if __name__ == "__main__":
    sys.exit(main())
