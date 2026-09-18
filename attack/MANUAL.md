# Attack testing -- simple manual

## Before you start

- **IDS laptop**: `python -m ids.run` must be running.
- **IDS laptop**: open the dashboard in a browser, **before** running any attack:
  `http://localhost:5051` (or `http://<ids-laptop-ip>:5051` from another device on the network).
- **Kali**: `cd ~/Desktop/Major-Project && git pull && source .venv/bin/activate`
- **Motor**: leave it off. You don't need to start it manually for anything below --
  two of the attacks turn it on/off themselves, the rest never touch it.

## How to run one

```
python attack/menu.py
```
Pick a number, paste the flags from the table below at the prompt, press Enter.
It returns to the menu afterward -- keep going down the list without relaunching.

Leave off `--yes` first if you want to preview safely (prints what it would do,
touches nothing). Add `--yes` to actually run it for real.

## The 5 attacks

| # | Menu pick | Flags to paste | Touches motor? | Should the dashboard show an alert? |
|---|---|---|---|---|
| 1 | replay | `--repeats 5 --interval 1 --yes` | No | **Yes** -- Stage 5 |
| 2 | fdia-inject | `--register voltage --value 250 --hold 2 --yes` | No | **Yes** -- Stage 6 |
| 3 | write-flood | `--duration 5 --yes` | **Yes**, rapid on/off for 5s | **Yes** -- Stage 5 |
| 4 | unauthorized-write | `--state toggle --count 3 --interval 2 --yes` | **Yes**, 3 slow toggles | **No** -- this is correct, see below |
| 5 | stealthy-creep | `--register temp --target 80 --duration 20 --yes` | No | **No** -- this is correct, see below |

`recon-scan` and the `read-flood`/`conn-flood` modes of `dos_flood.py` were
removed (2026-09-18). All three are network-only attacks that depend on the
passive sniffer seeing an external host's traffic on the wire -- something
this testbed's network topology can't reliably guarantee from Kali (no
mirrored switch port). Confirmed this is a topology limit, not a bug: the
same attacks fire Stage 1/4/5 correctly and instantly when run from the IDS
laptop itself. See CLAUDE.md for the full writeup.

## Why #4 and #5 are SUPPOSED to look quiet

These two attacks exist specifically to test whether the IDS can be evaded --
"no alert" from them is the attack working as designed, not the IDS failing.

- **#4 unauthorized-write**: a slow, deliberate toggle looks byte-for-byte
  identical to a legitimate command from the HMI. The only way to tell it
  apart is by checking WHO sent it (which machine's IP), and this testbed's
  network setup can't see that check through from Kali's position. To confirm
  it actually ran: watch the motor physically react, or watch the dashboard's
  live coil/motor-state indicator flip.
- **#5 stealthy-creep**: deliberately drifts a sensor value slowly so it never
  crosses a threshold fast enough to trip Stages 1-6. To confirm it actually
  ran: watch the live temperature number on the dashboard slowly climb toward
  80 over the 20 seconds. (There's a 7th detection layer, an ML classifier,
  that can sometimes spot this one quietly in the background -- but it isn't
  switched on to raise real alerts yet, so don't expect to see one.)

## Checklist for each attack

1. Dashboard already open on the IDS laptop.
2. Run the attack from Kali.
3. Watch the dashboard for ~5 seconds.
4. Compare against the table above -- alert appeared where expected, or quiet
   where expected (#4/#5). Either outcome, matching the table, means it's working.
5. Move to the next one.
