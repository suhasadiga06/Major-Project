# Open Day Speaking Guide: SCADA Intrusion Detection and Prevention System

Anveshanam 2026, Capstone Project Exhibition, Global Academy of Technology

## How to use this guide

This guide is written to be spoken aloud, in plain words. Lines in quotation marks are the words to say. Lines in square brackets are actions. You do not need to memorise it word for word. Learn the ideas, then say them in your own voice.

There are three versions of the talk. Use the one that fits the judge's time.

| Version | Time | What to cover |
|---|---|---|
| Elevator pitch | 1 minute | Section 2 only |
| Short talk | 4 to 5 minutes | Sections 2, 5, 8, 10 and 11 (a quick demo and the key numbers) |
| Full talk | 10 to 12 minutes | Everything, in order |

Every team member must be able to give the elevator pitch and answer basic questions on any part. Judges often ask the person who is not speaking.

### What the judges are marking

The rubric has five criteria, ten marks each, fifty in total.

| Criterion | What it means for us | Where it is covered here |
|---|---|---|
| Depth of engineering knowledge | We understand how and why each part works, not only that it works | Sections 5 to 9, 12 |
| Literature survey | We know the earlier work and what gap we fill | Section 3 |
| Methodology | Our plan for building, collecting data and testing is clear and justified | Sections 6, 7, 10 |
| Results and conclusion | Our claims are backed by numbers, and honest about limits | Sections 11 and 14 |
| Presentation | Clear, organised, confident, professional | Sections 1, 15 and 16 |

The words "justified" and "supported" appear all through the rubric. For every choice, be ready to say why you made it. For every claim, be ready to point at a number or a demo.

---

## 1. Who we are and the order of the talk (20 seconds)

"Good morning. We are [names], from [department]. Our project is an Intrusion Detection and Prevention System for SCADA, that is, industrial control systems. In the next few minutes we will explain the problem, show our test setup, explain how our system detects and blocks attacks, run a live demo, and then share our results, including what did not work as well as we hoped."

Telling the judge the order of the talk at the start helps the Presentation marks, because it shows the talk is organised.

---

## 2. The one-minute elevator pitch

"Factories, power plants and water plants are run by small computers called PLCs. These computers use a protocol called Modbus, which was designed in 1979 with no passwords and no encryption. Anyone who can reach the PLC on the network can switch a motor on or off, and the PLC simply obeys.

We built a system that watches such a plant and does two things. First, it detects attacks. Second, it blocks them. What makes it different is that it does not trust the network alone. We placed our own sensors on the motor, measuring voltage, current, temperature and speed. Those sensors are not connected to the PLC. So if an attacker sends a fake reading over the network, we compare it with the real physical reading, and we catch the lie. An attacker can fake a network packet, but cannot fake physics."

---

## 3. Background and literature survey (about 3 to 4 minutes)

This section carries the Literature Survey marks (ten marks) and also feeds the Depth of Knowledge marks. A good literature survey does four things: it shows you read widely, groups the work into themes, says what each group cannot do, and then shows exactly where your project fits. Follow that order.

### 3.1 What SCADA is, in simple words

"SCADA stands for Supervisory Control and Data Acquisition. Think of a water treatment plant. Sensors measure the water level. A PLC, a Programmable Logic Controller, reads the sensors and decides when to start a pump. An operator watches a screen, called the HMI, Human Machine Interface, and can start or stop things. All of these talk to each other over a network."

### 3.2 Why it is vulnerable

- "These systems were built for reliability, not security. When they were designed, they were never connected to the internet."
- "The Modbus protocol has no login and no encryption. Any message that reaches the PLC is treated as valid."
- "Today these networks are connected to office networks and the internet for remote monitoring. That opens them to attack."
- "Industrial equipment is replaced rarely, often after 20 to 40 years, so old, insecure devices stay in service for decades."
- "A plant has thousands of input and output points. Adding independent monitoring to every one is expensive, and false alarms make operators switch the monitoring off."

### 3.3 Real incidents that shaped the field

- **Stuxnet (discovered 2010).** "It attacked centrifuges at an Iranian nuclear plant. It changed the centrifuge speeds while staying inside the alarm limits, and it recorded about 21 seconds of normal readings and replayed them to the monitoring systems. The screens said everything was fine, and engineers blamed faulty parts for months. This is exactly the idea behind our replay and false data injection attacks."
- **Ukraine power grid (December 2015).** "Attackers took control of the operator systems and switched off substations, leaving many people without power."
- **TRITON (2017).** "This attack went after a safety system, the layer that is supposed to protect the plant when everything else fails. It shows that the protective layer itself can be a target."

Only say details you are sure of. If a judge asks for more, say you studied them as motivation and the project report has the references.

### 3.4 The literature in four themes

"We organised the earlier work into four groups. For each group we ask the same question: what does it do well, and what can it not do?"

**Theme 1: Why physical (process-aware) detection is needed**

