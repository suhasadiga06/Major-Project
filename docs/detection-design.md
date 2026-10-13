# SCADA IDS — Detection Pipeline Design

> **As-built note (2026-10-13).** This is the original design and is kept as written. Where the built system differs:
> the PZEM-004T was abandoned — current and voltage come from the Arduino hub (ACS712 + ZMPT101B), so there is no
> true PF and Stage 6c checks the apparent-power identity only; Stage 6d (thermal model) is out of scope (DHT11 too
> coarse); the FDIA mirror uses holding registers, not input registers; Stage 7 is an ExtraTrees classifier. See
> CLAUDE.md and `reports/final/` for the current state.

Multi-stage intrusion detection for the SCADA Modbus/OpenPLC testbed (one SSR-driven
motor load). The IDS fuses **passive Modbus TCP monitoring** with an **independent physical
view** of the motor (current/voltage/power, shaft speed, temperature) and runs seven
detection stages over the combined stream.

The project contribution is **not a novel detection technique**. It is:

1. a low-cost, fully-documented, reproducible ICS security testbed;
2. a controlled comparison of seven detection stages against one labelled attack suite on
   identical hardware and ground truth;
3. a quantified **stealth gap** — showing concretely which attacks pass the network-level
   stages and are caught only by the physics stage.

The validity argument and literature are in [rationale.md](rationale.md).

---

## 1. Testbed context (as-built)

| Element | Detail |
|---|---|
| **Target PLC** | Raspberry Pi 3B + OpenPLC v3, Modbus TCP :502. Program: [`plc-config/scada_target.st`](../plc-config/scada_target.st). Coil 0 = `SSR_Control` (BCM14 → D4184 → Fotek SSR-40DA → motor, on/off only). Holding register 0 = free-running `Heartbeat`. |
| **IDS host** | Windows laptop. Python: `pymodbus` (active poll), `scapy` + Npcap (passive sniff), `scikit-learn` (Stage 7), dashboard. |
| **Independent sensors** | All terminate at the IDS host, **off** the Modbus TCP path. |
| &nbsp;&nbsp;• Current / voltage / power | PZEM-004T-100A V4.0 → own USB-TTL CH340 adapter → IDS host. I, V, P, PF at **~1 Hz** (module hardware limit). *Bring-up in progress — see §10.* |
| &nbsp;&nbsp;• Shaft speed | W104 speed module → Arduino Uno **D2** (external interrupt). Digital pulse train → RPM at **~10 Hz**. Pulses-per-revolution TBD (count the encoder slots / magnets). |
| &nbsp;&nbsp;• Temperature | **DHT11** module → Arduino Uno **D4**. Temperature + humidity at **~0.5 Hz**, ±2 °C accuracy, 1 °C resolution, 0–50 °C range. |
| **Sensor hub** | Arduino Uno → USB serial → IDS host. Streams one CSV line per ~100 ms: `millis,rpm,temp_c,humidity`. No Modbus on this link. PZEM stays on its own adapter (Uno has one hardware UART). |
| **Attacker** | Kali laptop on the same LAN. |
| **Network** | College WiFi (GAT-Connect). Peer-to-peer confirmed working (SSH + direct Modbus). See §9. |

The ADS1115 is spare in this design (it was for the abandoned ACS712 chain). Keep it as a
fallback voltage path (ADS1115 + ZMPT101B) if the PZEM cannot be revived — see §10.

---

## 2. Architecture / data flow

```
  PZEM  ──serial──►┐
  Arduino ─serial─►│   collectors ──► time-aligned feature frame (10 Hz)
  scapy sniff ────►│                          │
  pymodbus poll ──►┘                          ▼
                                 ┌─────────────────────────────┐
                                 │  Stage 1  Network policy    │
                                 │  Stage 2  Threshold         │
                                 │  Stage 3  Rate-of-change    │
                                 │  Stage 4  Availability / HB  │
                                 │  Stage 5  Sequence / replay  │
                                 │  Stage 6  Physics validation │ ★
                                 │  Stage 7  ML (Random Forest) │
                                 └──────────────┬──────────────┘
                                                ▼
                                   fusion + correlation ──► incident log
                                          │            │
                                          ▼            ▼
                                  IDS dashboard    disk log ──► ML training + evaluation
```

