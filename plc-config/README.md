# plc-config

OpenPLC v3 configuration for the SCADA IDS target (Raspberry Pi 3B v1.2, Modbus TCP :502).

## Program

`scada_target.st` — the working baseline target program. Confirmed end-to-end:
OpenPLC → GPIO14 → D4184 → SSR → motor, and via direct Modbus TCP `write_coil` to coil 0.

The program is intentionally minimal. `SSR_Control` is **never written by the PLC program** —
its value comes only from external Modbus TCP writes to coil 0 (the control script now, the
attack script later). That is the point of the target: nothing in the PLC's own logic
arbitrates who is allowed to set the SSR bit.

Task: single 20 ms cyclic task (50 Hz scan).

## Modbus address map (the contract for `ids/` and `attack/`)

| Modbus object   | IEC addr  | Name              | Access | Notes |
|-----------------|-----------|-------------------|--------|-------|
| Coil 0          | `%QX0.0`  | SSR_Control       | R/W    | BCM14 / physical pin 8 → D4184 MOSFET module → Fotek SSR-40DA → motor. The attack target. PLC program never writes it. |
| Holding reg 0   | `%QW0`    | Heartbeat         | R      | Free-running counter, 0 → 30000, +1 per 20 ms scan (~10 min wrap). Moving = runtime is scanning; frozen = do not trust anything else. |
| Holding reg 1   | `%QW1`    | Voltage_x10       | R/W    | FDIA target (see below) — volts * 10. Written by `ids/bridge.py`, corruptible by an attacker; never assigned by the PLC program. |
| Holding reg 2   | `%QW2`    | Current_x100      | R/W    | FDIA target — amps * 100. Same pattern as Voltage_x10. |
| Holding reg 3   | `%QW3`    | RPM_raw           | R/W    | FDIA target — rpm, unscaled. Same pattern. |
| Holding reg 4   | `%QW4`    | Temp_x10          | R/W    | FDIA target — deg C * 10. Same pattern. |
| Holding reg 5   | `%QW5`    | ApparentPower_x10 | R/W    | FDIA target — watts (V*I, no PF sensor) * 10. Same pattern. |

Coil/register numbering is standard OpenPLC: `%QX0.0` = coil 0, `%QW0` = holding register 0.
Confirm the Modbus **unit / slave ID** in the OpenPLC settings (default 1) and record it here.

### FDIA target (holding registers 1-5)

Per `docs/detection-design.md` Section 5: the real sensors are on the IDS laptop's private
serial lines, unreachable by a network attacker, so on their own they give FDIA nothing to
attack. `ids/bridge.py` mirrors the live Arduino-hub readings (voltage/current/rpm/temp, plus
an apparent-power estimate) into these five registers during normal operation, so the PLC
"reports" them over Modbus TCP like any other SCADA point — and an attacker can now corrupt
that copy (malicious Modbus write, or ARP-MITM). The IDS detects it because its own ground-truth
read is taken straight from the Arduino serial port, before the bridge ever touches it (Stage
6e); Stage 6c cross-checks the reported registers' own internal consistency (ApparentPower_x10
≈ Voltage_x10 × Current_x100, scaled) so a naive edit of only one register is also visible. This
is a declared testbed simplification (no second physical sensor set exists) — the same one the
design doc calls out; document it in the report.

The design doc's own language calls these "input registers," but true Modbus input registers
(function code 4) are read-only to any Modbus client — neither the bridge nor an attacker could
write to them. These are ordinary %QW holding registers instead (function codes 3/6/16,
read-write), the same pattern already established for `SSR_Control`.

### `%QW0` caveat — leave physical pin 12 unconnected

On the OpenPLC Raspberry Pi hardware layer, `%QW0` is holding register 0 **and** hardware PWM
on BCM18 / physical pin 12. The heartbeat counter therefore drives a constantly-changing PWM
duty cycle on pin 12. This is harmless only if nothing is wired to pin 12 — **do not connect
anything there.** If real PWM output is needed later, move `Heartbeat` to `%QW1` (still a valid
Modbus register, no pin attached).

## Loading on the Pi

OpenPLC web UI (`http://<pi-ip>:8080`, default creds `openplc` / `openplc` — left at default
deliberately, this is a target):

1. **Settings → Hardware**: layer = **Raspberry Pi**. This is what activates the GPIO map above.
2. **Settings**: enable the **Modbus TCP server** (port 502). Note the slave/unit ID.
3. **Settings**: enable **"Start OpenPLC in RUN mode"** on boot so it survives a power cycle.
4. **Programs**: upload `scada_target.st`, **compile on the Pi** (compiling on a laptop is
   not proof it compiles on the Pi), then **Start**.
5. Verify: `write_coil` to coil 0 toggles the SSR; holding register 0 is incrementing.

## Network — college WiFi (GAT-Connect), no hotspot