- **Cárdenas et al., ASIACCS 2011.** "This is foundational work. The idea is that you can detect an attack by its physical consequences. If the process does not behave the way the physics says it should, something is wrong, whatever the network traffic looks like."
- **Hadžiosmanović et al., ACSAC 2014, 'Through the Eye of the PLC'.** "They watch the values inside PLCs and build a model of how those values normally behave. This finds attacks that look perfectly valid on the network."
- **Urbina et al., ACM CCS 2016.** "This is the key reference for us. They define a stealthy attack as one that keeps the detector's error signal under its threshold, given the sensors available. They show that network-only detection is not enough and that physics-based checks are needed."
- **Aoudi, Iturbe and Almgren, ACM CCS 2018.** "They detect stealthy attacks from the pattern of sensor readings over time, without needing a detailed model of the plant."

*What they cannot do for us:* "Most of this work is evaluated in simulation or on one detection method. They do not combine the checks with a blocking gateway on a cheap, reproducible bench."

**Theme 2: Network-level and protocol-level detection**

- **Goldenberg and Wool, 2013, 'Accurate modeling of Modbus/TCP for intrusion detection'.** "They show that Modbus traffic is very regular, so it can be modelled as a simple state machine. Anything that breaks the pattern is suspicious. This is the idea behind our sequence and replay stage."
- **Passive monitoring products.** "Industry tools such as Nozomi, Claroty and Dragos watch the network passively. This is now recommended practice."

*What they cannot do for us:* "A network monitor sees only what travels on the network. If an attacker sends a well-formed message with a wrong value from an allowed address, the traffic looks normal."

**Theme 3: Testbeds and datasets**

- **SWaT (Mathur and Tippenhauer, 2016; Goh et al., 2016).** "A real water-treatment testbed in Singapore, with a public dataset of normal and attack data. It is the reference platform for this field."
- **WADI (Ahmed, Palleti and Mathur, 2017).** "A water-distribution testbed from the same group."
- **Adepu and Mathur, 2016.** "They detect multi-point attacks across stages of a water plant using relationships between sensor values."
- **Morris and Gao, 2014.** "A set of labelled Modbus datasets used widely for intrusion detection research."
- **Conti, Donadel and Turrin, IEEE Communications Surveys and Tutorials, 2021.** "A survey of ICS testbeds and datasets. It notes that open ICS security data is scarce, and that low-cost, replicable testbeds are valuable."

*What they cannot do for us:* "These testbeds are large, expensive and not easy to copy. A student team or a small lab cannot rebuild SWaT. Our bench uses a Raspberry Pi, a relay, a motor and an Arduino, and is documented well enough to reproduce."

**Theme 4: Standards and guidelines**

- **NIST SP 800-82 Rev 3 (2023).** "The U.S. guide to securing operational technology. It recommends monitoring, network segmentation and defence in depth."
- **IEC 62443.** "The international family of standards for industrial automation security. It also stresses layered defence."

*What they cannot do for us:* "Standards say what should be done. They do not give a working design. Our project is a small, working example of the monitoring they recommend."

### 3.5 The core argument, in simple words

"There is one idea from the literature that our design is built on."

> If every piece of information a monitor receives comes through a channel the attacker controls, the attacker can build a false picture that is consistent with itself.

"So to catch replay and false data attacks, a monitor needs at least one measurement that comes from outside the attacker's reach. That is the Arduino sensor hub in our project: it connects to the IDS laptop by USB, not through the network. Urbina and colleagues show that adding an independent measurement the attacker did not plan for shrinks the set of attacks that can stay hidden. That is why our project adds the extra sensors."

### 3.6 Comparison table: earlier work against ours

| Feature | Network-only IDS | Simulation-based physics studies | Large testbeds (SWaT, WADI) | Our project |
|---|---|---|---|---|
| Catches fake sensor values (FDIA) | No | Yes (in simulation) | Yes | Yes, on real hardware |
| Uses independent sensors, outside the network | No | Not usually | Sometimes | Yes (USB to IDS laptop) |
| Real actuator and motor | Sometimes | No | Yes | Yes |
| Blocks attacks, not only alerts | Rarely | No | Rarely | Yes (Security Gateway) |
| Low cost, easy to reproduce | Yes | Yes | No | Yes |
| Compares several detection methods on the same attacks | Rarely | Rarely | Sometimes | Yes (seven stages, ablation) |

"This table is a summary of how we position the work, not a claim that others are poor. These projects have a different aim and scale."

### 3.7 The gap and our contribution

"From the survey, we found three gaps."
1. "Most work uses either network checks or physics checks, not both together on real equipment."
2. "Most systems only raise an alarm. Few block the attack."
3. "Large testbeds are hard to copy, and open data is scarce."

"Our contributions are:"
1. "A low-cost, reproducible testbed: Raspberry Pi with OpenPLC, a relay and motor, an independent sensor hub, and separate attack and IDS laptops."
2. "A seven-stage detector that compares network, rule, physics and machine learning methods on the same attacks."
3. "A measured stealth gap: replay and false-data attacks pass the network stages and are caught only by the physics stage, and we measured how small an attack can be before it goes unseen."
4. "An active gateway that blocks bad traffic and locks writes after a false-data alert."
5. "A labelled dataset of normal and attack data from real hardware."