- **Collectors** normalise each source into timestamped records.
- **Feature frame**: assembled at **10 Hz**. Fast signals (RPM, coil state, packet features)
  are current; slow signals (I/V/P/PF ~1 Hz, temp ~0.5 Hz) are held / linearly interpolated
  between updates, with an `age` field so stages can discount stale values.
- **Each stage** is a pure function `frame → OK | Alert{type, confidence, evidence}`.
- **Fusion**: any stage alert → incident. Multi-stage agreement → higher confidence.
  Writes the incident log, updates the dashboard, optionally raises an alarm.
- **Everything** (every frame + every stage verdict) is logged to disk — this is both the
  ML training set and the evaluation record.

---

## 3. Inputs and derived features

| Signal | Source | Rate | Derived features |
|---|---|---|---|
| `coil0_cmd` (commanded SSR state) | scapy (write frames) + pymodbus readback | event / 10 Hz | edge flags (`off_to_on`, `on_to_off`), time-since-edge |
| `heartbeat` | pymodbus poll of HR0 | ~5 Hz | delta, expected-delta residual, frozen flag |
| Modbus packet meta | scapy | per packet | src IP, function code, ref address, quantity, transaction ID, inter-arrival time, PDU-valid flag |
| TCP meta | scapy | per packet | SYN rate, concurrent connections, RST rate |
| `I, V, P, PF` | PZEM serial | ~1 Hz | d/dt, rolling mean/std, `P − V·I·PF` residual |
| `rpm` | Arduino serial | ~10 Hz | d/dt, spin-up / coast-down time-constant estimate |
| `temp_c`, `humidity` | Arduino serial (DHT11) | ~0.5 Hz | d/dt, thermal-model residual |

---

## 4. The seven detection stages

| # | Stage | Method | Catches | Reference |
|---|---|---|---|---|
| 1 | **Network policy** | source-IP allowlist; function-code whitelist (reads + FC5/FC15 to coil 0 only); coil/register address-range enforcement; malformed / illegal-value PDU rejection; unexpected unit-ID | unauthorised client, reconnaissance / scan, malformed injection | Modbus-IDS literature |
| 2 | **Threshold** | static physical bounds on I, V, P, PF, RPM, temp — from datasheet + observed normal range + margin | crude value spoofing, out-of-range readings | limit / bad-data checking |
| 3 | **Rate-of-change** | maximum plausible d/dt per signal, from rotational, thermal and electrical inertia | injected values that step / "teleport" between physically impossible points | physical-plausibility constraints |
| 4 | **Availability / heartbeat** | HR0 heartbeat must increment monotonically at the expected rate and wrap at 30000; TCP connection-count and SYN-rate ceilings; Modbus poll-storm detection | DoS (flood, connection exhaustion), runtime hang / crash | watchdog monitoring |
| 5 | **Sequence / replay** | model the legitimate master's polling as a deterministic automaton (Modbus/TCP traffic is highly periodic); flag transitions the automaton does not contain; duplicate-frame detection; transaction-ID and timing analysis; "command issued with no operator context" | replay attacks, out-of-order transactions, machine-speed command bursts | Goldenberg & Wool 2013 |
| 6 | **Physics validation** ★ | five sub-checks (§5) comparing commanded state and Modbus-reported values against the independent sensor stream | replay, false-data injection, physical desync, stealthy manipulation (to a measurable limit) | Urbina et al. CCS 2016; Cárdenas et al. 2011; Adepu & Mathur |
| 7 | **ML (Random Forest)** | supervised classifier over engineered features from stages 1–6; temporal train/test split; report per-class precision / recall / F1, confusion matrix, feature importance | multivariate patterns the rules miss; provides feature-importance ranking | Morris datasets; SWaT ML studies |

---

## 5. Stage 6 — physics validation sub-checks

All five are **software only** — no additional hardware.

### 6a — State consistency (fast, sub-second)

```
cmd ON   ⟺  I > I_on_min  ∧  RPM > RPM_min  ∧  P > P_on_min
cmd OFF  ⟺  I ≈ 0         ∧  RPM → 0
```

Thresholds calibrated from normal-operation recordings. This is the primary, lowest-latency
physical check.

### 6b — Transient signature (RPM is the fast channel)

