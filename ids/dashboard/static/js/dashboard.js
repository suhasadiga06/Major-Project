const POLL_MS = 1000;
// Stage verdicts are per-tick (10 Hz) but the page samples once per POLL_MS, and a
// real attack is only 1-3 alerting ticks (~0.1-0.3 s) -- without a hold, the cards
// and hero ring read "OK" during most attacks even though the incident was logged.
const ALERT_HOLD_S = 10;
const STALE_S = 5; // a card past this age reads dim, not necessarily wrong
const HISTORY_LEN = 40;

const STAGE_ORDER = ["s1", "s2", "s3", "s4", "s5", "s6", "s7"];
const SHADOW_STAGES = []; // Stage 7 taken live 2026-09-18 -- see ids/run.py

// Human-readable stage names for the dashboard -- deliberately no "s1"/"s2"
// codes shown anywhere in the UI, only what each stage actually does.
const STAGE_LABELS = {
  s1: "Network policy",
  s2: "Threshold",
  s3: "Rate of change",
  s4: "Availability",
  s5: "Sequence & replay",
  s6: "Physics validation",
  s7: "ML classifier",
  gateway: "Security gateway",
};

// Each pair overlays the direct (ground-truth) sensor reading against the
// PLC-mirrored one (ids/bridge.py) -- a divergence between the two lines IS
// an FDIA attack, visually, without reading a single number.
const CHART_PAIRS = [
  { key: "voltage", label: "Voltage", sensor: "voltage_v", plc: "plc_voltage_v", ageKey: "pzem_age", unit: "V", digits: 1 },
  { key: "current", label: "Current", sensor: "current_a", plc: "plc_current_a", ageKey: "pzem_age", unit: "A", digits: 2 },
  { key: "temp", label: "Temperature", sensor: "temp_c", plc: "plc_temp_c", ageKey: "temp_age", unit: "°C", digits: 1 },
  { key: "rpm", label: "RPM", sensor: "rpm", plc: "plc_rpm", ageKey: "rpm_age", unit: "", digits: 0 },
];

const history = {};
for (const c of CHART_PAIRS) {
  history[c.sensor] = [];
  history[c.plc] = [];
}

const gatewayToggle = document.getElementById("gateway-toggle");
const gatewayToggleState = document.getElementById("gateway-toggle-state");
const lockdownBanner = document.getElementById("lockdown-banner");
const lockdownClear = document.getElementById("lockdown-clear");
const connBadge = document.getElementById("conn-badge");
const clockEl = document.getElementById("clock");
const chartGrid = document.getElementById("chart-grid");
const stageGrid = document.getElementById("stage-grid");
const heroRingValue = document.getElementById("hero-ring-value");
const heroTitle = document.getElementById("hero-title");
const heroSub = document.getElementById("hero-sub");
const collectorStrip = document.getElementById("collector-strip");
const incidentBody = document.getElementById("incident-body");
const statFrames = document.getElementById("stat-frames");
const statRate = document.getElementById("stat-rate");
const statUptime = document.getElementById("stat-uptime");
const statCoil0 = document.getElementById("stat-coil0");
const statHeartbeat = document.getElementById("stat-heartbeat");
const statPower = document.getElementById("stat-power");

function fmtAge(age) {
  if (age === null || age === undefined) return "";
  if (age < 1) return "just now";
  if (age < 60) return `${age.toFixed(0)}s ago`;
  return `${(age / 60).toFixed(1)}m ago`;
}