### 3.8 Honest limits of the literature link (say these if asked)

- "Our bench has a single actuator, so the physics model is simple. We use a first-order idea for the motor spin-up."
- "The temperature sensor is coarse (about plus or minus 2 degrees), so temperature is a supporting check, not a main one."
- "We did not test an attacker who targets the IDS itself, which is what TRITON did to a safety system."
- "We are not claiming to match SWaT. We are showing the same principle at small scale, with real hardware and a blocking gateway."

### 3.9 Ready-made scripts

**30-second version:**
"We reviewed four groups of work: why physical detection is needed, network and protocol detection, testbeds and datasets, and standards. The finding is that network-only systems cannot catch fake sensor values, and large testbeds are expensive to copy. Our project combines network checks, independent physical sensors and a blocking gateway on a low-cost bench."

**90-second version:**
"Modbus has no security, and incidents like Stuxnet showed the danger. In Stuxnet, normal-looking readings were replayed to operators while the equipment was being damaged. Researchers responded in several ways. Cárdenas and colleagues proposed detecting attacks through their physical effect. Urbina and colleagues showed that network-only detection is not enough and defined stealthy attacks. Goldenberg and Wool modelled Modbus traffic to catch protocol anomalies. Groups in Singapore built testbeds like SWaT and WADI with public datasets. Standards like NIST 800-82 and IEC 62443 recommend layered monitoring. But the testbeds are expensive and hard to copy, most studies use one detection method, and few systems block attacks. So we built a low-cost bench that adds independent sensors, compares seven detection stages and adds a blocking gateway."

### 3.10 Literature questions judges may ask

**Which paper influenced you most?**
"Urbina et al., 2016. Their definition of a stealthy attack and their argument that network-only detection is not enough are the reason we added independent sensors."

**How is your work different from SWaT?**
"SWaT is a large, multi-stage water plant built by a research centre. Ours is a single-motor bench that can be rebuilt cheaply. We apply the same idea, an independent physical check, at small scale, and we add a blocking gateway."

**Is physics-based detection new?**
"No. It has been studied for over a decade, starting from work like Cárdenas et al. in 2011. Our contribution is a low-cost, reproducible implementation on real hardware, a comparison of seven stages on the same attacks, and active blocking."

**Why did you not use a public dataset?**
"Public datasets such as Morris and Gao's are network-focused or from different plants. Our design needs an independent physical sensor stream matched to our own hardware, so we recorded our own."

**What is a stealthy attack?**
"One that keeps the detector's error signal under its threshold, so no alarm rings. It is the reason we measured our stealth margin."

**Is there a standard that covers this?**
"NIST SP 800-82 Rev 3 and IEC 62443 both recommend layered defence and monitoring. Our project is a small working example."

**How many papers did you read?**
"The report lists thirteen main references, and we read more for background." The reference list in `docs/rationale.md` has 13 entries. Check the final report's list and give the exact number before the day.

---

## 4. Problem statement and objectives (45 seconds)

**Problem statement:** "To design, build and test a low-cost, working system that detects and blocks cyber attacks on a Modbus-based SCADA system, including attacks that fake the sensor readings."

Explain the objectives in plain language:

| Objective | In plain words |
|---|---|
| O1 | The motor can only be switched through a normal Modbus command, so the attack surface is realistic |
| O2 | Independent sensors, reading at least 5 times per second, with no network path to them |
| O3 | Seven detection stages running live, 10 times per second, with every result logged |
| O4 | Detect every attack class, in under a second, and catch at least 95 percent of injected false values |
| O5 | Prove that a slow, quiet false-data attack is still caught by the physics check alone |
| O6 | Keep false alarms to one per hour or fewer per stage |
| O7 | The machine learning stage scores well on new, unseen data |
| O8 | A gateway that blocks bad traffic and locks down when false data is detected |

"We achieved most of these. Two we did not fully meet, O6 and O7, and we will tell you exactly why."

---

## 5. The system: what we built (about 3 minutes)

[Point to the rig or the architecture diagram on the poster. Walk left to right.]

### 5.1 The plant (what is being protected)

- **Raspberry Pi 3 running OpenPLC.** "This is our PLC. OpenPLC is an open-source PLC runtime. It serves Modbus on port 502, the standard port."
- **Solid-state relay (Fotek SSR-40DA).** "This is an electronic switch. A small 3 to 32 volt signal switches mains power to the motor. It has no moving parts, so it can switch quickly. That matters later, because an attacker can toggle it very fast."
- **MOSFET driver (D4184).** "The Pi's pins output only 3.3 volts at tiny current. The MOSFET module lets the pin safely drive the relay. We chose it over an optocoupler or a transistor because it is simple, reliable and works directly at 3.3 volts."
- **1 horsepower universal motor.** "This is the physical process. It runs without a load."
- **Protection.** "An RCCB and an MCB sit at the mains input. The RCCB cuts power if current leaks to earth. The MCB cuts power on overcurrent. We never start the motor without agreeing as a team first."

### 5.2 The sensors (our ground truth)

