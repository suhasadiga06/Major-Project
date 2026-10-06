# SCADA IDS (EEEP23605) — Project Guide

A comprehensive, standalone guide to what this project is, every hardware and software
component in it, why each was chosen, how it works, and what has actually been built versus
what's still pending. For the detailed detection-pipeline spec see
[detection-design.md](detection-design.md); for the validity argument and academic literature
see [rationale.md](rationale.md). This document is the one place that ties hardware,
software, and status together in plain language.

---

## 1. What this project is

This is a **SCADA/ICS (Industrial Control System) security testbed and intrusion detection
system**, built jointly with an EEE-department team. In plain terms:

- A small physical process (a motor switched on/off through a solid-state relay) is controlled
  by a real industrial PLC runtime (OpenPLC) over the real industrial protocol used in the
  field (Modbus TCP).
- A second computer (the "IDS host") watches that control traffic **and** independently
  measures what the motor is actually doing (its speed, current, voltage, temperature) using
  sensors wired directly to it, bypassing the PLC entirely.
- A third machine (Kali Linux) plays the attacker, sending unauthorised commands, floods, and
  (eventually) replay/false-data-injection attacks at the PLC.
- The IDS's job is to catch the attacker — and the interesting part is *how*: by comparing what
  was **commanded** over the network against what **actually happened** physically. An attacker
  who can only touch the network can lie about the command, but cannot fake the physical
  evidence of a motor spinning up or not.

