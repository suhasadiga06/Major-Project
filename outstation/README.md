# IEC 60870-5-104 outstation (Tier A)

OpenPLC serves Modbus TCP only. Substations speak IEC 60870-5-104, so this folder adds a small **outstation**: a
separate process that accepts IEC 104 **single commands (type 45, `C_SC_NA_1`)** from a control centre and
re-issues them to the PLC as a Modbus write of **coil 0** (`SSR_Control`).

```
control centre ──IEC 104 :2404──▶ outstation ──Modbus :502──▶ OpenPLC ──GPIO14──▶ D4184 ──▶ SSR ──▶ motor
 (iec104_client)                  (this folder)               coil 0
```

The relay still switches **through OpenPLC**, never by a bypass, so the commanded-versus-observed physics check
(Stage 6) applies to an IEC 104 command exactly as it does to a Modbus one. Nothing in `ids/` was changed.

## Information objects

| Object | IOA | Type | Meaning |
|---|---|---|---|
| Single command | 100 | `C_SC_NA_1` (45) | ON / OFF, written to PLC coil 0 |
| Single-point status | 1 | `M_SP_NA_1` (1) | the PLC's actual coil 0 state, sent spontaneously on change and on general interrogation |

Common address 1, port 2404. All of these are command-line options (`--ca`, `--ioa-cmd`, `--ioa-state`, `--port`).

## Run it

```bash
pip install c104                 # also in requirements.txt (pymodbus is already installed)

# no PLC, no motor: an in-memory coil (use this for every test and demo rehearsal)
python -m outstation.iec104_outstation --backend sim --listen-ip 127.0.0.1

# the real PLC (plc.ip / unit_id / coil from ids/config.yaml; override with --plc-host).
# Direct to port 502 like this BYPASSES the Security Gateway -- see "Writing through the Security Gateway" below.
python -m outstation.iec104_outstation --allow <control-centre IP>
```

Control centre (a second terminal, or another laptop):

```bash
python -m outstation.iec104_client status --host 127.0.0.1
python -m outstation.iec104_client off    --host 127.0.0.1
python -m outstation.iec104_client on     --host 127.0.0.1 --yes     # --yes is required: ON starts the motor
```

`on` without `--yes` refuses to run. Do not send ON to an outstation wired to the real PLC without the motor
owner's go-ahead.

## Checklist for the first live run (needs the Pi)

```bash
python -m outstation.doctor --plc-host <Pi IP>      # read-only: c104 present, PLC reachable, coil 0 READ, port 2404 free
python -m outstation.iec104_outstation --listen-ip 127.0.0.1 --allow 127.0.0.1    # outstation on the laptop, PLC over Modbus
python -m outstation.iec104_client status --host 127.0.0.1                        # read-only
python -m outstation.iec104_client off    --host 127.0.0.1                        # then, with the owner's go-ahead only:
python -m outstation.iec104_client on     --host 127.0.0.1 --yes
```

To run it on the Pi instead, `bash outstation/setup_pi.sh` installs the dependencies (tested on the Pi 2026-10-13)
and runs the doctor locally; then start it with `outstation/run_outstation.sh` (through the gateway, see below).

## Behaviour of the outstation

* **Command interlock** (`--min-interval-s`, default 1.0): a second command inside the interval gets a *negative
  confirmation* and is not forwarded. The SSR has no RC snubber (see CLAUDE.md), so this stops an IEC 104 flood
  from cycling the relay as fast as the wire allows. `0` disables it.
* **Source allowlist** (`--allow IP ...`): other hosts are refused at TCP accept time. The default is "any", with a
  warning in the log; give the control centre's address whenever the outstation is reachable by anyone else.
* **Select-before-operate** (`--select-before-operate`): the command executes only after a SELECT for the same
  IOA; a direct EXECUTE is refused. The client's `--select` flag does this.
* **Logging:** one line per connection, SELECT, EXECUTE (with its outcome) and state change.
* An unknown IOA or station address is logged as an unexpected message and nothing is forwarded to the PLC.

## Tests

```bash
python -m pytest outstation/test_outstation.py -q
```

Eight loopback tests with an in-memory coil (no PLC, no motor): ON/OFF and state reporting, the interlock,
select-before-operate (accepted and refused cases), the allowlist (refused and accepted), an unknown IOA and a
wrong station address. `c104`'s start-up occasionally loses the first STARTDT frame; `iec104_client.py` re-sends
it, which is why a run can take a second longer.

## Where to run it

* **On the Pi, next to OpenPLC** (the realistic place, and where it is deployed). First tested direct to OpenPLC
  (`--plc-host 127.0.0.1`); the deployed setup now writes through the gateway instead (next section). Tested on a 64-bit
  Raspberry Pi running Debian 13 with Python 3.13 (`aarch64`, prebuilt wheel, no compiling). The repository is private
  and the Pi has no GitHub login, so the files were sent over SSH:
  `git archive --format=tar <branch> outstation ids/__init__.py ids/config.py ids/config.yaml requirements.txt | ssh scada@<Pi> 'mkdir -p ~/scada-iec104 && tar -x -C ~/scada-iec104'`,
  then `bash outstation/setup_pi.sh` on the Pi, then start it detached with
  `PYTHONUNBUFFERED=1 setsid nohup python -m outstation.iec104_outstation --plc-host 127.0.0.1 --allow <IDS laptop IP> 127.0.0.1 > outstation.log 2>&1 < /dev/null &`.
  It does not survive a Pi reboot unless the boot entry below is installed.

