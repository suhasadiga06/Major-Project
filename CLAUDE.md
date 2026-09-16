# SCADA IDS (EEEP23605)

SCADA/ICS security project — hardware/SCADA side, built alongside the EEE-dept team.

## Architecture
- Raspberry Pi 3 Model B v1.2 running OpenPLC v3 (Modbus TCP :502) = primary SCADA platform / attack surface
- One laptop runs IDS/ML: pymodbus + scikit-learn + physics validation (Windows, pymodbus polling client + passive sniffing via scapy/Npcap — source-IP whitelist + function-code checks, not full DPI)
- Second laptop runs attack scripts (Kali)
- CDAC PUSPAC V2 kit kept as a parallel/pending-RMA path (AO/AI cards confirmed hardware-faulty; RMA sent to wsndk-support@cdac.in, kit S/N CRPV220180607)

## Repo
github.com/suhasadiga06/Major-Project — plc-config/ids/attack/hmi/docs, branch-per-feature + PR workflow
Dev via Claude Code (native installer) on both Kali and a Windows machine (git set up on Windows too, used for attack/ scripts)

## Hardware
- SSR: Fotek SSR-40DA (3–32VDC control, on/off only — no proportional control; team abandoned speed-control goal, pursuing DO channel + IEC 104 Type 45 (C_SC_NA_1) single command)
- SSR driver: D4184 N-channel MOSFET module (chosen over PC817 optocoupler / BC547-2N2222 transistor options)
- Mains protection: RCCB + MCB installed ahead of the SSR at the mains input — confirmed working (2026-09-16)
- RC snubber (0.1µF 400V + 47–100Ω 1–2W) and a MOV were on the original design sketch across the SSR AC terminals, but **neither is actually installed** in the build (confirmed 2026-09-16). Earlier notes in this file wrongly stated the snubber as "mandatory" and implied it was fitted — that was inaccurate. Flagging as an unmitigated risk (write-flood attack cycling the SSR fast has no transient suppression right now), not silently re-adding it without being asked.
- Earth-fault-detection (a "SSR feedback" loop monitoring motor-body earth leakage) also appeared on the original design sketch but was never built — confirmed not implemented (2026-09-16).
- Motor: 1HP universal motor, runs permanently unloaded (no mechanical load can be applied in this rig) — current/RPM thresholds should be built around no-load profiles, not nameplate full-load ratings
- Temperature sensor is a DHT11 module (digital, on the Arduino), NOT the LM35
- Pi SSH: user "scada", DHCP IP on GAT-Connect (college WiFi) — check via `hostname -I` if SSH fails; see "## PLC network"

## PLC network
- Running on college WiFi (GAT-Connect), NOT a mobile hotspot. Peer-to-peer works (SSH + direct Modbus confirmed) so no client-isolation problem; the only issue is DHCP IP churn on lease renewal / reboot.
- Mitigation: single source of truth for addresses in `ids/config.yaml` (PLC_IP, PLC_PORT, ALLOWLIST, serial ports) read by BOTH the IDS and every attack script — an IP change is a one-line edit. Also attempt a static IP on the Pi (/etc/dhcpcd.conf, high in the subnet e.g. .200+); revert if campus policy blocks it. Set hostname `scada-plc`, try `scada-plc.local` via mDNS.
- Re-check each lab session: `hostname -I` on the Pi → update ids/config.yaml.
- Working OpenPLC program committed at plc-config/scada_target.st (baseline target: SSR_Control %QX0.0 / coil 0, Heartbeat %QW0 / holding reg 0); address map + runtime settings in plc-config/README.md
- Full IDS design: docs/detection-design.md; validity argument + citations: docs/rationale.md

## Protocol scope
- Build the full pipeline on Modbus TCP first (target + IDS + attack scripts + physics validation)
- IEC 104 Type 45 (C_SC_NA_1) is DEFERRED until the Modbus pipeline works end-to-end. Needs a separate outstation (lib60870 → coil 0) since OpenPLC's editor doesn't serve 104. In/out of scope = guide/EEE-team call, not a blocker.