That comparison — "commanded vs. observed" — is the whole idea, and it's why the project is
called an IDS testbed rather than just a demo PLC setup. The full reasoning for why this is a
valid and useful approach (and why real plants don't already all do this) is in
[rationale.md](rationale.md); the short version is in §8 below.

---

## 2. System architecture — the big picture

Three machines, three roles, all on the same college WiFi (GAT-Connect):

```
┌────────────────────┐      Modbus TCP :502      ┌──────────────────────────┐
│  Raspberry Pi 3B    │◄──────────────────────────┤  IDS host (Windows)      │
│  OpenPLC v3         │   (legit control + poll)  │  - pymodbus poller       │
│  SSR_Control=coil0  │                           │  - scapy passive sniffer│
│  Heartbeat=HR0      │                           │  - 7-stage detector     │
└─────────┬───────────┘                           │  - Flask dashboard :5051│
          │ GPIO14                                └───────────┬──────────────┘
          ▼                                                    │ USB serial
   D4184 MOSFET driver                                         ▼
          │                                        ┌──────────────────────────┐
          ▼                                        │  Arduino Uno sensor hub  │
   Fotek SSR-40DA (AC switch)                      │  ZMPT101B / ACS712 /     │
          │                                        │  DHT11 / IR speed sensor │
          ▼                                        └───────────┬──────────────┘
   1 HP universal motor  ◄───── wired directly (voltage/current sense) + IR beam ─┘
          ▲
          │ Modbus TCP :502 (unauthorised / attack traffic)
┌─────────┴───────────┐
│  Kali laptop         │
│  attack/ scripts     │
└──────────────────────┘
```

The critical design property: **the sensor wiring into the Arduino, and the Arduino's USB
link into the IDS host, never touch the Modbus network.** An attacker who fully owns the
Modbus TCP link (reads it, writes to it, replays on it) still cannot alter what the IDS
measures directly off the motor's terminals. This is what makes the physics-validation stage
(§7, Stage 6) meaningful rather than circular.

A separate custom operator panel, `hmi/`, gives a human a simple on/off toggle for the motor —
this is the "legitimate operator" in the threat model, distinct from both the PLC's own logic
and the IDS.

---

## 3. Hardware components

### 3.1 Raspberry Pi 3 Model B v1.2 — the SCADA target

**What/why:** Runs [OpenPLC v3](https://openplc.org), an open-source PLC runtime, configured
with the "Raspberry Pi" hardware layer so its structured-text program can drive real GPIO
pins. This stands in for a real industrial PLC — it's the attack surface the whole project is
built around. Chosen because OpenPLC + a Pi is the standard, well-documented way to get a
genuine Modbus-TCP-speaking PLC without buying commercial PLC hardware.

**How it works:** OpenPLC compiles the uploaded ST program (see §4.1) and runs it on a cyclic
scan task (20 ms / 50 Hz here). It serves Modbus TCP on port 502, exposing the program's
`%QX`/`%QW` variables as coils/registers that any Modbus client (legitimate or not) can read,
and — for coils — write.

**Status:** Working end-to-end. SSH access is `scada@<pi-ip>` (DHCP on GAT-Connect; re-checked
each session — see §6).

### 3.2 Fotek SSR-40DA — the solid-state relay

**What/why:** A solid-state relay (3–32 VDC control side, up to ~40A/AC load side) used to
switch the motor's AC supply on and off under GPIO control. Chosen over a mechanical relay
because it has no moving contacts to wear out or arc under repeated fast switching, which
matters since the IDS's attack suite includes deliberately flooding coil writes to cycle it.
It only supports on/off switching, not proportional (phase-angle) speed control — the team
explicitly abandoned a motor-speed-control goal early on for this reason, and instead pursued
a simpler discrete on/off command (with IEC 104's single-command type as the eventual protocol
target for that same on/off action — see §6).

**How it works:** A small DC control voltage across its input terminals turns on an internal
optocoupled triac/thyristor pair, which then conducts the AC load current until the next
zero-crossing after the control signal is removed.

**Status:** Working, confirmed switching the real motor.

### 3.3 D4184 N-channel MOSFET driver module — the SSR driver

**What/why:** Sits between a Pi GPIO pin (3.3V logic) and the SSR's DC control input, sinking
enough current to drive the SSR reliably — a Pi GPIO pin alone isn't meant to be a general
power driver. Chosen over two alternatives that were considered: a PC817 optocoupler (adds
galvanic isolation but needs more surrounding passive components) and a discrete
BC547/2N2222 transistor stage (cheaper but more fiddly to get the biasing right on a
breadboard). The D4184 is a ready-made module that does the same job with fewer wiring
mistakes possible.

**Status:** Working.

### 3.4 Mains protection — RCCB + MCB (and the unbuilt RC snubber/MOV)

**What/why:** An RCCB (residual-current circuit breaker — trips on earth-leakage current) and
an MCB (miniature circuit breaker — trips on overcurrent/short-circuit) sit at the mains input,
ahead of the SSR. Standard, sensible protection for a bench rig that switches 230V AC by hand
and by attack script.

An RC snubber (0.1µF 400V + 47–100Ω) and a MOV (metal-oxide varistor — clamps voltage spikes
by conducting once a threshold is crossed) both appeared on the original circuit design, meant
to sit across the SSR's AC terminals and suppress the inductive-load turn-off transient that
solid-state relays generate on an inductive load like a motor winding. **Neither was actually
built into the rig.** Earlier notes in this repo (including an earlier version of this
document) incorrectly described the snubber as installed — corrected here (2026-09-16).

**Why this matters as a real, open risk:** without transient suppression, repeated fast SSR
switching — exactly what `attack/dos_flood.py`'s `write-flood` mode deliberately does — has no
protection against exceeding the SSR's rated voltage over time. This is a genuine unmitigated
gap, not just a documentation nicety.

An earth-fault-detection loop (monitoring the motor's chassis for a leakage fault and feeding
an "SSR feedback" signal) also appeared on the original design sketch alongside the snubber/MOV,
but was likewise never built.

**Status:** RCCB + MCB — installed, working. RC snubber, MOV, earth-fault detection — **not
installed**; open risk, not currently planned to be revisited unless asked.

### 3.5 1 HP universal motor — the controlled process

**What/why:** The physical "plant" being protected. It's deliberately run **unloaded** — this
rig has no way to apply a mechanical load — so all of the IDS's physical thresholds (current,
RPM) are built around no-load behaviour, not the motor's full-load nameplate ratings, which
would be wrong for this setup.

**Status:** Running, characterised (see §3.6's current/RPM figures).

### 3.6 Arduino Uno sensor hub — the independent physical-evidence channel

This is the heart of what makes physics-based detection possible in this project: **one
Arduino Uno reading four sensors and streaming them to the IDS host over USB serial, entirely
off the Modbus network.** All four sensors are confirmed working.

| Sensor | Measures | Wiring | Notes |
|---|---|---|---|
| **ZMPT101B** | AC voltage | OUT→A0; sense leads across the SSR's **load side** (motor side), deliberately not mains | `CAL_FACTOR ≈ 657`; reads a stable ~226–227V (±0.1V) when the motor is running. Reads a floating ~7–10V (not 0V) when the SSR is open — a known, deprioritised quirk; a bleeder resistor is the eventual fix. |
| **ACS712 (20A variant)** | AC current | OUT→A1, 100 mV/A sensitivity, in series with the cut Live wire between the SSR and the motor | Auto-zero-calibrated at Arduino startup (500 no-load samples averaged). No-load profile: ~0.1–0.13A idle, ~1.2A running, ~2.9A momentary inrush — these (not the 6–8A nameplate full-load rating) are what the IDS's thresholds should be built around. |
| **DHT11** | Temperature (humidity read but unused) | Powered from the **Pi's** 3.3V (not the Arduino's), DATA→Arduino pin 7, shared ground | Coarse: ±2°C, 1°C resolution, ≤0.5 Hz. Valid range enforced 0–50°C; out-of-range/NaN reads are rejected and the last good value is held. |
| **IR slotted-disc speed sensor** | Shaft RPM | OUT→Arduino pin 3 (interrupt), pulse-counted on the falling edge | ISR-debounced (3000µs minimum between pulses) against SSR-switching electrical noise; a median-of-3 filter over three 1-second windows further rejects noise. A second magnet was added at the pickup on 2026-09-16 for denser sensing, but the sketch's `SLOTS_PER_REV` constant hasn't been retuned to match yet — flagged so it isn't mistaken for a bug. |

**Why one combined hub instead of separate modules:** it means exactly one USB serial link
into the IDS host to manage, one age/staleness field in the data pipeline, and one place
(the Arduino sketch) that owns sensor validity gating (rejecting bad DHT11 reads, rejecting
noisy RPM pulses) before anything reaches the detection logic.

**How the data reaches the IDS:** the sketch prints one human-readable line at ~5 Hz —
`[t=<ms>] Voltage: <V> V | Current: <A> A | Temp: <C or "warming up"> | RPM: <value or
"noise, rejected">` — which [`ids/collectors/arduino.py`](../ids/collectors/arduino.py) parses
over `pyserial`. Missing/placeholder fields parse to `None` (not `0.0`), matching the rest of
the pipeline's "unknown ≠ zero" convention.

**Status:** All four sensors confirmed live and correctly parsed end-to-end into the pipeline
(§7). Hardware work here is considered essentially done aside from the RPM re-calibration note
above.

### 3.7 PZEM-004T-100A (abandoned)

An earlier attempt at current/voltage sensing via Modbus-RTU. Never produced a response across
any baud rate / address / function-code combination despite confirmed 230V AC present at its
terminals. Formally abandoned and fully replaced by the ZMPT101B + ACS712 pair on the Arduino
hub above; kept in the code's field names (`pzem_age`) only for schema stability, not because
the module is in use.

### 3.8 CDAC PUSPAC V2 kit — ABANDONED (2026-10-06)

Abandoned and out of scope; the notes below are kept only as history. It was a separate SCADA training kit kept as a parallel option, mostly stalled: its AO/AI cards were
confirmed hardware-faulty and are on RMA with CDAC (`wsndk-support@cdac.in`, S/N
`CRPV220180607`). Its web toolkit is reachable at `http://192.168.0.24:8080/ScadaToolKit_2/`
(login `cdac`/`cdac`) after fixing a stale-Tomcat-process issue. Not currently load-bearing for
the main Pi/OpenPLC pipeline; would need its DO channel's `DO.dat` comment-out status verified
before it could drive the SSR as an alternative to the Pi.

---

## 4. Software components

### 4.1 PLC program — `plc-config/scada_target.st`

A deliberately minimal OpenPLC structured-text program with exactly two variables:

- `SSR_Control` (`%QX0.0`, coil 0) — **never written by the PLC's own program logic.** Its
  value comes only from external Modbus TCP writes. This is the actual point of the target:
  nothing in the PLC arbitrates *who* is allowed to set this bit, which is what makes an
  "unauthorised write" attack meaningful to demonstrate against it.
- `Heartbeat` (`%QW0`, holding register 0) — free-running, +1 every 20 ms scan, wraps at
  30000. A genuine liveness signal: if it's incrementing, the runtime is alive and actually
  scanning; if frozen, nothing else the PLC reports can be trusted.

Runs on a single 20 ms cyclic task (50 Hz scan). GPIO mapping (verified against the OpenPLC
v3 Raspberry Pi source, which uses wiringPi numbering) places coil 0 on BCM14/physical pin 8.

### 4.2 The IDS (`ids/`) — the detection pipeline

The main piece of software. Structure:

| Module | Role |
|---|---|
| `config.yaml` | Single source of truth: PLC address, allowlist, serial ports, all detection thresholds. Read by the IDS **and** every attack script. |
| `frame.py` | `FeatureFrame` — the one record type every detector consumes, assembled at 10 Hz. `None` always means "not observed," never zero. |
| `collectors/poller.py` | The IDS's own legitimate Modbus TCP client — polls coil 0 and the heartbeat register directly. |
| `collectors/sniffer.py` | Passive `scapy` capture of all Modbus/TCP traffic to the PLC, independent of the poller — this is what actually sees *other* clients' (including an attacker's) traffic. |
| `collectors/arduino.py` | Reads the sensor hub's serial line (§3.6). |
| `detectors/s1_network.py` … `s4_availability.py` | The four detection stages built so far (§5). |
| `fusion.py` | Turns per-stage verdicts into logged incidents; ≥2 stages agreeing in the same frame boosts confidence. |
| `pipeline.py` | The backbone loop: assemble frame → run every detector → fuse → log → repeat, at `frame.rate_hz`. |
| `store.py` | Parquet for the frame stream (for later ML training/evaluation), SQLite for incidents/verdicts/attack-run labels. |
| `dashboard/` | Flask app on port 5051 — the IDS **operator's** live view (separate from `hmi/`). |
| `run.py` | Entrypoint: `python -m ids.run`. |