### Writing through the Security Gateway (what is deployed) and starting at boot

Run directly against OpenPLC (`--plc-host 127.0.0.1`), the outstation **bypasses the Security Gateway**: its writes
never reach the gateway, so Rule A (allowlist), Rule C (replay) and Rule L (physics lockdown) would not apply to IEC
104 commands. The deployed setup therefore points it at the gateway on the IDS laptop instead:
`--plc-host <IDS laptop IP> --plc-port 5502`. Verified live (OFF commands only, so the motor could not start):
gateway OFF gives a positive confirmation; gateway ON with the Pi not on `network.allowlist` is refused (Rule A);
gateway ON with lockdown latched is refused (Rule L). To let IEC 104 commands through when the gateway is ON, add
the Pi's address to `network.allowlist` in the IDS laptop's `ids/config.local.yaml` and restart `ids.run`. If the IDS
laptop is off, IEC 104 commands are refused and nothing reaches the PLC. `outstation/run_outstation.sh` starts it with
those settings (override with `GATEWAY_HOST`/`GATEWAY_PORT`/`ALLOW`; `GATEWAY_HOST=127.0.0.1 GATEWAY_PORT=502` is the
direct, gateway-bypassing mode).

Start at boot without `sudo` (user crontab; the 45 s delay lets OpenPLC come up first):

```bash
( crontab -l 2>/dev/null | grep -v run_outstation.sh ; echo '@reboot sleep 45 && /bin/bash /home/scada/scada-iec104/outstation/run_outstation.sh' ) | crontab -
```

`run_outstation.sh` defaults `GATEWAY_HOST` and `ALLOW` to the IDS laptop's tailnet IP (100.111.93.79). If that
laptop's address changes, edit the defaults on the Pi or set the variables in the crontab line.

* **32-bit ARM:** `c104` publishes wheels for 64-bit ARM, Windows and x86-64 **but not 32-bit ARM**. Check `uname -m` on the Pi: `aarch64` installs with pip;
  `armv7l` has to build from source (`sudo apt install cmake build-essential python3-dev`, then `pip install c104`),
  which works but is slow on a Pi 3. Open TCP 2404 in the Pi's firewall if one is active.
* **On the IDS laptop** (works today, no Pi changes): run it with the defaults. It is still a separate outstation
  process bridged to coil 0 over Modbus. Allow inbound TCP 2404 in Windows Firewall for other hosts.

The passive sniffer filters `tcp port 502`, so it does not see IEC 104 traffic, and the Security Gateway proxies
Modbus only. IEC 104 detection and enforcement (a parser for port 2404, a 2404 gateway) is the next tier and is not
built: until then an IEC 104 command is policed by the outstation's own allowlist and interlock, and its physical
effect is checked by Stage 6.

## Known limits

* Restarting the outstation on the same port within a minute can fail to bind on Windows (TCP TIME_WAIT); wait or
  pick another port.
* The library sends no negative reply for a command to an unknown station address, so the client may report
  success for a mis-addressed command; nothing is forwarded to the PLC, and the client prints the coil state the
  outstation reports after every command so the true result is visible.
* Verified live on 2026-10-13 (outstation on the IDS laptop, PLC over Modbus, IDS running): `status`, `off`, then `on` and `off`
  each got a positive confirmation, coil 0 was read back over Modbus, and the motor started (2.11 A inrush, ~0.75 A,
  ~16,650 RPM) and stopped. Two earlier runs showed no motor current because of a rig power fault, which Stage 6
  correctly flagged as `state_mismatch_current`. IDS findings: Stages 1/2/3/5 stay silent; Stage 6 gives a brief
  `fdia_*_mismatch` burst 1.1-1.6 s after the ON edge (mirror lag during spin-up; the Modbus/HMI start does the same);
  Stage 4 raises `connection_flood` while the outstation holds its Modbus connection (it takes the port-502 connection
  count from 6 to 7, above `tcp_conns_max`). Deployed on the Pi on 2026-10-13 and tested from the IDS laptop (`python -m outstation.iec104_client ... --host <Pi IP>`):
  ON/OFF started and stopped the motor (2.21 A inrush, ~0.74 A, ~16,700 RPM) with all seven IDS stages OK throughout.
  Running there (direct to OpenPLC) removed the Stage 4 `connection_flood` (the outstation's Modbus connection was local
  to the Pi; through the gateway, the gateway's own port-502 connection replaces it -- not re-measured) and
  the Stage 6 spin-up blip did not recur (it appeared on 2 of 3 starts, so it is intermittent mirror lag, not
  protocol-related).