## GPIO mapping (verified against OpenPLC_v3 raspberrypi.cpp source — uses wiringPi numbering)
- Outputs %QX0.0–0.7 = BCM 14,15,23,24,25,8,7,12 (physical pins 8,10,16,18,22,24,26,32)
- Outputs %QX1.0–1.2 = BCM 16,20,21 (pins 36,38,40)
- Inputs %IX0.0–0.7 = BCM 2,3,4,17,27,22,10,9 (so BCM22/pin15 is an INPUT, %IX0.5)
- PWM %QW0 = BCM18 (pin 12)

## SSR status: WORKING, GPIO14 (do not move to GPIO27)
- Originally wired to GPIO22/pin15 — never worked because that pin is an input (%IX0.5)
- Fixed: moved to GPIO14/pin8 (%QX0.0); confirmed working end-to-end (OpenPLC → GPIO14 → D4184 → SSR → motor)
- Root cause of the earlier failure was actually the ladder coil bound to the wrong address (%QX0.2), not just the pin
- SSR/motor also confirmed controllable via direct Modbus TCP coil write (write_coil to coil 0/%QX0.0), independent of ladder logic — being repurposed as the attack/ folder's baseline attack script and as a labeled test case for the IDS's commanded-vs-observed physics-validation check
- SSR was briefly moved to GPIO27 and driven by a direct RPi.GPIO script (bypassing OpenPLC). Reverted: GPIO27 is `%IX0.4`, an INPUT in this mapping, and — more importantly — a script driving the pin directly defeats the project's whole threat model (Modbus coil writes must actually actuate the physical SSR for the commanded-vs-observed IDS check to mean anything). SSR control MUST go through an OpenPLC output pin/coil, never a bypass script.

## Physics-validation sensor inputs (all terminate at the IDS laptop, OFF the Modbus TCP surface)
PZEM-004T-100A V4.0 (Modbus-RTU current/voltage) is ABANDONED — never got a response across any baud/address/function-code combination despite confirmed 230V AC at the terminals. Replaced by a single combined Arduino Uno sensor hub, all four sensors confirmed working and reading correctly:

### Arduino Uno sensor hub (voltage + current + temperature + speed)
- **ZMPT101B** (voltage) — VCC→5V, GND→GND, OUT→A0. AC sense leads across the SSR's load-side (motor-side) terminals, deliberately not mains, so the IDS gets motor-side V+I together as a cross-check on the SSR's actual physical state. `CAL_FACTOR ≈ 657`, validated stable ~226–227V (±0.1V) when running. RMS sampling window widened to 1000 samples (~200ms/10 mains cycles) to smooth jitter. Known unfixed issue: floating node reads ~7–10V (not 0V) when SSR is open — planned fix is a bleeder resistor (~100kΩ–1MΩ, line-voltage rated) across the SSR load-side terminals; deprioritized, don't touch unless asked.
- **ACS712 20A variant** (current) — VCC→5V, GND→GND, OUT→A1, sensitivity 100 mV/A. In series with the cut Live wire between SSR terminal 2 and motor (neutral untouched, SSR terminals 3/4 are isolated DC control only). Zero-offset auto-calibrated at Arduino startup (500 no-load ADC samples averaged) — a previous unit was faulty (baseline stuck ~0.5–0.6V) and was swapped. No-load current profile: ~0.1–0.13A idle, ~1.2A running, ~2.9A momentary inrush — IDS thresholds should be built around these, not the 6–8A nameplate full-load rating (motor never runs loaded in this rig).
- **DHT11** (temperature only, humidity intentionally not read) — VCC→**Pi's 3.3V** (not Arduino power), GND tied to both Arduino GND and Pi GND (shared ground required since power and data come from different boards), DATA→Arduino pin 7 (needs 4.7–10kΩ pull-up to VCC if not present on the breakout). Valid range enforced 0–50°C; NaN or out-of-range reads are rejected and the last good value held.
- **IR slotted-disc speed sensor** (RPM) — VCC→5V, GND→GND, OUT→Arduino pin 3 (interrupt-capable). Pulse-counted on `FALLING` edge, `SLOTS_PER_REV = 1` (adjust if disc has more slots), ISR-debounced (3000µs min between pulses) against SSR-switching EMI. Plausibility ceiling `MAX_PLAUSIBLE_PULSES_PER_SEC = 1000` (~60,000 RPM) — deliberately loose because the unloaded motor's real no-load speed runs *above* its 18,000 RPM rated speed; true no-load RPM still needs clean measurement to retighten this. Real noise rejection is a median-of-3 filter over the last three 1-second pulse counts.
  - **2026-09-16: a second magnet was added at the pickup** for denser RPM sensing. Sketch's `SLOTS_PER_REV` (still 1) and the RPM calibration have **not** been updated to match yet — needs the motor running to verify pulse count and retighten. Don't touch until asked; flagged here so a stale `SLOTS_PER_REV` isn't mistaken for a bug later.
