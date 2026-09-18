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
    python attack/menu.py write-flood --duration 5 --yes
    python attack/menu.py replay --repeats 5 --interval 1 --yes
    python attack/menu.py fdia-inject --register voltage --value 250 --yes
    python attack/menu.py stealthy-creep --register temp --target 80 --duration 20 --yes

recon-scan, dos-flood's read-flood, and dos-flood's conn-flood were removed
(2026-09-18): all three depend on the passive sniffer seeing an external
host's traffic on the wire, which this testbed's network topology can't
reliably guarantee from Kali (no mirrored switch port -- see CLAUDE.md).
Not a detector bug -- confirmed live that Stage 1/4/5 fire correctly against
identical same-laptop traffic. dos_flood.py now only does write-flood.

Interactive (no subcommand given): shows a numbered menu, then that attack's
own --help text, then prompts for the flags to pass -- so this can't get out
of sync with each script's own arguments either. Returns to the menu after
each attack (or a bad-flags error) instead of exiting, so a full run-through
of every attack type doesn't mean re-launching this script each time. Ctrl+C
or an empty/'q' choice exits.
"""
from __future__ import annotations

import shlex
import sys
from importlib import import_module

_ATTACKS = {
    "unauthorized-write": ("unauthorized_write", "baseline coil-0 write -- physically switches the real SSR/motor"),
    "write-flood": ("dos_flood", "flood coil-0 writes -- physically cycles the real SSR/motor"),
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


def _run_one_interactive() -> None:
    """One menu cycle: pick an attack, show its --help, run it. Raises
    only for a deliberate quit (StopIteration) -- everything else (bad
    choice, bad flags, a connection error) is caught and reported so the
    menu loop in _interactive() keeps going instead of dying mid run-through."""
    names = list(_ATTACKS)
    choice = input(f"Choice [1-{len(names)}, or q to quit]: ").strip()
    if choice.lower() in ("q", "quit", "exit", ""):
        raise StopIteration

    try:
        name = names[int(choice) - 1]
    except (ValueError, IndexError):
        print(f"Invalid choice: {choice!r}\n", file=sys.stderr)
        return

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
    try:
        _dispatch(name, shlex.split(raw))
    except SystemExit as e:
        if e.code not in (0, None):
            print(f"\n(exited with code {e.code} -- likely a flag error; see usage above)", file=sys.stderr)
    except Exception as e:  # noqa: BLE001 -- e.g. a PLC connection error; keep the menu alive either way
        print(f"\n(attack raised {type(e).__name__}: {e})", file=sys.stderr)


def _interactive() -> int:
    while True:
        _print_menu()
        try:
            _run_one_interactive()
        except StopIteration:
            return 0
        except KeyboardInterrupt:
            print()
            return 0
        print("\n" + "-" * 60 + "\n")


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