On a commanded **OFF → ON** edge, expect an RPM ramp with a characteristic spin-up time
constant `τ_up`. On **ON → OFF**, expect an RPM **coast-down** decaying over seconds (motor +
load inertia), while current drops to zero promptly.

- A replay that asserts `RPM = rated` or `RPM = 0` instantly reproduces neither curve.
- A state *change* in the sensor data with **no** corresponding command → alert.
- A command with **no** corresponding transient → alert.

The PZEM at ~1 Hz is too slow for current inrush; rely on RPM for transients and PZEM for
steady-state levels.

### 6c — Electrical self-consistency

`P ≈ V · I · PF` must hold across the PZEM channels within tolerance. Naive false-data
injection that edits one reported register but not the others breaks this identity.

### 6d — Thermal model (supplementary — DHT11 is coarse)

Fit a first-order model from normal data:

```
motor ON :  dT/dt = (T_ss  − T) / τ_heat
motor OFF:  dT/dt = (T_amb − T) / τ_cool
```

Alert when the measured DHT11 temperature departs from the model's prediction given the
command history — e.g. "commanded OFF but temperature still rising / not cooling on the
expected curve" ⇒ motor actually running.

**Caveats:** DHT11 is ±2 °C / 1 °C resolution / ≤ 0.5 Hz / 0–50 °C. If the motor only warms
a few degrees above ambient this check is inside the noise floor; if the surface exceeds
50 °C the sensor saturates. Mount the DHT11 to read motor-bay air near the motor, treat 6d
as a slow corroborating signal, not a primary detector, and set its threshold from the
measured DHT11 noise band.

### 6e — Independent-vs-reported (the FDIA detector)

Compare the IDS's **direct** sensor reading (straight off the Arduino / PZEM serial) against
the **PLC-reported** values seen on the Modbus TCP wire. Any mismatch beyond tolerance = FDIA.

Requires the FDIA target described next.

### The FDIA target (software only)

The real sensors are on the IDS's private serial lines, so a network attacker cannot reach
them — FDIA would have nothing to attack. Resolved purely in software:

- A **bridge script on the IDS host** mirrors the real sensor values into OpenPLC input
  registers during normal operation, so the PLC "reports" I / V / P / RPM / temp over
  Modbus TCP.
- The attacker performs FDIA by corrupting those register values (malicious Modbus write, or
  ARP-MITM on the wire).
- The IDS detects it because its **ground-truth read is taken before the bridge**, straight
  from the serial port.

**This is a declared testbed simplification:** lacking a second physical sensor set, the real
measurement is mirrored into the PLC process image to represent the PLC's sensor inputs. The
attack and the detection are both real. Document it prominently in the report — it is
standard testbed practice.

---

## 6. Attack suite (Kali)

| Attack | Method | Primary stage |
|---|---|---|
| Unauthorised coil write (baseline) | `pymodbus` write to coil 0 from a non-allowlisted host | 1 |
| Reconnaissance / register enumeration | Modbus scan, read sweeps | 1 |
| Denial of service | connection flood / SYN flood / Modbus poll storm / malformed-PDU flood | 4 |
| Replay | capture legitimate traffic, replay to mask a real state change | 5, 6b |
| False-data injection | corrupt PLC-reported sensor registers (write or ARP-MITM) | 6c, 6e |
| Stealthy manipulation | brief motor toggles / slow creep of a spoofed value, kept within static thresholds | 3, 6 — report the detection limit |
| Physical desync *(optional, only if safe)* | hand-spin the motor while commanded OFF, or block it while commanded ON | 6a |

Each attack script writes a start/stop marker to the IDS log so captures are self-labelling.

---

## 7. Evaluation (the reportable results)

1. **Per-attack × per-stage detection table** — TP / FN, which stage(s) fired, detection
   latency per attack.
2. **False-positive rate** — 6–12 h of varied normal operation (start/stop cycles, idle,
   load changes if any); false alarms per stage per hour.
3. **Attacker stealth margin** — for replay and FDIA, sweep the deviation magnitude and
   report how far the attacker can push before Stage 6 fires (the Urbina-style result).
4. **Ablation** — full-pipeline detection rate with Stage 6 **disabled** vs **enabled**.
   Quantifies the physics stage's contribution. **Headline result.**
