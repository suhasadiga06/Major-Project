# SCADA IDS — Wiring & Connections Reference

Every physical electrical connection used in the testbed: the high-voltage AC circuit that
switches and measures the motor, and the low-voltage DC circuits that control the switch and
carry sensor signals. Each table also states *why* that particular connection was made the way
it was, especially where the choice is non-obvious or was arrived at after an earlier attempt
failed. For component-level "what/why was this part chosen" reasoning see
[PROJECT-GUIDE.md §3](PROJECT-GUIDE.md#3-hardware-components); this document is the wiring
itself — every wire, terminal, and pin.

> **Safety note.** Section 1 carries mains AC (230V) and is lethal if mishandled. Everything in
> Sections 2–3 is low-voltage DC (3.3–5V logic and sensor signals) and is safe to handle, but
> several of those parts (ACS712, ZMPT101B, the SSR itself) exist specifically to keep the AC
> side and the DC/logic side galvanically separate — see §4. Do not bridge a ground or signal
> line across that boundary without checking §4 first.

---

## 1. High-voltage circuit — AC mains, protection, SSR, and motor

This is the physical process being protected/attacked, and the only part of the rig carrying
mains voltage. This section reflects the **as-built** circuit, confirmed against the team's
original design sketch (2026-09-16) — see the note at the end of this section on what was on
that sketch but was *not* actually built, since the two are easy to conflate if you're reading
the sketch directly.

| From | To | Carries | Why |
|---|---|---|---|
| Mains Live/Neutral | RCCB input | 230V AC | Entry point to the protected circuit. |
| RCCB | MCB | 230V AC, earth-leakage-protected | **RCCB** (residual-current circuit breaker) trips on an earth-leakage fault — i.e. current returning by a path other than the neutral conductor, the classic "someone/something is providing a shock path to earth" condition. Installed as standard, sensible protection for a bench rig where students are handling and re-wiring 230V AC connections directly. |
| MCB | SSR-40DA AC terminal 1 (input) | 230V AC, overcurrent-protected | **MCB** (miniature circuit breaker) trips on overcurrent/short-circuit — protects the wiring and the SSR from a fault downstream (e.g. a wiring short while re-terminating the cut Live wire for the ACS712, see below) drawing more current than the circuit is rated for. Placed after the RCCB so both leakage and overcurrent faults are covered before power ever reaches the switching/sensing hardware. |
| SSR-40DA AC terminal 2 (output) | *cut here* → ACS712 `IP+` | 230V AC, switched | The Live wire is deliberately **cut** between the SSR and the motor so the ACS712 can be inserted **in series** — a current sensor must sit in the current path itself, it can't just be tapped like a voltage sensor. |
| ACS712 `IP−` | Motor Live terminal | 230V AC, switched | Completes the switched-Live path: Mains → RCCB → MCB → SSR → ACS712 (sensing) → Motor. |
| Mains Neutral | Motor Neutral terminal | 230V AC | **Untouched** — routed straight through (downstream of the RCCB, which needs to see both Live and Neutral to detect a leakage imbalance), not switched and not instrumented. Only the Live leg is switched and only the Live leg needed a current tap. |
| ZMPT101B onboard voltage-sense input | Motor-side (SSR **load**/output side) AC terminals — i.e. across the motor, **not** across the mains input | 230V AC (through the module's internal step-down transformer only — its output side, wired to the Arduino, is low voltage) | **Deliberately measures the load side, not the mains side.** Sensing after the SSR means the IDS's voltage reading reflects the SSR's *actual* switched state, not just "is mains present" — this is what makes voltage a useful cross-check on whether the SSR really opened or closed, independent of what the PLC claims it commanded. |

**Net effect:** the high-voltage components in the rig are the RCCB, the MCB, the SSR, the
motor, and the *input* (line) side of the ACS712 and the ZMPT101B's sense leads — the latter two
are transducers whose *output* side (to the Arduino) is low-voltage and galvanically separated
from the line side (see §4).

### What was on the original design sketch but was *not* built

The team's original circuit sketch for this section also included an **RC snubber** (0.1µF
400V + 47–100Ω, across the SSR's AC terminals), a **MOV** (metal-oxide varistor, same location,
same purpose), and an **earth-fault-detection loop** monitoring the motor's chassis with a
feedback signal back to an "SSR feedback" line. **None of these three were actually installed**
— confirmed directly with the team (2026-09-16). Earlier drafts of this project's documentation
(including an earlier version of this file) incorrectly stated the RC snubber as installed;
that has been corrected.

This is a real, currently open gap, not just a documentation footnote: the RC snubber/MOV exist
specifically to absorb the voltage transient a solid-state relay generates when switching an
inductive load (a motor winding) at turn-off. Without one, `attack/dos_flood.py`'s
`write-flood` mode — which deliberately cycles the SSR rapidly — has no protection against that
transient exceeding the SSR's rated voltage over repeated cycling. If this is revisited, the
mitigation is exactly what was originally sketched: an RC snubber (or MOV) across SSR-40DA AC
terminals 1–2.

---

## 2. Low-voltage control circuit — Pi → SSR trigger path

This is how a Modbus coil write becomes a physical switching action. Everything here is DC
logic-level.

| From | To | Signal | Why |
|---|---|---|---|
| Raspberry Pi GPIO14 (physical pin 8) | D4184 module signal input | 3.3V logic, driven by OpenPLC's `%QX0.0` (coil 0 / `SSR_Control`) | GPIO14 is the pin OpenPLC's Raspberry Pi hardware layer maps to `%QX0.0` (see §6). A Pi GPIO pin cannot itself source enough current to reliably trigger the SSR's control input, so it drives a driver module instead of the SSR directly. |
| Pi GND | D4184 module ground | common return | Required so the 3.3V logic signal has a defined reference at the driver module. |
| D4184 module switched output (+/−) | SSR-40DA DC control terminals **3 (+) / 4 (−)** | DC, within the SSR's 3–32VDC control-input rating | The D4184 was chosen over two alternatives considered for this same job: a PC817 optocoupler (would add galvanic isolation but needs more surrounding passive components to bias correctly) and a discrete BC547/2N2222 transistor stage (cheaper but easy to get the biasing wrong on a breadboard). The D4184 is a ready-made module that drives the SSR reliably with the fewest wiring mistakes possible. |
| SSR-40DA DC control terminals 3/4 | — | isolated from AC terminals 1/2 internally | This isolation is exactly why the SSR is a safe interface between the Pi's low-voltage logic and the mains circuit — see §4. |

**Open item:** the exact DC supply rail feeding the D4184's own VCC (commonly the Pi's 5V rail
in this style of module, which then passes through as the switched output to the SSR) is not
written down anywhere in the project's docs. **Verify and record the actual supply source**
before treating this table as complete — everything else in this row is confirmed working
end-to-end, but that one supply detail should be pinned down for the report.