An Arduino Uno reads four sensors and sends one line of text about five times a second over USB to the IDS laptop.

| Measurement | Sensor | How it works, in one sentence |
|---|---|---|
| Voltage | ZMPT101B | A small isolating transformer; the Arduino samples the waveform and calculates the RMS value, about 227 V when running |
| Current | ACS712 (20 A) | A Hall effect sensor in series with the motor's live wire; it outputs a voltage proportional to current |
| Temperature | DHT11 | A digital temperature sensor |
| Speed | IR sensor with a slotted disc | Counts pulses as the disc turns and converts them to RPM |

"Three design decisions are worth knowing."
1. "The sensors connect to the IDS laptop by USB, not through the PLC or the network. A network attacker cannot reach them."
2. "The voltage sensor measures at the motor side of the relay, not at the mains. So we see the actual state of the relay, on or off."
3. "A bad reading is reported as missing, never as a believable wrong number. Zero is a real value, so we never use it to mean unknown."

### 5.3 The IDS laptop (the brain)

"One laptop runs the whole detection system. Three collectors feed it."
- **The poller** reads the PLC over Modbus ten times a second. It reads the motor command and a heartbeat counter.
- **The sensor collector** reads the Arduino over USB.
- **The sniffer** listens passively to the network and counts packets, sources and message types.

"Every tenth of a second, the three streams are combined into one time-aligned snapshot called a feature frame. All the detection stages look at that frame."

### 5.4 Two screens, on purpose

- "The **HMI**, on port 5050, is the operator's screen to start and stop the motor. It has an animated flow diagram from SCADA to PLC to relay to motor."
- "The **IDS dashboard**, on port 5051, is the security view. It shows the seven stages, live graphs, and an incident log."

"We kept them separate because the security view should not depend on the thing it is watching."

### 5.5 The mirror registers (an important idea)

"A real plant displays its sensor values on the operator screen through the PLC. To model that, a small program called the bridge copies the real sensor readings into five PLC registers: voltage, current, speed, temperature and power. The operator screen reads these registers. An attacker can overwrite them. That is exactly the false data injection scenario: the screen shows a lie. Our system compares these registers to the real sensor values, which the attacker cannot reach."

### 5.6 The attack laptop

"A second laptop running Kali Linux plays the attacker. It sends the attacks from a different IP address. This matters, because our gateway decides who is trusted by IP address."

---

## 6. The seven detection stages (about 3 minutes)

"Think of airport security. First your ticket is checked. Then your bag is scanned. Then you walk through a metal detector. No single check catches everything, but together they cover each other's weaknesses. Our system works the same way. Every tenth of a second, a frame passes through seven stages."

| Stage | Name | The question it asks | Example catch |
|---|---|---|---|
| 1 | Network policy | Who is sending this? Is the message type and address allowed? | A message from an unknown IP, or a request for a strange address |
| 2 | Threshold | Is any sensor value outside its normal range? | Voltage far too high, current too large |
| 3 | Rate of change | Is a value changing faster than physically possible? | Temperature jumping 20 degrees in one second |
| 4 | Availability | Is the PLC alive? Is someone flooding it? | A heartbeat that stops, a flood of requests, a PLC that goes silent |
| 5 | Sequence and replay | Has this exact message been seen before? Is the motor toggling too fast for a human? | A recorded command played back; the switch flipped every half second |
| 6 | Physics validation | Does reality match what the PLC says? | A PLC says 250 V while the real sensor says 227 V |
| 7 | Machine learning | Does the combination of everything look like a known attack? | Patterns hard to write as a fixed rule |

### 6.1 Stage 6 in more depth (the heart of the project)

"Stage 6 has five checks, labelled 6a to 6e. The first two check the motor's behaviour."
- **6a, state consistency.** "If the PLC commanded ON, there must soon be current and rotation. If it commanded OFF, they must fall to zero. We allow a settling time, because a motor takes about 6 seconds to spin up and 15 seconds to coast down."
- **6b, transient signature.** "When a motor starts, current jumps and then settles. If the motor was commanded ON but no movement ever appears, or if there is movement with no command, something is wrong. This catches an attacker turning the shaft by hand."
- **6c, electrical identity.** "Power should equal voltage times current. If one PLC-reported value is faked, the numbers no longer fit together."
- **6e, mirror comparison.** "Each PLC-reported value must match the direct sensor, inside a tolerance. The tolerances are set from measured data."

"The tolerance is important. It is the 'stealth margin'. Below it, a very small change looks like normal noise and is not detected. Above it, it is caught. In our offline test of 38 windows, nothing was detected at half the tolerance, and everything was detected at twice the tolerance. So we know exactly how small an attack can be before we miss it, and that is a deliberate, controllable design choice."

### 6.2 Why seven stages and not just one smart one

- "Simple rules are explainable. An operator needs to know why an alarm rang."
- "Each stage catches what the others miss, and they cross-check each other."
- "Each stage is a small, separate piece of code, so we could test each one on its own and measure what each contributes."

---

## 7. How we calibrated the system (methodology, about 1 minute)

