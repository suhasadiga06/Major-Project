# GridShield IDS (EEEP23605)

SCADA/ICS security project — hardware/SCADA side, built alongside the EEE-dept GridShield team.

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
- RC snubber (0.1µF 400V + 47–100Ω 1–2W) mandatory across SSR AC terminals
- ADS1115 ADC — was for the abandoned ACS712 current chain; now spare, kept as fallback voltage path (ADS1115 + ZMPT101B). Powered from separate bench supply (5V/3.3V/GND) — Pi's onboard 5V sags under load
- Temperature sensor is a DHT11 module (digital, on the Arduino), NOT the LM35
- Pi SSH: user "scada", DHCP IP on GAT-Connect (college WiFi) — check via `hostname -I` if SSH fails; see "## PLC network"

<<<<<<< HEAD
## PLC network
- Running on college WiFi (GAT-Connect), NOT a mobile hotspot. Peer-to-peer works (SSH + direct Modbus confirmed) so no client-isolation problem; the only issue is DHCP IP churn on lease renewal / reboot.
- Mitigation: single source of truth for addresses in `ids/config.yaml` (PLC_IP, PLC_PORT, ALLOWLIST, serial ports) read by BOTH the IDS and every attack script — an IP change is a one-line edit. Also attempt a static IP on the Pi (/etc/dhcpcd.conf, high in the subnet e.g. .200+); revert if campus policy blocks it. Set hostname `gridshield-plc`, try `gridshield-plc.local` via mDNS.
- Re-check each lab session: `hostname -I` on the Pi → update ids/config.yaml.
- Working OpenPLC program committed at plc-config/gridshield_target.st (baseline target: SSR_Control %QX0.0 / coil 0, Heartbeat %QW0 / holding reg 0); address map + runtime settings in plc-config/README.md
- Full IDS design: docs/detection-design.md; validity argument + citations: docs/rationale.md

## Protocol scope
- Build the full pipeline on Modbus TCP first (target + IDS + attack scripts + physics validation)
- IEC 104 Type 45 (C_SC_NA_1) is DEFERRED until the Modbus pipeline works end-to-end. Needs a separate outstation (lib60870 → coil 0) since OpenPLC's editor doesn't serve 104. In/out of scope = guide/EEE-team call, not a blocker.

=======
>>>>>>> 77ff1ac (architecture changes)
## GPIO mapping (verified against OpenPLC_v3 raspberrypi.cpp source — uses wiringPi numbering)
- Outputs %QX0.0–0.7 = BCM 14,15,23,24,25,8,7,12 (physical pins 8,10,16,18,22,24,26,32)
- Outputs %QX1.0–1.2 = BCM 16,20,21 (pins 36,38,40)
- Inputs %IX0.0–0.7 = BCM 2,3,4,17,27,22,10,9 (so BCM22/pin15 is an INPUT, %IX0.5)
- PWM %QW0 = BCM18 (pin 12)

## SSR status: WORKING
- Originally wired to GPIO22/pin15 — never worked because that pin is an input (%IX0.5)
- Fixed: moved to GPIO14/pin8 (%QX0.0); confirmed working end-to-end (OpenPLC → GPIO14 → D4184 → SSR → motor)
- Root cause of the earlier failure was actually the ladder coil bound to the wrong address (%QX0.2), not just the pin
- SSR/motor also confirmed controllable via direct Modbus TCP coil write (write_coil to coil 0/%QX0.0), independent of ladder logic — being repurposed as the attack/ folder's baseline attack script and as a labeled test case for the IDS's commanded-vs-observed physics-validation check

<<<<<<< HEAD
## Physics-validation sensor inputs (all terminate at the IDS laptop, OFF the Modbus TCP surface)
Three independent ground-truth sensors the IDS compares against the commanded coil state:

### Current/voltage — PZEM-004T-100A V4.0
- True RMS current/voltage/power/PF over Modbus-RTU — 4 screw terminals (2 voltage-sense + 2 CT), solid-ring CT (load wire threaded through, not clamped)
- Original chain SCT-013-000 → ACS712 (30A) → ADS1115 (I2C 0x48) abandoned (ACS712 baseline stuck ~0.5–0.6V instead of VCC/2; wiring continuity was clean)
- Data path: read directly by the IDS laptop over its OWN USB-TTL CH340 adapter (pymodbus RTU client). NOT bridged through OpenPLC, and NOT through the Arduino (Uno has only 1 hardware UART).
- Pi + adapter + cable confirmed working via serial loopback test (rules out Pi side)
- Module still gives ZERO Modbus response across all bauds (4800–115200), addresses (0xF8/0x01/0xFF), function codes (0x03/0x04) — despite 230V AC confirmed at L/N terminals
- **Next step**: check TX/RX orientation at the module's own JST pins

### Speed + temperature — Arduino Uno sensor hub
- W104 speed sensing module — digital pulse output → Uno interrupt pin D2; RPM = pulse freq / (pulses-per-rev), ~10 Hz update. Pulses-per-rev TBD (encoder disk slot count / magnet count).
- DHT11 module (NOT LM35) → Uno digital pin D4; temp + humidity, ~0.5 Hz max, ±2°C, 1°C resolution, 0–50°C range. Coarse → thermal check (physics sub-check 6d) is supplementary, not primary.
- Uno streams a CSV line (`millis,rpm,temp_c,humidity`) over USB to the IDS laptop (2nd serial port, pyserial). No Modbus on this link.
- ADS1115 now unused in this path — keep as fallback voltage path (ADS1115 + ZMPT101B) if PZEM can't be revived

### IDS-side view
- Speed/temp/current are BOTH detection anchors AND shown on the IDS's own local dashboard (hmi/ or ids/) — this is the IDS operator view, separate from any SCADA/PLC HMI. The PLC never sees these sensors.

=======
## Current sensing: IN PROGRESS
- Original chain SCT-013-000 → ACS712 (30A variant) → ADS1115 (I2C 0x48) never produced valid readings (ACS712 baseline stuck ~0.5–0.6V instead of VCC/2; wiring continuity confirmed clean) — abandoned
- Replaced with PZEM-004T-100A V4.0 (True RMS current/voltage/power/PF over Modbus-RTU) — 4 screw terminals (2 voltage-sense + 2 CT), solid-ring CT (load wire must be threaded through, not clamped)
- Bench test in progress via USB-TTL CH340 adapter
- Pi + adapter + cable confirmed working via serial loopback test (rules out Pi side)
- Module still gives ZERO Modbus response across all bauds (4800–115200), addresses (0xF8/0x01/0xFF), function codes (0x03/0x04) — despite 230V AC confirmed present at module's L/N terminals
- **Next step**: check TX/RX orientation at the module's own JST pins

>>>>>>> 77ff1ac (architecture changes)
## CDAC kit notes (secondary path)
- Tomcat 404 resolved (stale process on 8005/8009/8080 + broken symlink for webapps/RealTimeData)
- Working URL: http://192.168.0.24:8080/ScadaToolKit_2/index.jsp (login cdac/cdac)
- DO_file/DO.dat comment-out status still unverified — needs confirming before wiring SSR to a DO channel on this kit.