**Why this design:** every detector is a pure function of one `FeatureFrame` — this keeps each
detection stage independently testable and lets the pipeline run with any subset of stages
wired in (useful for the ablation study in §5.7 of `detection-design.md`). Collectors are
independent threads publishing into a shared, lock-protected snapshot, so a serial hiccup on
the Arduino doesn't stall the Modbus poller or vice versa.

### 4.3 Operator HMI (`hmi/`)

A separate, small Flask app (port 5050) that is the **legitimate control interface** in this
project's threat model — a human operator's on/off toggle for the motor, talking Modbus TCP to
the same coil 0. It polls `/api/status` once a second so the panel reflects the PLC's real
state even if something else (an attack script) changed it. Supports `HMI_MOCK=1` to run
against an in-memory fake PLC when the Pi isn't reachable, for UI development only — never as
a substitute for testing against the real coil.

### 4.4 Attack scripts (`attack/`)

Run from the Kali laptop (or anywhere with network access to the PLC). Both read
`ids/config.yaml` — never a hardcoded target — and default to a dry run unless `--yes` is
passed, since several of them physically actuate the real motor.

- **`unauthorized_write.py`** — the baseline attack: writes coil 0 directly, identical on the
  wire to a legitimate command. Only detectable by source IP (Stage 1) or, later, by a physics
  mismatch (Stage 6) — this is deliberately the simplest possible attack, used to prove Stage 1
  works before building anything more elaborate.