"We did not guess any threshold. Every limit comes from recorded data."

1. "We recorded the system in normal operation: **299,779 frames, about 8.3 hours**, including 171 motor on-off switches."
2. "We measured how the system behaves when the motor is idle and when it runs. For example, the idle current is about 0.06 amps; running current settles near 0.75 amps; the start-up spike is about 2 to 3 amps; running speed is about 16,000 to 16,800 RPM."
3. "We set each stage's limits from those measurements, then replayed all the recorded data through the stages to check they stay quiet."
4. "We then tested with real attacks from the Kali laptop and checked each attack was caught by the expected stage."

"We test in three levels. First, synthetic frames we built by hand to check the logic. Second, replay of recorded data. Third, live operation. The third level found problems the first two could not, and we will mention some of them later."

---

## 8. Active defence: the Security Gateway (about 2 minutes)

"Most detection projects only raise an alarm. We also built a gateway that sits between everyone and the PLC and can block traffic. Clients connect to the gateway on port 5502, and the gateway forwards allowed traffic to the PLC on port 502."

The gateway has an ON/OFF switch on the dashboard.

- **OFF means pure passthrough.** "Nothing is blocked. We use this for the 'before' demo, to show the attack working."
- **ON enforces three rules.**

| Rule | What it does | Why |
|---|---|---|
| A, allowlist | Blocks any source IP that is not on the trusted list | Stops an outside attacker, including one who sends a perfectly valid command |
| C, replay | Blocks an exact repeat of a recent message | Stops replay attacks |
| L, lockdown | After Stage 6 detects false data, blocks all writes from everyone, even trusted devices, until the operator clears it | Contains the damage while a human investigates |

"A blocked message returns a clear error, `BLOCKED BY SECURITY GATEWAY`, so the attacker, and our logs, know exactly what happened."

"A safety detail: lockdown only triggers on false-data alerts that last three readings in a row. We added that after a real incident, which we describe in the challenges section. A one-moment sensor glitch must not lock up a plant."

"We tested the rules in a test harness: 24 of 24 rule cases passed, and 12 of 12 lockdown cases passed. In a live test, 39 of 39 requests from the separate attack laptop were rejected. The extra delay the gateway adds was measured at 0.6 milliseconds on the same machine."

---

## 9. The attacks we built (about 1.5 minutes)

"We wrote five attack scripts. They run from the Kali laptop. They are the same types of attack described in the research."

| Attack | In plain words | How we catch it |
|---|---|---|
| Unauthorized write | A stranger sends 'motor ON'; it looks exactly like a real command | Gateway Rule A blocks it by source address |
| Write flood | Switching the relay on and off very fast; this can wear out the relay and motor | Stages 4 and 5 detect the rate; the gateway blocks it |
| Replay | A real captured command is sent again later | Stage 5 and gateway Rule C |
| False data injection | The attacker overwrites the readings the operator sees | Stage 6 compares with the real sensor |
| Stealthy creep | A value is changed slowly, step by step, to stay under alarm limits | Stage 6 plus the ML stage |

"The attack scripts run in a safe 'dry run' mode by default. They only attack for real when we tell them to, and they print the gateway address they are targeting, so there is never a doubt about which system is being attacked."

---

## 10. Live demo script (3 to 4 minutes)

Before the day, run through this twice. Run `python -m ids.netfix` on both laptops each time the network changes. Check that the dashboard is green. Keep a screen recording of the demo as a backup in case the WiFi fails.

**Roles:** one person talks, one person types.

### Step 1: show the normal state (30 seconds)
[Open the IDS dashboard.] "Everything is green. These graphs have two lines each: the real sensor, and the value the PLC reports. They overlap because nothing is wrong."

### Step 2: start the motor normally (30 seconds)
[Only if the team has agreed in advance.] [Use the HMI to start the motor.] "The operator starts the motor. Current jumps, speed rises, and the two lines follow each other. All stages stay green, because a normal command from a trusted device is normal."

### Step 3: attack with the gateway OFF (45 seconds)
[Switch the gateway OFF. On the Kali laptop, run an attack.] "With no protection, the attack works. The dashboard records an incident, but nothing stopped it."

### Step 4: the same attack with the gateway ON (45 seconds)
[Switch the gateway ON. Run the same attack again.] "Now the attacker gets `BLOCKED BY SECURITY GATEWAY`. The motor is not affected."

### Step 5: false data injection (60 seconds)
[Run the false-data attack on the voltage register.] "The attacker tells the PLC that the voltage is 250 volts. The operator screen would show 250. The real sensor still measures about 227. Stage 6 notices the mismatch in about a tenth of a second. The dashboard turns red, and the gateway locks down all writes."

### Step 6: recovery (20 seconds)
[Click 'Clear lockdown'.] "A human clears the lockdown after checking, and normal operation resumes."

### If something goes wrong
- "If a network setting changed, run `python -m ids.doctor`; it checks the common problems without changing anything."
- "If the Pi is unreachable, check that it is powered and on the same network, then use `hostname -I` on the Pi to confirm its address."
- "If the demo fails completely, say calmly: 'The network has changed since this morning. Here is a recording of the same demo from earlier.' Then play the recording. Staying calm earns more marks than the demo itself."