Peer-to-peer works on GAT-Connect (SSH and direct Modbus already confirmed), so there is no
client-isolation problem. The only issue is that the Pi's DHCP address can change on lease
renewal or reboot, which breaks the Stage 1 source-IP allowlist and the attack scripts'
hardcoded target.

Approach (no extra hardware, no hotspot):

1. **Single source of truth for addresses** — `ids/config.yaml` holds `PLC_IP`, `PLC_PORT`,
   `ALLOWLIST` (legit master + IDS host), `SERIAL_PZEM`, `SERIAL_ARDUINO`. The IDS **and**
   every attack script read this file. An IP change is a one-line edit.
2. **Attempt a static IP on the Pi** in `/etc/dhcpcd.conf`, high in the GAT-Connect subnet
   (e.g. `.200`+). If campus policy / MAC filtering rejects it, revert to DHCP — step 1 still
   absorbs the churn.
3. **Stable hostname** — set the Pi's hostname to `scada-plc`. If GAT-Connect passes
   mDNS, `scada-plc.local` resolves without the IP.
4. **Re-check each lab session** — on the Pi: `hostname -I` → update `ids/config.yaml`, commit.

**Current `PLC_IP`: `<TODO: fill in>`** (also in `ids/config.yaml` once that exists).

## PZEM-004T-100A (power sensing) — read by the IDS laptop, not the PLC

The PZEM is read **directly by the IDS laptop over USB-TTL**, not bridged through OpenPLC as a
Modbus RTU slave device. The IDS owns physics validation, so it owns the ground-truth power
measurement; routing through OpenPLC would add a second Modbus hop and more config for no
analytic benefit. If current/voltage ever need to be visible over Modbus TCP (e.g. an HMI
trend), the PZEM can be added as an OpenPLC slave device at that point.

### Physical wiring of the sensor path (why it is "independent")

All physics-validation sensors terminate at the **IDS laptop**, never at the Pi:

```
  PZEM-004T (I/V/P/PF) --UART--> USB-TTL CH340 --USB--> IDS laptop   (pymodbus RTU client)
  W104 speed (digital pulses) --D2--\
  DHT11 temp + humidity ------D4-----> Arduino Uno --USB--> IDS laptop  (pyserial, CSV)
  Pi (OpenPLC) -------------------- WiFi (GAT-Connect) --> IDS laptop NIC  (Modbus TCP :502)
```

The PZEM speaks Modbus — but **Modbus RTU over its own private serial cable**, which is a
different thing from the PLC's **Modbus TCP** on the shared network. Physically separate links
into the IDS laptop:

1. **PZEM serial** (USB-TTL): ground-truth current/voltage/power, ~1 Hz. Not on the network.
2. **Arduino serial** (USB): ground-truth motor speed (W104, ~10 Hz) + temperature (DHT11,
   ~0.5 Hz, ±2 °C — coarse). Plain CSV `millis,rpm,temp_c,humidity`, no Modbus. The Uno has
   only one hardware UART, so it does *not* also poll the PZEM — the PZEM keeps its own adapter.
3. **Network** (laptop NIC ↔ Pi): the Modbus TCP traffic the IDS sniffs/polls to learn the
   commanded coil state and the heartbeat.

The IDS correlates 1+2 (what the machine is *actually* doing) against 3 (what was *commanded*).
That comparison is the whole detection mechanism, and it works only because links 1 and 2 are
out of reach of an attacker who owns link 3. Speed/temp/current are also shown on the IDS's
own dashboard — the IDS operator view, separate from any SCADA/PLC HMI.

> Bench-test note: the PZEM is currently being brought up on the *Pi* + CH340 adapter just to
> get it responding at all. Its final home is the **IDS laptop's** USB port.
> Practical consequence: the IDS laptop must sit close enough to the motor bench to run the
> USB-TTL and Arduino cables (fine for a single-table lab setup).

## Protocol scope — Modbus first, IEC 104 outstation added (Tier A, 2026-10-12)

> Update: a separate IEC 104 outstation now exists in `outstation/` (single command, type 45, to coil 0). It is
> verified live on 2026-10-13 against this PLC and deployed on the Pi, writing through the Security Gateway (see
> `outstation/README.md`); IEC 104 detection and gateway enforcement on port 2404 are not built. The text below is the
> original reasoning and is kept for the record.

The full pipeline (target, IDS, attack scripts, physics validation) is built on **Modbus TCP
first**. IEC 60870-5-104 (Type 45 / C_SC_NA_1 single command) is a project goal but is
**deferred** until the Modbus pipeline works end-to-end:

- Modbus is sufficient to prove the IDS concept at the PLC level.
- OpenPLC's editor does not serve IEC 104 natively — it needs a separate outstation
  (e.g. lib60870 bridged to coil 0), which is real additional work.
- Whether 104 is in scope (models the control-centre ↔ substation layer) or out of scope
  (this is a PLC-level IDS) is a decision for the guide / EEE team, not a technical blocker.