- **`dos_flood.py`** — three modes: `read-flood` and `conn-flood` (network-only, verified
  against the real PLC at ~150 reads/s and 15/15 held connections respectively) and
  `write-flood` (physically cycles the SSR, rate-capped at 5/s in code to avoid wearing out the
  relay).

Both scripts use `lib.py`'s `labelled_run()` to stamp the IDS's own database with
attack-start/stop markers when run from the IDS host itself, so a capture is self-labelling for
later evaluation.

### 4.5 Data (`data/`)

Git-ignored generated output: `ids.db` (SQLite incidents/verdicts/labels) and
`normal/`/`attacks/` Parquet frame captures, split by `ids/config.yaml`'s `storage.run_label`.
This is both the debugging record and, eventually, the labelled training/evaluation dataset for
Stage 7 (ML) and the project's final results.

---

## 5. The seven-stage detection design

The IDS doesn't rely on one detection technique — it runs seven independent stages over the
same fused data stream, which is itself one of the project's stated contributions (a controlled
comparison of methods against identical hardware and ground truth, rather than evaluating just
one approach as most published work does). Full spec: [detection-design.md](detection-design.md).

| # | Stage | What it catches | How | Built? |
|---|---|---|---|---|
| 1 | **Network policy** | Unauthorised clients, recon/scans, malformed injection | Source-IP allowlist (writes only), function-code whitelist, address-range checks, malformed-PDU rejection — all read off the live `scapy` capture | ✅ logic-complete, wired; live-capture not yet confirmed on the real IDS laptop (Npcap issue on the dev machine used so far) |
| 2 | **Threshold** | Crude value spoofing, out-of-range readings | Static physical bounds on RPM/temp/current/voltage from `config.yaml` | ✅ built; thresholds are still placeholders pending a normal-operation recording |
| 3 | **Rate-of-change** | Values that "teleport" faster than real inertia allows | Max plausible d/dt per signal (currently RPM and temperature only) | ✅ built; same placeholder-threshold caveat |
| 4 | **Availability / heartbeat** | Hung/crashed PLC, DoS floods | Heartbeat increment/freeze check + poll-rate/write-rate/connection/SYN-rate ceilings | ✅ built and wired |
| 5 | **Sequence / replay** | Replay attacks, out-of-order transactions, machine-speed command bursts | Model the legitimate master's polling as a deterministic automaton; flag transitions it never makes | ⏳ not yet started — depends on the passive-capture path (Stage 1) maturing first |
| 6 | **Physics validation ★** | Replay, false-data injection, stealthy manipulation | Five sub-checks comparing commanded state against the independent Arduino sensor stream (see below) | ⏳ not yet started — this is the project's signature contribution |
| 7 | **ML (Random Forest)** | Multivariate patterns the hand-written rules miss | Supervised classifier over engineered features from stages 1–6 | ⏳ last, depends on 5 and 6 landing first for labelled data |