---

## 11. Results (about 2 minutes)

This section avoids repeating the machine learning detail, which is in the separate ML notes.

### 11.1 Key numbers

| Item | Result |
|---|---|
| Recorded normal data | 299,779 frames, 8.33 hours, 171 motor switches |
| Detection stages live | All 7, running since 18 September, with 2.4 million verdicts logged |
| Attack runs detected | 68 of 73 |
| Detection time | 0.11 to 0.8 seconds for most attack classes |
| False values beyond the tolerance, caught | 16 of 16 |
| Stage 6 response to a fake voltage | About 60 milliseconds |
| Injected false values caught | 0.12 to 0.40 seconds |
| Gateway rule tests | 24 of 24 passed |
| Gateway lockdown tests | 12 of 12 passed |
| Requests from the separate attacker laptop rejected | 39 of 39 |
| Added delay from the gateway | 0.6 ms (measured on one machine) |

### 11.2 How to read these results

- "The physics stage is our strongest result. It catches false data quickly, and we know its sensitivity limit."
- "The gateway behaves exactly as designed in every test we ran."
- "The one injection that was not detected wrote 0.0 amps when the true value was 0.06 amps. That is inside the tolerance of 0.15 amps. So that is the design limit working as intended, not a bug."

### 11.3 What we did not achieve

- "**O6, low false alarms.** We did not record a clean 6 to 12 hour baseline. Instead, we replayed all 8.3 hours of recordings. That gave 0.96 to 5.88 alert episodes per hour per stage. But those recordings contain our own test attacks and sensor faults that are labelled as normal, so these numbers are an upper bound, not a true false-alarm rate. We say it plainly: O6 is not demonstrated."
- "**O7, machine learning on unseen data.** The classifier needs more varied attack data. See the ML notes."
- "**Physical tampering.** Turning the shaft by hand was verified on synthetic data only, not live."

---

## 12. Engineering challenges we solved (about 2 minutes)

This section is very good for the Depth of Knowledge marks. It proves you built and debugged a real system. Pick three or four stories.

1. **The relay never switched.** "We first wired the relay to GPIO pin 22. It never worked. The reason: in OpenPLC's pin mapping, that pin is an input, not an output. We moved it to GPIO 14. The ladder program also had its coil bound to the wrong address. Both had to be fixed."
2. **A bypass would have defeated the whole project.** "At one point we drove the pin directly with a Python script. We reverted that, because the entire idea is that a Modbus write must actually move the relay. A bypass would make the comparison meaningless."
3. **The first current-and-voltage meter never responded.** "We abandoned the PZEM-004T meter after it gave no response with any setting, even though 230 V was present. We replaced it with an Arduino sensor hub, which also gave us temperature and speed."
4. **The temperature sensor read half the true value.** "The DHT11 sometimes reported 17 instead of 34 degrees for a few readings. It was inside the valid range, so a simple range check missed it. Our rate-of-change stage caught it. That was a nice, accidental proof that Stage 3 works."
5. **A timing race lost most of the motor switches.** "Switch detection ran on a different timer from the main loop, so three of four real switches were never seen. We moved it into the main loop and verified that every real switch is now caught."
6. **The bridge flooded our own detector.** "The bridge wrote five registers one by one, ten writes per second, which triggered our own write-flood alarm. We fixed it at the source by writing all five in one batch, rather than loosening the alarm."
7. **A trap in the labels.** "The attack script runs on a different machine from the recorder, so every recorded frame was labelled normal, even during attacks. We fixed this by labelling afterwards using time windows."
8. **Zero looks like an attack.** "We found that filling missing readings with zero created fake attack patterns. Accuracy was 0.25. Dropping those rows instead fixed it."
9. **A live false alarm taught us a safety rule.** "A current-sensor glitch of 6 amps for half a second was copied into the PLC register by the bridge. For two more readings the PLC value and the sensor disagreed. That tripped the lockdown. We fixed it by requiring the false-data alert to hold for three readings in a row."
10. **The system froze after a Pi reboot.** "After the Pi restarted, our poller and the HMI never reconnected, because the library's retry delay grows up to five minutes. All stages still looked green, so the system was silently blind. We fixed the reconnect logic and added an alert, `plc_unreachable`. We verified it with a real Pi reboot: the alert appeared about 4 seconds after the data stopped, and the system recovered about 2 seconds after OpenPLC came back."

"The lesson from the last one: the most dangerous failure is a silent one. We now alert when the data goes stale."

---

## 13. The IEC 104 extension (30 seconds, only if time or asked)

"Many electrical utilities use a different protocol, IEC 60870-5-104. We built a small outstation that accepts a single IEC 104 switch command and turns it into a Modbus write, so the same relay still switches through the PLC. We tested it live on the Pi: ON, then OFF, and the motor started and stopped. The IDS correctly stayed quiet, because a legitimate command is normal. We have not built attack detection for IEC 104. That is future work, and we do not claim it."

---

