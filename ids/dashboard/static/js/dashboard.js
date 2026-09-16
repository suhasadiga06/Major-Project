const POLL_MS = 1000;
const STALE_S = 5; // a card past this age reads dim, not necessarily wrong

const STAGE_ORDER = ["s1", "s2", "s3", "s4"];

const SENSORS = [
  { key: "voltage_v", ageKey: "pzem_age", label: "Voltage", unit: "V", digits: 1 },
  { key: "current_a", ageKey: "pzem_age", label: "Current", unit: "A", digits: 2 },
  { key: "temp_c", ageKey: "temp_age", label: "Temperature", unit: "°C", digits: 1 },
  { key: "rpm", ageKey: "rpm_age", label: "RPM", unit: "", digits: 0 },
  { key: "heartbeat_rate", ageKey: null, label: "Heartbeat", unit: "/s", digits: 1 },
  { key: "coil0_cmd", ageKey: "coil0_cmd_age", label: "SSR commanded", unit: "", digits: null },
];

const connBadge = document.getElementById("conn-badge");
const sensorGrid = document.getElementById("sensor-grid");
const stageGrid = document.getElementById("stage-grid");
const collectorStrip = document.getElementById("collector-strip");
const incidentBody = document.getElementById("incident-body");
const stats = document.getElementById("stats");

function fmtAge(age) {
  if (age === null || age === undefined) return "";
  if (age < 1) return "just now";
  if (age < 60) return `${age.toFixed(0)}s ago`;
  return `${(age / 60).toFixed(1)}m ago`;
}

function fmtValue(sensor, value) {
  if (value === null || value === undefined) return "—";
  if (sensor.digits === null) return value ? "ON" : "OFF";
  return `${value.toFixed(sensor.digits)}${sensor.unit ? " " + sensor.unit : ""}`;
}

function renderSensors(frame) {
  sensorGrid.innerHTML = "";
  for (const sensor of SENSORS) {
    const value = frame ? frame[sensor.key] : null;
    const age = frame && sensor.ageKey ? frame[sensor.ageKey] : null;
    const stale = age !== null && age !== undefined && age > STALE_S;

    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `
      <div class="card__label">${sensor.label}</div>
      <div class="card__value${stale || value === null ? " stale" : ""}">${fmtValue(sensor, value)}</div>
      <div class="card__age">${age !== null && age !== undefined ? fmtAge(age) : ""}</div>
    `;
    sensorGrid.appendChild(card);
  }
}

function renderStages(verdicts) {
  stageGrid.innerHTML = "";
  const byStage = Object.fromEntries((verdicts || []).map((v) => [v.stage, v]));

  for (const stage of STAGE_ORDER) {
    const v = byStage[stage];
    const state = v ? v.state : "skip";
    const card = document.createElement("div");
    card.className = "stage-card";
    card.dataset.state = state;

    let detail = "";
    if (v && v.state === "alert") {
      detail = `${v.alert_type} &middot; confidence ${(v.confidence * 100).toFixed(0)}%`;
    } else if (v && v.state === "skip") {
      detail = v.evidence && v.evidence.why ? v.evidence.why : "no data yet";
    }

    card.innerHTML = `
      <div class="stage-card__head">
        <div>
          <div class="stage-card__id">${stage.toUpperCase()}</div>
          <div class="stage-card__name">${v ? v.name : stage}</div>
        </div>
        <div class="stage-card__state">${state}</div>
      </div>
      <div class="stage-card__detail">${detail}</div>
    `;
    stageGrid.appendChild(card);
  }
}

function renderCollectors(collectors) {
  collectorStrip.innerHTML = "";
  for (const c of collectors || []) {
    const online = c.age !== null && c.age !== undefined && c.age < STALE_S;
    const badge = document.createElement("div");
    badge.className = "badge";
    badge.dataset.state = online ? "online" : "offline";
    badge.innerHTML = `
      <span class="badge__dot"></span>
      <span class="badge__label">${c.name} &middot; ${online ? fmtAge(c.age) : "no data"}</span>
    `;
    collectorStrip.appendChild(badge);
  }
}

function renderIncidents(incidents) {
  if (!incidents || incidents.length === 0) {
    incidentBody.innerHTML = '<tr><td class="empty" colspan="5">no incidents yet</td></tr>';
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

async function poll() {
  try {
    const res = await fetch("/api/status", { cache: "no-store" });
    if (!res.ok) throw new Error(`status ${res.status}`);
    const data = await res.json();

    connBadge.dataset.state = "online";
    connBadge.querySelector(".badge__label").textContent = data.running ? "running" : "stopped";

    renderSensors(data.frame);
    renderStages(data.verdicts);
    renderCollectors(data.collectors);
    renderIncidents(data.incidents);

    stats.textContent = `${data.tick_count} frames · ${data.rate_hz} Hz · up ${(data.uptime_s / 60).toFixed(1)} min`;
  } catch (err) {
    connBadge.dataset.state = "offline";
    connBadge.querySelector(".badge__label").textContent = "disconnected";
  }
}

poll();
setInterval(poll, POLL_MS);