**Why physics validation (Stage 6) is the centrepiece:** every other stage reasons about
network traffic — which an attacker who controls the network can, in principle, make look
arbitrarily legitimate (that's what a replay or false-data-injection attack *is*). Stage 6 is
the only stage whose ground truth (the Arduino's direct sensor readings) sits on a channel the
attacker cannot reach at all. Its five planned sub-checks: **(a)** state consistency
(commanded ON should mean current/RPM are non-zero, and vice versa), **(b)** transient
signature (a real spin-up/coast-down takes measurable time — a replayed "instant" state change
doesn't), **(c)** electrical self-consistency, **(d)** a coarse thermal model (supplementary,
given the DHT11's limits), and **(e)** independent-reading vs. PLC-reported comparison for
detecting false-data injection. Full detail and the FDIA-target design (a declared testbed
simplification, documented as such) are in §5 of `detection-design.md`.

---

## 6. Network design

The PLC and both laptops share the college WiFi (GAT-Connect), which works peer-to-peer (SSH
and direct Modbus TCP both confirmed) — there's no client-isolation problem. The one real issue
is DHCP address churn on lease renewal or reboot, which would silently break the Stage 1
allowlist and every attack script's target address if left unmanaged. The mitigation, already
in place: **`ids/config.yaml` is the single source of truth** for `plc.ip`, the write
allowlist, and every serial port — both the IDS and every attack script read it, so an IP
change is a one-line edit rather than a hunt through scripts. A static IP and a stable mDNS
hostname (`scada-plc.local`) on the Pi are the longer-term fix, attempted but not guaranteed
against campus network policy.

IEC 60870-5-104 (Type 45 / `C_SC_NA_1`, a single on/off command — the natural fit for the
SSR's binary control) is a stated project goal but is **deliberately deferred**: OpenPLC's own
editor doesn't serve 104, so it would need a separate outstation bridged onto coil 0
(`lib60870`), which is real additional engineering. The whole pipeline — target, IDS, attacks,
physics validation — is built and proven on Modbus TCP first; whether 104 is added afterward is
a scope call for the guide/EEE team, not a technical blocker.

---

## 7. What's actually been built (status as of 2026-09-16)

**Hardware:** essentially done. All four Arduino-hub sensors are wired, calibrated, and
confirmed reading correctly against real hardware (not mocked). The one open hardware item is
retuning `SLOTS_PER_REV` for the newly-added second RPM magnet, deprioritised until the motor
is run again specifically to verify the pulse count.

**Software pipeline:** collectors (`poller.py`, `arduino.py`, `sniffer.py`) and detection
Stages 1–4 are built and wired into `ids/run.py`. The poller and Arduino collectors are
verified end-to-end against real hardware — heartbeat incrementing at the expected ~50/s scan
rate, all four sensor fields live over serial, and a full 16-second pipeline run producing
correctly-typed Parquet frames throughout. The sniffer's packet-classification *logic* is
unit-tested against synthetic packets (8/8 cases correct), but its *live capture* has not yet
been confirmed on the actual IDS laptop — the dev machine used so far lacks a working Npcap
install, so a clean Stage 1 result currently can't be distinguished from "the sniffer silently
isn't receiving packets." That confirmation is the next concrete step.

**Operator dashboard (`ids/dashboard/`):** working but mid-redesign — the original dark-theme
layout is being replaced with a white-background professional layout; three options were
presented to the user and a choice is pending before the rebuild proceeds.

**Remaining, in build order** (per `detection-design.md` §8):
1. Calibrate Stage 2/3's placeholder thresholds from a real normal-operation recording
   (some captures already exist in `data/normal/`).
2. Confirm the sniffer against a live capture on the real IDS laptop.
3. Build Stage 5 (sequence/replay) — depends on #2.
4. Build Stage 6 (physics validation) — the project's centrepiece; the existing direct-coil-write
   attack script already serves as the first labelled baseline test case.
5. Build Stage 7 (ML) and run the final evaluation, once 3–4 land.
6. Finish the dashboard redesign.

Workflow note: the project's intended process is one feature branch + PR per item above; in
practice every commit through 2026-09-16 has landed directly on `main`. Flagged here as a gap
rather than silently changed, since altering team workflow isn't this document's call.

---

## 8. Why this approach is valid (short version)

A natural objection: *if real SCADA plants don't deploy independent physics-based intrusion
detection at scale, why build it here, and how is that a legitimate project?* The premise is
only half true — it's false for **research/testbed** work, which this is. Physics-aware ICS
intrusion detection is a decade-old, mainstream research direction (SWaT, WADI, and a
substantial literature — see the reference list in `rationale.md`), and the core argument is
essentially a theorem: *if every signal a monitor receives arrives through a channel the
attacker controls, the attacker can synthesise an internally-consistent false picture — so
detecting feedback-spoofing attacks (replay, false-data injection) requires at least one
measurement channel outside the attacker's control.* Adding the Arduino sensor hub, wired
directly to the motor and never touching the Modbus network, is exactly that independent
channel. A single-actuator testbed can be instrumented *completely*, which is precisely why
it's the right scale to demonstrate and *quantify* that principle, even though the same
approach doesn't scale cheaply to a full multi-thousand-point plant (that gap — scale, retrofit
cost, and physics-model complexity, not validity — is why real facilities historically didn't
do this, and part of why Stuxnet and TRITON succeeded against real monitored plants). Full
argument, the formal framing, and citations: [rationale.md](rationale.md).

---

## 9. Advantages and contributions of this project

- **A reproducible, low-cost ICS security testbed** — a real PLC runtime, a real industrial
  protocol, a real physical actuator, fully documented, buildable from commodity parts. Open
  ICS datasets and testbeds are a recognised shortage in the field.
- **A controlled comparison of seven detection methods** (network-, specification-, physics-,
  and learning-based) against the *same* attacks, on the *same* hardware, with the *same*
  ground truth — most published work evaluates only one technique at a time.
- **A quantified "stealth gap"** — once Stage 5/6 land, the project can concretely show which
  attacks slip past every network-level stage and are caught only by physics validation, and
  measure how much deviation an attacker can get away with before being caught (an
  Urbina-style stealth-margin result).
- **A measured independent-channel benefit** — because the FDIA test bridges real sensor values
  into the PLC's own reported registers, the project can quantify exactly how much an attacker
  can hide by spoofing PLC-reported data, and how much the independent serial channel recovers.

## 10. Stated limitations

Being upfront about these is itself part of the project's academic honesty and pre-empts the
obvious viva questions:

- **Single actuator** → limited process complexity → the ML stage (Stage 7) is only weakly
  motivated; it's included as a comparison point with honest metrics, not a headline result.
- **The physics model is deliberately simple** (a first-order spin-up model, a coarse DHT11
  thermal model) — adequate for this one motor, not a claim of general applicability.
- **The DHT11 is coarse** (±2°C, ≤0.5 Hz) — its thermal check (6d) is supplementary corroboration,
  not a primary detector.
- **No SSR transient suppression is installed** (the planned RC snubber/MOV, §3.4) — mains
  protection (RCCB/MCB) is in place, but the SSR itself has no safeguard against inductive
  switching transients, which repeated fast toggling (e.g. the DoS write-flood attack) can
  produce.
- **The IDS itself is not evaluated against an adversary that targets the IDS** (the TRITON
  2017 scenario — attacking the protective/monitoring layer directly) — explicitly out of
  scope.
- **Measured on commodity hardware** (a Windows laptop, a Pi 3B), not a hardened industrial
  deployment.

## 11. Future work

- Land Stages 5–7 and run the full evaluation described in `detection-design.md` §7
  (per-attack detection table, false-positive rate over hours of normal operation, stealth
  margin sweep, an ablation with Stage 6 on/off, and the ML analysis).
- Finish the IDS dashboard redesign.
- Decide, with the guide/EEE team, whether IEC 60870-5-104 is in scope; if so, stand up a
  `lib60870` outstation bridged to coil 0 without disturbing the working Modbus pipeline.
- ~~Retune the RPM sensor's `SLOTS_PER_REV`~~ — hardware frozen 2026-10-06; accepted as a known limitation.
- ~~CDAC PUSPAC kit~~ — abandoned 2026-10-06.

---

## 12. Where to look for more detail

| Topic | Document |
|---|---|
| Full detection pipeline spec, data flow, evaluation plan | [detection-design.md](detection-design.md) |
| Why this design is valid, academic literature, citations | [rationale.md](rationale.md) |
| PLC program, Modbus address map, GPIO map, network setup | [../plc-config/README.md](../plc-config/README.md) |
| IDS code layout, data-store schema, setup instructions | [../ids/README.md](../ids/README.md) |
| Attack scripts, usage, safety flags | [../attack/README.md](../attack/README.md) |
| Operator HMI | [../hmi/README.md](../hmi/README.md) |
| Data capture layout | [../data/README.md](../data/README.md) |
| Day-to-day dev context, hardware notes, current task queue | [../CLAUDE.md](../CLAUDE.md) |