5. **ML analysis** — per-class precision / recall / F1, confusion matrix, feature importance,
   and generalisation to attack variants **not** present in training (e.g. train on replay at
   one rate, test at another). An honest "learning adds little over the rules" is a valid
   finding.

---

## 8. Build order

1. **Unified data pipeline first.** All four inputs → one timestamped log. Record a clean
   multi-hour normal-operation dataset. *Nothing downstream works without this.*
2. **Stages 1 + 4** + attack scripts for unauthorised-write and DoS. First end-to-end result.
3. **Stages 2 + 3.**
4. **Characterise the motor** from normal runs — spin-up / coast-down time constants,
   steady-state I / P / PF, thermal constants — then **Stage 6a–6d**.
5. **Stage 5** (replay) once the passive-capture path is mature.
6. **FDIA bridge + attack**, then **Stage 6e**.
7. Label the accumulated data; train **Stage 7** (Random Forest).
8. Run the full **evaluation** (§7).

One method evaluated rigorously beats seven evaluated loosely — §7 is where the marks are.

---

## 9. Network — college WiFi (GAT-Connect)

Peer-to-peer works on GAT-Connect (SSH and direct Modbus already confirmed), so there is no
client-isolation problem. The remaining issue is that the Pi's DHCP address can change on
lease renewal or reboot, which breaks the Stage 1 source-IP allowlist and the attack
scripts' target address.

Approach (no extra hardware, no hotspot):

1. **Single source of truth for addresses.** A repo config file — `ids/config.yaml` (or a
   root `.env`) — holds `PLC_IP`, `PLC_PORT`, `ALLOWLIST` (legit master + IDS host),
   `SERIAL_PZEM`, `SERIAL_ARDUINO`. The IDS **and** every attack script read this file. An IP
   change is then a one-line edit.
2. **Try a static IP on the Pi** in `/etc/dhcpcd.conf`, using an address high in the
   GAT-Connect subnet (e.g. `.200`+) to reduce collision odds. If campus policy or MAC
   filtering rejects it, revert to DHCP — the config file in step 1 still contains the churn.
3. **Stable hostname.** Set the Pi's hostname to `scada-plc`. If GAT-Connect passes
   mDNS, `scada-plc.local` resolves without knowing the IP; if not, fall back to the
   config file.
4. **Re-check procedure.** On the Pi: `hostname -I`. Update `ids/config.yaml`, commit. Do
   this at the start of each lab session until a static IP sticks.

---

## 10. Risks and mitigations

| Risk | Mitigation |
|---|---|
| **PZEM-004T not responding** (bring-up in progress in parallel) | Pipeline degrades gracefully — if I/V/P/PF are absent, Stages 1–5, 6a–6b (RPM), 6d (temp) still run. Fallback current/voltage: ADS1115 + ZMPT101B for voltage; current/power dropped, reduced but valid scope. |
| **DHT11 too coarse for a small temperature rise** | Stage 6d is supplementary, not primary; threshold set from measured DHT11 noise; detection leans on 6a–6c. |
| **College WiFi IP churn** | §9 — single config file + static-IP attempt + stable hostname. |
| **ML overfits with one actuator / few attack classes** | Temporal train/test split, k-fold CV, per-class metrics, test on unseen attack variants, report honestly. |
| **Single actuator limits process complexity** | Acknowledged scope limit — stated in [rationale.md](rationale.md). The testbed demonstrates the principle under controlled conditions; it is not a plant-scale claim. |
| **IDS not evaluated against an adversary targeting the IDS itself** | Out of scope, stated explicitly (cf. TRITON 2017). |

---

## 11. Repo layout (target)

```
ids/
  collectors/      pzem.py  arduino.py  sniffer.py  poller.py
  detectors/       s1_network.py  s2_threshold.py  s3_rate.py  s4_availability.py
                   s5_sequence.py  s6_physics.py  s7_ml.py
  fusion.py        frame.py       dashboard/       bridge.py
  config.yaml
attack/
  unauth_write.py  recon.py  dos.py  replay.py  fdia.py  stealth.py  physical_desync.py
  run_suite.py
sensor-hub/
  sensor_hub.ino               # W104 on D2 (interrupt), DHT11 on D4, CSV over USB
data/
  normal/          attacks/   # large captures gitignored or released as the dataset
docs/
  detection-design.md  rationale.md  testbed-setup.md  evaluation.md
plc-config/        # done
```
