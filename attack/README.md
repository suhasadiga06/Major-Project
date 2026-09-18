# attack/

Attack traffic generators against the PLC target. Run from the Kali
laptop (or anywhere with network access to the PLC) -- they read
`ids/config.yaml`, same single source of truth as everything else, and never
take a target address as an argument.

Every script defaults to a dry run (prints what it would do, touches
nothing) unless you pass `--yes`. A couple of these physically actuate the
real SSR/motor -- read the warnings before adding `--yes`.

## `menu.py`

Single entry point for all six attacks below -- pick one by subcommand or
from an interactive numbered menu, instead of remembering each script's file
name. Delegates to each attack's own `main()`/`parse_args()` unchanged (just
swaps `sys.argv` before calling it), so every flag, safety gate, and dry-run
default documented below still applies exactly as-is -- nothing is
reimplemented here.

Scriptable, same flags as running the script directly:
```
python attack/menu.py unauthorized-write --state toggle --count 3 --interval 2 --yes
python attack/menu.py dos-flood --mode write-flood --yes
python attack/menu.py recon-scan --addr-range 20 --yes
python attack/menu.py replay --repeats 5 --interval 1 --yes
python attack/menu.py fdia-inject --register voltage --value 250 --yes
python attack/menu.py stealthy-creep --register temp --target 80 --duration 20 --yes
```

Interactive, with no subcommand:
```
python attack/menu.py
```
shows a numbered menu, then the chosen attack's own `--help`, then prompts
for the flags to pass -- so the menu can't drift out of sync with any
script's own arguments either.

## `lib.py`

Shared helpers: config loading, a connected `ModbusTcpClient`, and
`labelled_run()` -- best-effort `attack_runs` bookkeeping (see
`ids/store.py`'s schema) so a capture is self-labelling. Only works when
`data/ids.db` exists on the machine running the script -- i.e. when
you run it from the IDS laptop itself. Kali and the IDS laptop don't share a
filesystem, so a Kali-side run isn't auto-labelled; it prints a notice and
you correlate by timestamp instead, or run the script from the IDS laptop
for a properly labelled capture.

## `unauthorized_write.py`

Writes coil 0 (SSR_Control) directly over Modbus TCP -- the baseline
attack. Identical on the wire to a legitimate command; Stage 1 can only
catch it by source IP (`network.allowlist` in config.yaml) or, once other
stages exist, by physics mismatch. Run it from a host NOT in the allowlist
to actually exercise that check.

**Physically switches the real SSR/motor.** Requires `--yes`.

```
python attack/unauthorized_write.py --state on
python attack/unauthorized_write.py --state toggle --count 3 --interval 2 --yes
```

## `dos_flood.py`

Three modes, all against the configured PLC only:

- `read-flood` -- floods coil-0 reads to exceed `poll_rate_max_per_s`
  (network-only, doesn't touch the coil). Verified: ~150 reads/s achieved
  against the real PLC in a 2s test, well past the configured 50/s threshold.
- `conn-flood` -- opens many concurrent TCP connections to exceed
  `tcp_conns_max` (network-only). Verified: 15/15 connections opened and
  held against the real PLC.
- `write-flood` -- floods coil-0 writes to exceed `write_rate_max_per_s`.
  **Physically cycles the real SSR/motor** -- rate is hard-capped at 5/s in
  code regardless of what you ask for, to avoid actually wearing out the
  relay. Requires `--yes`; not yet run against real hardware (ask before
  running it).

```
python attack/dos_flood.py --mode read-flood --yes
python attack/dos_flood.py --mode conn-flood --connections 20 --yes
python attack/dos_flood.py --mode write-flood --yes   # physically cycles the SSR
```

Both flood attacks are ready to exercise Stage 4 (availability/heartbeat)
once that detector exists -- see `ids/README.md`.

## `label_remote_run.py`

Run on the IDS laptop, after a Kali-side run of `unauthorized_write.py` or
`dos_flood.py --mode write-flood` finishes, to record the attack window into
`data/ids.db`'s `attack_runs` table -- the thing Kali-side runs can't do
themselves (no shared filesystem/db, see `lib.py`'s note above). Note the
wall-clock start/end time on Kali, then:

```
python attack/label_remote_run.py unauthorized_write \
    --start 1758123456.0 --end 1758123468.5 \
    --notes "run from Kali, non-allowlisted host"
```

`ids/ml/dataset.py` labels frames by joining against `attack_runs`' windows
offline, so this works retroactively -- no need to re-run anything on the
IDS laptop first.
