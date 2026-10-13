# attack/

Attack traffic generators against the PLC target. Run from the Kali
laptop (or anywhere with network access to the PLC) -- they read
`ids/config.yaml`, same single source of truth as everything else, and never
take a target address as an argument.

Every script defaults to a dry run (prints what it would do, touches
nothing) unless you pass `--yes`. A couple of these physically actuate the
real SSR/motor -- read the warnings before adding `--yes`.

## `menu.py`

Single entry point for all five attacks below -- pick one by subcommand or
from an interactive numbered menu, instead of remembering each script's file
name. Delegates to each attack's own `main()`/`parse_args()` unchanged (just
swaps `sys.argv` before calling it), so every flag, safety gate, and dry-run
default documented below still applies exactly as-is -- nothing is
reimplemented here.

Scriptable, same flags as running the script directly:
```
python attack/menu.py unauthorized-write --state toggle --count 3 --interval 2 --yes
python attack/menu.py write-flood --duration 5 --yes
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

Floods coil-0 writes to exceed `write_rate_max_per_s`, against the
configured PLC only. **Physically cycles the real SSR/motor** -- rate is
hard-capped at 5/s in code regardless of what you ask for, to avoid
actually wearing out the relay. Requires `--yes`.

```
python attack/dos_flood.py --duration 5 --yes   # physically cycles the SSR
```

Exercises Stage 4 (availability) and Stage 5 (rapid toggling) -- verified
live, repeatedly.

`read-flood` and `conn-flood` modes were removed (2026-09-18): both are
network-only attacks that depend on the passive sniffer seeing an external
host's traffic on the wire. This testbed's network topology can't
reliably guarantee that from Kali's position -- no mirrored switch port
(see CLAUDE.md's networking notes). Confirmed this is a topology limit, not
a detector bug: Stage 1/4/5 all fired correctly, instantly, against
identical traffic run from the IDS laptop itself. `recon_scan.py` was
removed for the same reason (it only exercised Stage 1 via the sniffer).

## `campaign.py` -- one-shot training campaign

Runs the three trainable attack types (`fdia_inject`, `stealthy_creep`,
`replay`) back to back, varied across registers, magnitudes, rates and
intervals -- the variety Stage 7's hold-out needs. It drives the real attack
scripts as subprocesses, so every run self-labels exactly as a manual run
would (to `remote_runs.jsonl` on Kali, or straight to `data/ids.db` on the IDS
laptop).

```
python attack/campaign.py                 # preview the plan, run nothing
python attack/campaign.py --go            # run it (~17 min, 2 passes)
python attack/campaign.py --quick --go    # 1 pass (~9 min)
python attack/campaign.py --only fdia --go
```

Before `--go`: `ids.run` is recording, the **Security Gateway is OFF** (ON
would block this non-allowlisted host at Rule A, so no attack would land), and
you noted the IDS-minus-Kali clock offset. The motor can stay OFF -- none of
these three need it. `unauthorized_write`/`dos_write_flood` are deliberately
excluded (they cycle the motor and are not trained on); run those by hand via
`menu.py`. Afterwards, import with `label_remote_run.py --from-file` below.

## `label_remote_run.py`

**Preferred (since 2026-10-13):** on Kali, every attack script appends each
run to `attack/remote_runs.jsonl` automatically (no database there). Copy that
file to the IDS laptop and import it in one go:

```
python attack/label_remote_run.py --from-file remote_runs.jsonl --offset <IDS minus Kali clock, s> --dry-run
python attack/label_remote_run.py --from-file remote_runs.jsonl --offset <same>
```

Already-imported runs are skipped. The manual form below is for runs with
no log (e.g. the 2026-10-06 session).

Run on the IDS laptop, after any Kali-side attack run finishes, to record the attack window into
`data/ids.db`'s `attack_runs` table -- the thing Kali-side runs can't do
themselves (no shared filesystem/db, see `lib.py`'s note above). Note the
wall-clock start/end time on Kali, then:

```
python attack/label_remote_run.py unauthorized_write \
    --start 1758123456.0 --end 1758123468.5 \
    --param source=kali --notes "run from Kali, non-allowlisted host"
```

`--start`/`--end` are epoch seconds on the IDS laptop's clock: correct for
any Kali-vs-IDS clock offset first. For `unauthorized_write` and
`dos_write_flood`, `--param source=kali` is REQUIRED -- without it
`ids/ml/dataset.py` treats the run as a same-laptop run and leaves its
frames labelled `normal` (both labels are excluded from training anyway).
The script does not check for duplicates: running it twice inserts two
rows. Re-snapshot `dataset/` afterwards (`dataset/README.md`).

`ids/ml/dataset.py` labels frames by joining against `attack_runs`' windows
offline, so this works retroactively -- no need to re-run anything on the
IDS laptop first.