## 14. Conclusion and future work (45 seconds)

**Conclusion:**
"We built a working system, on real hardware, that detects attacks on a Modbus plant and blocks them. Our main finding is that combining network checks with independent physical sensors lets us catch attacks that a network-only system cannot see. We tested five attack types, and the core safety and physics features work as designed. We are open about what is still unproven: a long false-alarm baseline and a fully generalising machine learning stage."

**Future work:**
1. Record a long, varied normal baseline of 6 to 12 hours to measure the false-alarm rate properly.
2. Gather more varied attack data from the separate attack laptop to strengthen the ML stage.
3. Add detection for IEC 104 traffic and a gateway on its own port.
4. Use a mirrored switch port, so the sniffer sees traffic between other devices.
5. Add a thermal model to the physics stage with a better temperature sensor.
6. Test the physical tampering cases live, with the operator present.
7. Verify the speed sensor scale with a tachometer.

"Thank you. We are happy to take questions."

---

## 15. Who says what (suggested)

Adjust the split to your team size. The goal is that everyone speaks, and the hand-offs are smooth.

| Speaker | Sections | Hand-off line |
|---|---|---|
| A | 1, 2, 3, 4 | "Now [B] will show you what we built." |
| B | 5, 13 | "Now [C] will explain how the detection works." |
| C | 6, 7, 8, 9 | "Now [D] will show it working." |
| D | 10, 11, 12, 14 | "Thank you." |

Tips:
- When one person speaks, the others stand beside the rig and look at the judge, not at their phones.
- Everyone learns the elevator pitch and the three key sentences:
  1. "Modbus has no security."
  2. "An attacker can fake a packet, but cannot fake physics."
  3. "We report honest results, including what did not work."

---

## 16. Questions and answers

### About the problem and design

**Why Modbus?**
"It is the most widely used industrial protocol, and it has no security built in, so it is the best case to study. We also added a small IEC 104 extension to show the idea carries to other protocols."

**Why not just use a firewall?**
"A firewall allows or blocks by address and port. It cannot tell a real value from a fake one sent by a trusted device, and it cannot tell that the motor is not actually running. We check the content against reality."

**Why a Raspberry Pi and OpenPLC?**
"Both are low-cost and open source, so anyone can reproduce the setup. The Pi's GPIO pins let us connect a real relay and motor, so the attacks have a physical effect."

**Why a solid-state relay, not a mechanical one?**
"It switches silently and quickly, with no moving parts, and a small DC signal controls it. It also means a fast-toggle attack is a realistic threat. One thing we should be honest about: we did not fit a snubber or MOV across the relay, so a very fast flood is a risk to the hardware. The gateway blocks floods before they reach it."

**Why did you choose the MOSFET module over an optocoupler?**
"It works directly at 3.3 V logic and is simple to wire. It meets our needs for a low-voltage control signal."

**Is the motor safe?**
"The mains input has an RCCB and an MCB. The motor runs unloaded, and we only start it in short, planned tests."

### About the sensors

**Why separate sensors, and how do you know they cannot be attacked?**
"They connect by USB straight to the IDS laptop, not through the PLC or the network. A network attacker cannot reach them. Someone with physical access to the laptop is a different threat model."

**How accurate are the sensors?**
"Voltage is stable within about 0.1 V when running. Current is calibrated at start-up. Temperature uses a DHT11, which is coarse, about plus or minus 2 degrees. We chose thresholds that allow for that."

**Your speed reading is 16,000 RPM, but the motor is rated 18,000. Why?**
"A second magnet was added to the pickup, but the sensor's setting for pulses per revolution was not updated. So the absolute speed scale is unverified. This is a documented limitation. The detection still works, because it compares the sensor to the PLC copy, and both use the same scale."

**Why does the voltage read about 7 V when the relay is off?**
"The sensor measures a floating node on the motor side when the relay is open. A bleeder resistor would fix it, but the hardware is frozen. The thresholds account for this reading."

### About detection

**How do you decide the thresholds?**
"From recorded normal data, then checked by replaying the same data to make sure the stage stays quiet."

**What is the stealth margin?**
"The smallest change an attacker can make without our physics check noticing. It equals our tolerance, and we measured it: nothing detected at half the tolerance, everything detected at twice."

**Can an attacker go under the margin?**
"Yes, by design, tiny changes inside normal noise are ignored. That is the price of avoiding false alarms. The margin is tunable."

**What if the attacker fakes both the PLC value and the sensor value?**
"They would need to reach the Arduino link, which is USB to the IDS laptop. That is outside the network attack path."

**What happens if the Arduino sensor fails?**
"The affected stages report 'skip' and the system does not guess. If a core sensor is missing, we do not raise a false alarm, and we do not fake a value."

**What if the PLC is switched off or rebooted?**
"Stage 4 raises `plc_unreachable` about 4 seconds after the data stops, and the system reconnects by itself once the PLC returns. We verified this with a real reboot."

### About the gateway

**Does the gateway slow things down?**
"We measured 0.6 milliseconds on the same machine. We did not measure it on the real WiFi path, where network delay will matter more."