function fmtNum(value, digits, unit) {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${value.toFixed(digits)}${unit ? " " + unit : ""}`;
}

function dualLineSvg(sensorPoints, plcPoints) {
  const w = 220;
  const h = 90;
  const all = [...sensorPoints, ...plcPoints].filter((p) => p !== null && p !== undefined && Number.isFinite(p));
  if (all.length < 2) {
    return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"></svg>`;
  }
  const min = Math.min(...all);
  const max = Math.max(...all);
  const span = max - min || 1;
  const pad = 4;

  function toPath(points, cls) {
    const step = (w - pad * 2) / (points.length - 1);
    let x = pad;
    const coords = points.map((p) => {
      const px = x;
      x += step;
      if (p === null || p === undefined || !Number.isFinite(p)) return null;
      const py = h - pad - ((p - min) / span) * (h - pad * 2);
      return [px, py];
    });
    const segments = [];
    let seg = [];
    for (const c of coords) {
      if (c === null) {
        if (seg.length > 1) segments.push(seg);
        seg = [];
      } else {
        seg.push(c);
      }
    }
    if (seg.length > 1) segments.push(seg);
    return segments
      .map((s) => `<polyline class="${cls}" points="${s.map(([px, py]) => `${px.toFixed(1)},${py.toFixed(1)}`).join(" ")}" />`)
      .join("");
  }

  return `
    <svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" fill="none" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
      <g stroke="var(--plc-line)" stroke-dasharray="4 3">${toPath(plcPoints, "plc")}</g>
      <g stroke="var(--accent)">${toPath(sensorPoints, "sensor")}</g>
    </svg>
  `;
}

function pushHistory(frame) {
  for (const key of Object.keys(history)) {
    const value = frame ? frame[key] : null;
    history[key].push(value === undefined ? null : value);
    if (history[key].length > HISTORY_LEN) history[key].shift();
  }
}

function renderCharts(frame) {
  chartGrid.innerHTML = "";
  for (const c of CHART_PAIRS) {
    const sensorVal = frame ? frame[c.sensor] : null;
    const plcVal = frame ? frame[c.plc] : null;
    const age = frame && c.ageKey ? frame[c.ageKey] : null;
    const stale = age !== null && age !== undefined && age > STALE_S;

    const card = document.createElement("div");
    card.className = "chart-card";
    card.innerHTML = `
      <div class="chart-card__head">
        <span class="chart-card__label">${c.label}</span>
        <span class="chart-card__values">
          <span class="v-sensor${stale ? " stale" : ""}">${fmtNum(sensorVal, c.digits, c.unit)}</span>
          <span class="v-plc${stale ? " stale" : ""}">${fmtNum(plcVal, c.digits, c.unit)}</span>
        </span>
      </div>
      <div class="chart-card__svg-wrap">${dualLineSvg(history[c.sensor], history[c.plc])}</div>
      <div class="chart-legend">
        <span><span class="dot sensor"></span>sensor (ground truth)</span>
        <span><span class="dot plc"></span>PLC-reported</span>
      </div>
    `;
    chartGrid.appendChild(card);
  }
}

function renderExtraStats(frame) {
  const coil0 = frame ? frame.coil0_cmd : null;
  statCoil0.textContent = coil0 === null || coil0 === undefined ? "—" : coil0 ? "ON" : "OFF";
  const hbRate = frame ? frame.heartbeat_rate : null;
  statHeartbeat.textContent = hbRate === null || hbRate === undefined || !Number.isFinite(hbRate) ? "—" : `${hbRate.toFixed(1)}/s`;
  const power = frame ? frame.plc_power_w : null;
  statPower.textContent = power === null || power === undefined || !Number.isFinite(power) ? "—" : `${power.toFixed(1)} W`;
}

function heldAlerts(incidents, nowTs) {
  // newest recent incident per stage, judged against the server's own clock (frame.ts)
  const held = {};
  if (!Number.isFinite(nowTs)) return held;
  for (const inc of incidents || []) {   // API returns newest first
    if (nowTs - inc.ts > ALERT_HOLD_S) continue;
    (inc.stages || []).forEach((stage, i) => {
      if (!held[stage]) {
        held[stage] = { stage, state: "alert", held: true,
          alert_type: (inc.alert_types || [])[i] || (inc.alert_types || [])[0] || "alert",
          confidence: inc.confidence };
      }
    });
  }
  return held;
}

