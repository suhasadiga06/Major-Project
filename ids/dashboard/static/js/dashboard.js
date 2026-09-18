const POLL_MS = 1000;
const STALE_S = 5; // a card past this age reads dim, not necessarily wrong
const HISTORY_LEN = 40;

const STAGE_ORDER = ["s1", "s2", "s3", "s4", "s5", "s6", "s7"];
const SHADOW_STAGES = ["s7"]; // computed live, excluded from incident-triggering -- see ids/fusion.py

const KPIS = [
  { key: "voltage_v", ageKey: "pzem_age", label: "Voltage (sensor)", unit: "V", digits: 1, spark: true },
  { key: "plc_voltage_v", ageKey: "plc_mirror_age", label: "Voltage (PLC-reported)", unit: "V", digits: 1, spark: true },
  { key: "current_a", ageKey: "pzem_age", label: "Current (sensor)", unit: "A", digits: 2, spark: true },
  { key: "plc_current_a", ageKey: "plc_mirror_age", label: "Current (PLC-reported)", unit: "A", digits: 2, spark: true },
  { key: "temp_c", ageKey: "temp_age", label: "Temperature (sensor)", unit: "°C", digits: 1, spark: true },
  { key: "plc_temp_c", ageKey: "plc_mirror_age", label: "Temperature (PLC-reported)", unit: "°C", digits: 1, spark: true },
  { key: "rpm", ageKey: "rpm_age", label: "RPM (sensor)", unit: "", digits: 0, spark: true },
  { key: "plc_rpm", ageKey: "plc_mirror_age", label: "RPM (PLC-reported)", unit: "", digits: 0, spark: true },
  { key: "plc_power_w", ageKey: "plc_mirror_age", label: "Power (PLC-reported)", unit: "W", digits: 1, spark: true },
  { key: "heartbeat_rate", ageKey: null, label: "Heartbeat", unit: "/s", digits: 1, spark: false },
  { key: "coil0_cmd", ageKey: "coil0_cmd_age", label: "SSR commanded", unit: "", digits: null, spark: false },
];

const history = Object.fromEntries(KPIS.filter((k) => k.spark).map((k) => [k.key, []]));

const gatewayToggle = document.getElementById("gateway-toggle");
const gatewayToggleState = document.getElementById("gateway-toggle-state");
const connBadge = document.getElementById("conn-badge");
const clockEl = document.getElementById("clock");
const kpiGrid = document.getElementById("kpi-grid");
const stageGrid = document.getElementById("stage-grid");
const heroRingValue = document.getElementById("hero-ring-value");
const heroTitle = document.getElementById("hero-title");
const heroSub = document.getElementById("hero-sub");
const collectorStrip = document.getElementById("collector-strip");
const incidentBody = document.getElementById("incident-body");
const statFrames = document.getElementById("stat-frames");
const statRate = document.getElementById("stat-rate");
const statUptime = document.getElementById("stat-uptime");

function fmtAge(age) {
  if (age === null || age === undefined) return "";
  if (age < 1) return "just now";
  if (age < 60) return `${age.toFixed(0)}s ago`;
  return `${(age / 60).toFixed(1)}m ago`;
}

function fmtValue(kpi, value) {
  if (value === null || value === undefined) return "—";
  if (kpi.digits === null) return value ? "ON" : "OFF";
  return `${value.toFixed(kpi.digits)}${kpi.unit ? " " + kpi.unit : ""}`;
}

function sparkline(points) {
  const w = 64;
  const h = 24;
  const clean = points.filter((p) => p !== null && p !== undefined && Number.isFinite(p));
  if (clean.length < 2) return "";
  const min = Math.min(...clean);
  const max = Math.max(...clean);
  const span = max - min || 1;
  const step = w / (points.length - 1);
  let x = 0;
  const coords = points.map((p) => {
    const px = x;
    x += step;
    if (p === null || p === undefined || !Number.isFinite(p)) return null;
    const py = h - 2 - ((p - min) / span) * (h - 4);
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
  const paths = segments
    .map((s) => `<polyline points="${s.map(([px, py]) => `${px.toFixed(1)},${py.toFixed(1)}`).join(" ")}" />`)
    .join("");
  return `<svg class="kpi__spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none" stroke="var(--accent)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">${paths}</svg>`;
}

function pushHistory(frame) {
  for (const key of Object.keys(history)) {
    const value = frame ? frame[key] : null;
    history[key].push(value === undefined ? null : value);
    if (history[key].length > HISTORY_LEN) history[key].shift();
  }
}

function renderKpis(frame) {
  kpiGrid.innerHTML = "";
  for (const kpi of KPIS) {
    const value = frame ? frame[kpi.key] : null;
    const age = frame && kpi.ageKey ? frame[kpi.ageKey] : null;
    const stale = age !== null && age !== undefined && age > STALE_S;

    const card = document.createElement("div");
    card.className = "kpi";
    const sparkHtml = kpi.spark ? sparkline(history[kpi.key]) : "";
    card.innerHTML = `
      <div class="kpi__label">${kpi.label}</div>
      <div class="kpi__row">
        <div class="kpi__value${stale || value === null ? " stale" : ""}">${fmtValue(kpi, value)}</div>
        ${sparkHtml}
      </div>
      <div class="kpi__age">${age !== null && age !== undefined ? fmtAge(age) : ""}</div>
    `;
    kpiGrid.appendChild(card);
  }
}

function renderStages(verdicts) {
  stageGrid.innerHTML = "";
  const byStage = Object.fromEntries((verdicts || []).map((v) => [v.stage, v]));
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
      detail = `${v.alert_type} &middot; confidence ${(v.confidence * 100).toFixed(0)}%`;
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
        <div>
          <div class="stage-card__id">${stage.toUpperCase()}</div>
          <div class="stage-card__name">${v ? v.name : stage}</div>
        </div>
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
      <span class="badge" data-state="${online ? "online" : "offline"}" style="border:none; padding:0; background:none;">
        <span class="badge__dot"></span>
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
          <td>${inc.stages.join(", ")}</td>
          <td>${inc.alert_types.join(", ")}</td>
          <td>${(inc.confidence * 100).toFixed(0)}%</td>
          <td>${inc.multi_stage ? '<span class="pill multi">multi-stage</span>' : ""}</td>
        </tr>
      `;
    })
    .join("");
}

function renderGatewayState(enabled) {
  gatewayToggle.dataset.state = enabled ? "on" : "off";
  gatewayToggle.setAttribute("aria-pressed", String(enabled));
  gatewayToggleState.textContent = enabled ? "ON" : "OFF";
}

async function pollGatewayState() {
  try {
    const res = await fetch("/api/gateway/state", { cache: "no-store" });
    if (!res.ok) throw new Error(`status ${res.status}`);
    const data = await res.json();
    renderGatewayState(data.security_enabled);
  } catch (err) {
    gatewayToggle.dataset.state = "unknown";
    gatewayToggleState.textContent = "?";
  }
}

gatewayToggle.addEventListener("click", async () => {
  gatewayToggle.disabled = true;
  try {
    const res = await fetch("/api/gateway/toggle", { method: "POST" });
    const data = await res.json();
    renderGatewayState(data.security_enabled);
  } catch (err) {
    // leave the last-known state showing; next poll will resync
  } finally {
    gatewayToggle.disabled = false;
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
    renderKpis(data.frame);
    const alerting = renderStages(data.verdicts);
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