- All four sampled together and printed as one human-readable Serial line at ~5/sec: `[t=<millis>ms] Voltage: <V> V | Current: <A> A | Temp: <C or "-- (warming up)"> | RPM: <value or "-- (noise, rejected)">`. Sketch lives on the Arduino; consumed downstream by `ids/collectors/arduino.py` (pyserial), wired into the pipeline.
- ADS1115 (was for the abandoned ACS712→ADS1115 I2C chain) is unused/spare.

### IDS-side view
- Speed/temp/current/voltage are BOTH detection anchors AND shown on the IDS's own dashboard, `ids/dashboard/` (Flask, port 5051) — the IDS operator view, separate from `hmi/` (port 5050, PLC on/off control). The PLC never sees these sensors.
- Dashboard is mid-redesign as of 2026-09-16: the working version (dark theme) is being replaced with a white-background, professional layout at the user's request. Three layout options were presented (A — sidebar command-strip, B — single-column monitoring feed, C — status-hero grid with an overall-status ring); awaiting the user's pick before the rebuild.

## Next steps (as of 2026-09-16)
Sensor hardware work is DONE (aside from the RPM magnet note above) — don't touch wiring/calibration further unless asked. Detection pipeline progress, per `docs/detection-design.md`'s build order (§8):

- **Built and wired into `ids/run.py`**: collectors `poller.py` / `arduino.py` / `sniffer.py`; detectors Stage 1 `s1_network.py` (network policy), Stage 2 `s2_threshold.py`, Stage 3 `s3_rate.py`, Stage 4 `s4_availability.py` (heartbeat + flood/DoS); the `ids/dashboard/` operator view.
- Remaining, in order:
  1. **Calibrate thresholds** — Stage 2/3's bounds in `ids/config.yaml` (rpm/temp/current/voltage limits, rate-of-change ceilings) are still placeholders; replace from a real normal-operation recording (some already in `data/normal/`).
  2. **Stage 1 sniffer — live-capture verification** — logic-complete and wired, but not yet confirmed catching real traffic against a live capture on the actual IDS laptop (see `ids/detectors/s1_network.py`'s own status note).
  3. **Stage 5 (sequence/replay)** — needs the passive-capture path mature first, so depends on #2.
  4. **Stage 6 (physics validation)** — the commanded-vs-observed check; the existing direct-Modbus-coil-write script in `attack/` is the first labeled baseline test case, extend with real sensor data.
  5. **Stage 7 (ML)** and the final evaluation (§7), after 3–4 land.
- Also still open: finish the dashboard redesign (see above).

Each item is its own feature branch + PR per the existing workflow (e.g. `feature/threshold-calibration`, `feature/sniffer-verification`, `feature/sequence-replay`) — no direct commits to main. (In practice, every commit through 2026-09-16 has landed directly on `main`; flagging the gap rather than silently "fixing" it, since changing team workflow isn't this file's call.)

## CDAC kit notes (secondary path)
- Tomcat 404 resolved (stale process on 8005/8009/8080 + broken symlink for webapps/RealTimeData)
- Working URL: http://192.168.0.24:8080/ScadaToolKit_2/index.jsp (login cdac/cdac)
- DO_file/DO.dat comment-out status still unverified — needs confirming before wiring SSR to a DO channel on this kit.