function renderStages(verdicts, incidents, nowTs) {
  stageGrid.innerHTML = "";
  const byStage = Object.fromEntries((verdicts || []).map((v) => [v.stage, v]));
  const held = heldAlerts(incidents, nowTs);
  for (const stage of Object.keys(held)) {
    if (!byStage[stage] || byStage[stage].state !== "alert") byStage[stage] = held[stage];
  }
  let alerting = 0;

  for (const stage of STAGE_ORDER) {
    const v = byStage[stage];
    const state = v ? v.state : "skip";
    const isShadow = SHADOW_STAGES.includes(stage);
    // Shadow-mode stages (Stage 7 -- see ids/fusion.py) are computed and
    // shown like any other, but don't count toward the hero ALERT banner:
    // its false-positive rate isn't calibrated yet, so treating its alerts
    // as real incidents here would cry wolf on the one glance-at-it view.
    if (state === "alert" && !isShadow) alerting += 1;

    const card = document.createElement("div");
    card.className = "stage-card";
    card.dataset.state = state;

    let detail = "";
    let barPct = 0;
    if (v && v.state === "alert") {
      detail = `${v.alert_type} &middot; confidence ${(v.confidence * 100).toFixed(0)}%${v.held ? " &middot; latched" : ""}`;
      barPct = Math.max(4, v.confidence * 100);
    } else if (v && v.state === "skip") {
      detail = v.evidence && v.evidence.why ? v.evidence.why : "No data yet";
      barPct = 0;
    } else if (v && v.state === "ok") {
      detail = "Nominal";
      barPct = 100;
    }

    card.innerHTML = `
      <div class="stage-card__head">
        <div class="stage-card__name">${STAGE_LABELS[stage] || stage}</div>
        <div class="stage-card__state">${state}</div>
      </div>
      <div class="stage-card__detail">${detail}${isShadow ? ' <span class="pill multi">shadow mode</span>' : ""}</div>
      <div class="stage-card__bar-track"><div class="stage-card__bar-fill" style="width:${barPct}%"></div></div>
    `;
    stageGrid.appendChild(card);
  }

  return alerting;
}

function renderHero(alerting, running) {
  if (!running) {
    heroRingValue.dataset.state = "";
    heroTitle.textContent = "—";
    heroTitle.dataset.state = "";
    heroSub.textContent = "Pipeline not running";
    return;
  }
  if (alerting > 0) {
    heroRingValue.dataset.state = "alert";
    heroTitle.dataset.state = "alert";
    heroTitle.textContent = "ALERT";
    const countedStages = STAGE_ORDER.length - SHADOW_STAGES.length;
    heroSub.textContent = `${alerting} of ${countedStages} stage${alerting > 1 ? "s" : ""} alerting`;
  } else {
    heroRingValue.dataset.state = "ok";
    heroTitle.dataset.state = "ok";
    heroTitle.textContent = "OK";
    heroSub.textContent = "All systems normal";
  }
}

function renderCollectors(collectors) {
  collectorStrip.innerHTML = "";
  if (!collectors || collectors.length === 0) {
    collectorStrip.innerHTML = '<div class="collector-row"><span class="collector-row__age">none registered</span></div>';
    return;
  }
  for (const c of collectors) {
    const online = c.age !== null && c.age !== undefined && c.age < STALE_S;
    const row = document.createElement("div");
    row.className = "collector-row";
    row.innerHTML = `
      <span class="collector-row__name">
        <span class="badge__dot" style="background:${online ? "var(--success)" : "var(--danger)"}"></span>
        <span class="collector-row__name">${c.name}</span>
      </span>
      <span class="collector-row__age">${online ? fmtAge(c.age) : "no data"}</span>
    `;
    collectorStrip.appendChild(row);
  }
}