**GPIO pins tried and reverted (documented so the history isn't repeated):**

| Attempt | Pin used | Result | Why it failed / was reverted |
|---|---|---|---|
| Original SSR wiring | GPIO22 / physical pin 15 | Never worked | GPIO22 is `%IX0.5` — an **input** in this hardware layer's mapping, not an output. Root cause was compounded by the ladder coil also being bound to the wrong address (`%QX0.2`) at the time. |
| Bring-up experiment | GPIO27 / physical pin 13, driven by a direct `RPi.GPIO` script | Worked electrically, but reverted | Two problems: (1) GPIO27 is `%IX0.4`, also an **input** in this mapping, and (2) more importantly, a script driving the pin directly **bypasses OpenPLC entirely**, which defeats the project's threat model — the whole point of the commanded-vs-observed physics check is that Modbus coil writes must be what actually actuates the SSR. |
| **Current, working** | **GPIO14 / physical pin 8** (`%QX0.0`) | Confirmed working end-to-end: OpenPLC → GPIO14 → D4184 → SSR → motor | Correct output pin per the verified GPIO map (§6), and the ladder coil is now bound to the matching address. |

---

## 3. Low-voltage sensor circuit — Arduino Uno sensor hub

Every sensor terminates at the Arduino, which streams the combined reading to the IDS host over
USB serial. This is the project's independent physical-evidence channel — see
[PROJECT-GUIDE.md §3.6](PROJECT-GUIDE.md#36-arduino-uno-sensor-hub--the-independent-physical-evidence-channel)
for why this channel exists at all.

| Sensor | Pin | Connects to | Signal | Why this specific wiring |
|---|---|---|---|---|
| **ZMPT101B** (voltage) | VCC | Arduino 5V | power | Standard module supply. |
| | GND | Arduino GND | common return | |
| | OUT | Arduino **A0** (analog) | low-voltage AC signal, `CAL_FACTOR ≈ 657` | Analog input needed because the module outputs a scaled analog waveform, not a digital reading. |
| | *sense leads* | Across the SSR's **load-side** (motor-side) AC terminals — see §1 | 230V AC, isolated by the module's onboard transformer | Reiterated from §1: sensing the load side (not mains) makes the reading a true reflection of the SSR's actual output state. **Known unfixed issue:** this floating node reads ~7–10V (not 0V) when the SSR is open; the planned fix is a bleeder resistor (~100kΩ–1MΩ, line-voltage rated) across the same load-side terminals — deprioritised, not yet installed. |
| **ACS712 (20A variant)** (current) | VCC | Arduino 5V | power | Standard module supply for the Hall-effect sensing circuit. |
| | GND | Arduino GND | common return | |
| | OUT | Arduino **A1** (analog) | 100 mV/A, low-voltage analog | The Hall-effect sensor's analog output side is galvanically isolated from its `IP+`/`IP−` high-current path (§1) — this isolation is what lets a mains-carrying wire be measured by a 5V-logic microcontroller safely. |
| | *(software)* zero-offset calibration | — | 500 no-load ADC samples averaged at Arduino startup | A previous ACS712 unit was faulty (baseline stuck at ~0.5–0.6V instead of the expected mid-rail zero) and was physically swapped; auto-calibrating the zero point at every startup catches unit-to-unit variation going forward without needing a fixed constant in code. |
| **DHT11** (temperature; humidity read but unused) | VCC | **Raspberry Pi's 3.3V rail** — *not* the Arduino's | power | Documented as a deliberate choice (not the Arduino's own 5V/3.3V). Because the supply comes from a different board than the one reading the data line, the two boards' grounds **must** be tied together (next row) or the DATA signal has no valid reference. |
| | GND | Tied to **both** Arduino GND and Pi GND | common return | Mandatory consequence of the split power/data sourcing above — without this shared ground the DHT11's digital signal is undefined at the Arduino's input pin. |
| | DATA | Arduino pin **7** | single-wire digital protocol | Needs a 4.7–10kΩ pull-up to VCC if the breakout board doesn't already include one — DHT11's one-wire protocol relies on the line idling high. |
| | *(software)* range gating | — | valid range enforced 0–50°C; NaN/out-of-range rejected, last good value held | Guards against the DHT11's own occasional bad reads reaching the detection pipeline as if they were real. |
| **IR slotted-disc speed sensor** (RPM) | VCC | Arduino 5V | power | Standard. |
| | GND | Arduino GND | common return | |
| | OUT | Arduino pin **3** | digital pulse train | Pin 3 is one of the Uno's two external-interrupt-capable pins — RPM pulses are counted on the `FALLING` edge via a hardware interrupt rather than polled, because polling in the main loop could miss pulses at high shaft speed. |
| | *(software)* debounce | — | ISR-debounced, 3000µs minimum between accepted pulses | Rejects false pulses induced by electromagnetic interference from the SSR switching, which is physically close to this sensing line. |
| | *(software)* filtering | — | median-of-3 over the last three 1-second pulse counts | Further noise rejection beyond the hardware debounce. |
| **ADS1115** (spare, unused) | — | not currently wired into the active circuit | — | Was provisioned for an earlier abandoned ACS712→ADS1115 I²C current-sensing chain; kept as a documented fallback voltage path (paired with the ZMPT101B) only if the current design needs revisiting. |
| ~~PZEM-004T-100A~~ (abandoned) | — | not wired | — | Never produced a response across any baud/address/function-code combination despite confirmed 230V AC present at its terminals. Fully replaced by the ZMPT101B + ACS712 pair above; not part of the working circuit. |

**Arduino ↔ IDS host link:** the Arduino Uno connects to the IDS laptop over a single **USB**
cable, which carries both the serial data (parsed by `ids/collectors/arduino.py` at 115200
baud on the configured COM port) and the Arduino's own power — no separate power supply is
wired to the Arduino. This is also why opening the serial port resets the Arduino (normal
Arduino-over-USB behaviour, not a bug): the collector's brief "warm-up" period after every
(re)connection, noted in `ids/README.md`, is a direct consequence of this shared USB
connection.

---

## 4. Grounding and isolation — why the boundary holds

This is the part of the wiring that makes the whole detection concept trustworthy, so it's
worth stating explicitly rather than leaving implicit in the tables above.

- **Three separate galvanic barriers sit between the 230V mains circuit (§1) and every
  low-voltage board (§2–3):** the SSR's internal opto-isolated control path, the ACS712's
  Hall-effect sensing (no direct electrical connection between its high-current path and its
  analog output), and the ZMPT101B's internal step-down transformer. None of the Pi, the
  Arduino, or the IDS laptop ever shares a ground or a signal line directly with the mains
  circuit — only with the *output* side of these three isolating components.
- **Two separate low-voltage grounds are deliberately tied together**, and only these two: the
  Arduino's GND and the Pi's GND, specifically because the DHT11 draws power from the Pi's
  3.3V rail while its data line is read by the Arduino (§3). This is the one place in the rig
  where two different boards' logic grounds are bridged, and it's a necessary bridge, not an
  accidental one.
- **The IDS laptop's ground is not wired to either board's ground at all** — the Arduino link
  is opto-free USB (its own isolation, by design of the USB interface) and the Pi link is
  wireless (Modbus TCP over WiFi), so the IDS host has no direct galvanic connection to the
  physical rig. This matters for the project's threat model: it's part of why the IDS's
  sensor readings are described as being on a channel "the attacker cannot reach" — there is
  no electrical path from the Modbus network side into the sensor wiring at all.

---

## 5. Non-power (data/network) connections

Not electrical circuits in the voltage sense, but connections nonetheless, listed here for
completeness:

| Link | Carries | Why |
|---|---|---|
| Arduino Uno ↔ IDS laptop | USB serial, 115200 baud, on the port set in `ids/config.yaml` (`serial.arduino.port`) | See §3 — also the Arduino's sole power source. |
| Raspberry Pi ↔ IDS laptop | Modbus TCP :502, over GAT-Connect WiFi | The Pi has no wired network link in this setup; both the legitimate poller and the passive sniffer reach it over WiFi. |
| IDS laptop's own network route to the Pi | Physically via the laptop's **Ethernet** adapter, even though the Pi itself is only on WiFi | Verified with `Find-NetRoute -RemoteIPAddress <plc.ip>` — traffic to the Pi's subnet happens to route out the laptop's Ethernet NIC rather than its WiFi adapter. This is why `ids/config.yaml`'s `network.sniff_interface` is set to `"Ethernet"`, not `"Wi-Fi"` — sniffing the wrong adapter would silently capture nothing. Re-check this if the laptop's network path changes. |
| Kali laptop ↔ Pi | Modbus TCP :502, over GAT-Connect WiFi | Attack traffic path; same network, no special wiring. |
| Pi ↔ IDS laptop (setup/debug only) | SSH, user `scada`, over GAT-Connect WiFi | Not part of the detection data path — used for configuring/checking the Pi (e.g. `hostname -I`). |

---

## 6. GPIO / Modbus address map (cross-reference for §2)

Verified against the OpenPLC v3 `raspberrypi.cpp` source (wiringPi numbering). Included here
because it's the authoritative map for anything wired to a Pi GPIO pin.

| OpenPLC address | BCM GPIO | Physical pin | Role in this project |
|---|---|---|---|
| `%QX0.0` | 14 | 8 | **`SSR_Control` — the only output actually wired.** See §2. |
| `%QX0.1`–`%QX0.7` | 15, 23, 24, 25, 8, 7, 12 | 10, 16, 18, 22, 24, 26, 32 | Unused in this project. |
| `%QX1.0`–`%QX1.2` | 16, 20, 21 | 36, 38, 40 | Unused. |
| `%IX0.0`–`%IX0.7` | 2, 3, 4, 17, 27, 22, 10, 9 | — | Inputs. Note `%IX0.4` = GPIO27 and `%IX0.5` = GPIO22 — the two pins mistakenly used as outputs during bring-up (§2). Unused as actual inputs in this project. |
| `%QW0` (Heartbeat) | 18 (hardware PWM) | **12** | Holding register 0 doubles as hardware PWM output on this pin. **Leave physical pin 12 unconnected** — the free-running heartbeat counter drives a constantly-changing PWM duty cycle there, harmless only if nothing is wired to it. |

---

## 7. Summary — special-case wiring decisions at a glance

A quick-reference list of every connection above that was made a particular way for a
non-obvious reason, for anyone reviewing the wiring without reading the full tables:

1. **RCCB + MCB sit at the mains input, ahead of everything else** — earth-leakage and
   overcurrent protection respectively, for a bench rig where 230V AC is being hand-wired and
   re-terminated directly.
2. **The RC snubber and MOV on the original design sketch were never actually built** — a real,
   currently open gap, not a documentation detail: without one, the DoS `write-flood` attack's
   rapid SSR cycling has no protection against exceeding the SSR's rated voltage over time.
3. **The earth-fault-detection loop on the original sketch was likewise never built** — no
   chassis-leakage monitoring or "SSR feedback" signal exists in the current rig beyond the
   RCCB itself.
4. **Current sensor (ACS712) is in the Live leg only, in series** — not the Neutral, and not
   just tapped — because current sensing requires being in the current path itself.
5. **Voltage sensor (ZMPT101B) taps the SSR's load side, not the mains side** — so the reading
   reflects the SSR's actual switched state, not just "is mains live."
6. **DHT11 is powered from the Pi's 3.3V, read by the Arduino** — an intentionally cross-board
   wiring that forces the Pi and Arduino grounds to be tied together, the one deliberate
   ground bridge in the whole rig.
7. **RPM sensor uses an interrupt pin (D3) with ISR debounce** — because the SSR's switching
   noise is physically close enough to induce false pulses on a naive polled input.
8. **GPIO14, not GPIO22 or GPIO27, drives the SSR** — the other two are inputs in this
   hardware layer's map, and GPIO27's direct-`RPi.GPIO` bypass additionally violated the
   project's threat model by not going through a Modbus coil write at all.
9. **Physical pin 12 must stay unconnected** — it silently doubles as PWM output for the
   Heartbeat register.
10. **The IDS laptop sniffs its Ethernet adapter, not WiFi** — because that's the adapter its
    OS actually routes PLC-bound traffic through, verified rather than assumed.
11. **PZEM-004T was abandoned and ADS1115 kept only as a spare** — both are non-connections
    worth recording so they aren't mistaken for active wiring when reading the code (e.g.
    `pzem_age` still exists as a field name for schema stability only).