**What if the attacker uses a trusted IP address?**
"Then Rule A does not stop them, and we rely on the physics and sequence stages. An attacker who spoofs a trusted address is a recognised limit of IP-based control. A stronger design would use authentication, which Modbus lacks."

**What is lockdown, and could it lock the plant by mistake?**
"Lockdown blocks all writes after a false-data alert, so an attacker cannot do more harm. We made it require three alerts in a row, so a one-moment sensor glitch cannot trigger it. An operator clears it from the dashboard."

**Can the operator override the gateway?**
"Yes. The switch is on the dashboard. OFF is a plain passthrough."

### About method and results

**How do you know it works?**
"Three levels of testing: hand-built frames for logic, replay of recorded data, and live attacks from a separate laptop. We report which tests were live and which were offline."

**What about false alarms?**
"We did not run a clean 6 to 12 hour baseline, so we cannot claim a low false-alarm rate. We replayed 8.3 hours and counted episodes, which gives an upper bound. We say that clearly."

**How big is your dataset, and is it enough?**
"About 300,000 normal frames and 87 labelled attack runs. It is enough to set thresholds for the rule-based stages. It is not enough for the machine learning stage to generalise, and we say so."

**What would you do with more time?**
"Record a long varied baseline, gather more varied attacks from the second laptop, and add IEC 104 detection."

**Is this a product?**
"No, it is a proof of concept on a test bench. The ideas could be applied to a real plant, but real deployment needs more testing, hardened hosts and proper authentication."

### Tricky or tough questions

**What did each of you build?**
Prepare one sentence per person, for example: "[Name] built the sensor hub and wiring; [Name] built the detection stages; [Name] built the gateway and attacks; [Name] built the dashboard and HMI and wrote the report." Be truthful and specific.

**What is the novelty compared to existing work?**
"Combining three things on one low-cost real testbed: network checks, physics checks against independent sensors, and an active gateway. Many papers study one of them, often in simulation."

**Is the attack ethical, and was it safe?**
"All attacks were on our own isolated test bench, with the owner's knowledge, using scripts that run dry by default. We only used the real motor with the team's agreement."

**Why is your ML stage weaker than the others?**
"It needs more varied attack data. The other stages use fixed rules and physics, which do not depend on how many attacks we recorded."

**Why not use deep learning?**
"Our dataset is small. A simpler model is more suitable and easier to explain."

---

## 17. Things to avoid saying

- "It detects all attacks." It does not, and the report says so.
- "Zero false alarms." Not demonstrated.
- "It works with IEC 104 attacks." Only the command path was built.
- "The CDAC kit." It was abandoned and is out of scope.
- Anything about the speed-control goal. The team dropped it.
- Numbers that differ from the report. Quote only figures from this guide or the final report.
- Do not volunteer the unproven items as failures. State them calmly as limitations, with a reason and a fix.

## 18. Day-of checklist

**The day before**
- Charge both laptops. Check the Pi powers on and OpenPLC starts in RUN mode.
- Run `python -m ids.netfix` on both laptops, `python -m ids.doctor` on the IDS laptop.
- Allow inbound TCP 5502 through Windows Firewall on the IDS laptop (needs admin).
- Check the Pi's address; if it changed, update `plc.ip` through netfix.
- Rehearse the demo twice. Record a screen video as a backup.
- Print the poster, the report and this guide.

**On the day**
- Start the IDS before the judges arrive. Keep the gateway OFF at the start.
- Start the IDS with the gateway OFF after a Pi reboot, to avoid a start-up lockdown.
- Keep the dashboard on the screen facing the visitors.
- Keep water and a charger nearby.

**Safety**
- Nobody touches the mains wiring.
- Agree out loud before switching the motor on.
- Keep clear of the motor shaft while it runs.

## 19. Glossary

| Term | Meaning |
|---|---|
| SCADA | Supervisory Control and Data Acquisition: software that monitors and controls an industrial process |
| PLC | Programmable Logic Controller: a small industrial computer that reads sensors and switches outputs |
| HMI | Human Machine Interface: the operator's screen |
| Modbus TCP | A simple industrial protocol over a network, port 502, with no authentication |
| IDS | Intrusion Detection System |
| IPS | Intrusion Prevention System: detects and blocks |
| FDIA | False Data Injection Attack: the attacker sends fake readings |
| Replay attack | Re-sending a captured valid message |
| SSR | Solid-state relay: an electronic switch with no moving parts |
| RCCB | Residual Current Circuit Breaker: trips on earth leakage |
| MCB | Miniature Circuit Breaker: trips on overcurrent |
| Coil | A Modbus on/off output; coil 0 controls our relay |
| Holding register | A Modbus 16-bit value that can be read and written |
| Feature frame | One time-aligned snapshot of sensor, PLC and network data, made 10 times a second |
| Allowlist | The list of trusted source addresses |
| Stealth margin | The smallest attack change that goes undetected |
| Tolerance | How much two readings may differ before we call it a mismatch |
| Sniffer | A passive listener on the network |
| Lockdown | Blocking all writes after a false-data alert |