function renderIncidents(incidents) {
  if (!incidents || incidents.length === 0) {
    incidentBody.innerHTML = '<tr><td class="empty" colspan="5">No incidents yet</td></tr>';
    return;
  }
  incidentBody.innerHTML = incidents
    .map((inc) => {
      const time = new Date(inc.ts * 1000).toLocaleTimeString();
      return `
        <tr>
          <td class="mono">${time}</td>
          <td>${inc.stages.map((s) => STAGE_LABELS[s] || s).join(", ")}</td>
          <td>${inc.alert_types.join(", ")}</td>
          <td>${(inc.confidence * 100).toFixed(0)}%</td>
          <td>${inc.multi_stage ? '<span class="pill multi">multi-stage</span>' : ""}</td>
        </tr>
      `;
    })
    .join("");
}

function renderGatewayState(enabled, address) {
  gatewayToggle.dataset.state = enabled ? "on" : "off";
  gatewayToggle.setAttribute("aria-pressed", String(enabled));
  gatewayToggleState.textContent = enabled ? "ON" : "OFF";
  if (address) {
    const el = document.getElementById("gateway-toggle-addr");
    if (el) el.textContent = ` · ${address}`;
    gatewayToggle.title = `Controls the gateway at ${address} -- the address attack scripts print as "routing through the gateway at ..."`;
  }
}

function renderLockdown(lockdown) {
  lockdownBanner.hidden = !lockdown;
}

async function pollGatewayState() {
  try {
    const res = await fetch("/api/gateway/state", { cache: "no-store" });
    if (!res.ok) throw new Error(`status ${res.status}`);
    const data = await res.json();
    renderGatewayState(data.security_enabled, data.gateway_address);
    renderLockdown(data.lockdown);
  } catch (err) {
    gatewayToggle.dataset.state = "unknown";
    gatewayToggleState.textContent = "?";
  }
}

gatewayToggle.addEventListener("click", async () => {
  gatewayToggle.disabled = true;
  try {
    // Send the state this click MEANS (the opposite of what is on screen), not
    // "flip whatever the server has" -- see server.py.
    const wantEnabled = gatewayToggle.getAttribute("aria-pressed") !== "true";
    const res = await fetch("/api/gateway/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled: wantEnabled }),
    });
    const data = await res.json();
    renderGatewayState(data.security_enabled, data.gateway_address);
    renderLockdown(data.lockdown);
  } catch (err) {
    // leave the last-known state showing; next poll will resync
  } finally {
    gatewayToggle.disabled = false;
  }
});

lockdownClear.addEventListener("click", async () => {
  lockdownClear.disabled = true;
  try {
    const res = await fetch("/api/gateway/clear_lockdown", { method: "POST" });
    const data = await res.json();
    renderLockdown(data.lockdown);
  } catch (err) {
    // leave the banner showing; next poll will resync
  } finally {
    lockdownClear.disabled = false;
  }
});

function tickClock() {
  clockEl.textContent = new Date().toLocaleTimeString();
}

async function poll() {
  try {
    const res = await fetch("/api/status", { cache: "no-store" });
    if (!res.ok) throw new Error(`status ${res.status}`);
    const data = await res.json();

    connBadge.dataset.state = "online";
    connBadge.querySelector(".badge__label").textContent = data.running ? "running" : "stopped";

    pushHistory(data.frame);
    renderCharts(data.frame);
    renderExtraStats(data.frame);
    const alerting = renderStages(data.verdicts, data.incidents, data.frame && data.frame.ts);
    renderHero(alerting, data.running);
    renderCollectors(data.collectors);
    renderIncidents(data.incidents);

    statFrames.textContent = data.tick_count.toLocaleString();
    statRate.textContent = `${data.rate_hz} Hz`;
    statUptime.textContent = `${(data.uptime_s / 60).toFixed(1)} min`;
  } catch (err) {
    connBadge.dataset.state = "offline";
    connBadge.querySelector(".badge__label").textContent = "disconnected";
  }
}

tickClock();
setInterval(tickClock, 1000);
poll();
setInterval(poll, POLL_MS);
pollGatewayState();
setInterval(pollGatewayState, POLL_MS);
