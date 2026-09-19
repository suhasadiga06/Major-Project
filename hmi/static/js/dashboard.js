const HISTORY_LEN = 60;

// Gauges show what the PLC reports (ids/bridge.py's FDIA-mirror registers,
// read over plain Modbus by hmi/plc_client.py) -- that's the correct thing
// for an HMI to display; the IDS dashboard is where sensor vs PLC-reported
// gets cross-checked against each other.
const CHARTS = [
  { key: "voltage_v", label: "Voltage", unit: "V", digits: 0, warn: 245, danger: 258 },
  { key: "current_a", label: "Current", unit: "A", digits: 2, warn: 3.5, danger: 4.5 },
  { key: "temp_c", label: "Temp", unit: "°C", digits: 1, warn: 40, danger: 45 },
  { key: "rpm", label: "RPM", unit: "", digits: 0, warn: 18000, danger: 19500 },
];

const STATUS_PILLS = [
  { key: "plc_connection", label: "PLC connection", good: ["online"], bad: ["offline"], text: { online: "ONLINE", offline: "OFFLINE" } },
  { key: "modbus_traffic", label: "Modbus traffic", good: ["normal"], bad: ["anomalous"], text: { normal: "NORMAL", anomalous: "ANOMALOUS" } },
  { key: "network_status", label: "Network status", good: ["secure"], bad: ["at_risk"], text: { secure: "SECURE", at_risk: "AT RISK" } },
  { key: "ids_status", label: "IDS status", good: ["active"], bad: ["offline"], text: { active: "ACTIVE", offline: "OFFLINE" } },
];

const history = {};
for (const c of CHARTS) history[c.key] = [];

function pushHistory(data) {
  for (const c of CHARTS) {
    const v = data ? data[c.key] : null;
    history[c.key].push(v === undefined ? null : v);
    if (history[c.key].length > HISTORY_LEN) history[c.key].shift();
  }
}

function lineChartSvg(points, color) {
  const w = 260;
  const h = 110;
  const pad = 6;
  const clean = points.filter((p) => p !== null && p !== undefined && Number.isFinite(p));
  if (clean.length < 2) {
    return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"></svg>`;
  }
  const min = Math.min(...clean);
  const max = Math.max(...clean);
  const span = max - min || 1;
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

  const lines = segments
    .map((s) => `<polyline points="${s.map(([px, py]) => `${px.toFixed(1)},${py.toFixed(1)}`).join(" ")}" />`)
    .join("");
  const fills = segments
    .map((s) => {
      const first = s[0];
      const last = s[s.length - 1];
      const pts = `${first[0].toFixed(1)},${h - pad} ` + s.map(([px, py]) => `${px.toFixed(1)},${py.toFixed(1)}`).join(" ") + ` ${last[0].toFixed(1)},${h - pad}`;
      return `<polygon points="${pts}" />`;
    })
    .join("");

  const gradId = `grad-${color.replace(/[^a-z0-9]/gi, "")}`;
  return `
    <svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">
      <defs>
        <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${color}" stop-opacity="0.35"></stop>
          <stop offset="100%" stop-color="${color}" stop-opacity="0"></stop>
        </linearGradient>
      </defs>
      <g fill="url(#${gradId})" stroke="none">${fills}</g>
      <g fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${lines}</g>
    </svg>
  `;
}

function zoneClass(value, cfg) {
  if (value === null || value === undefined || !Number.isFinite(value)) return "";
  if (cfg.danger !== undefined && value >= cfg.danger) return "zone-danger";
  if (cfg.warn !== undefined && value >= cfg.warn) return "zone-warning";
  return "";
}

function zoneColor(cls) {
  if (cls === "zone-danger") return "#ff5d5d";
  if (cls === "zone-warning") return "#ffb454";
  return "#33e0c8";
}

function fmtChartValue(value, cfg) {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${value.toFixed(cfg.digits)}${cfg.unit ? " " + cfg.unit : ""}`;
}

function renderCharts(data, stale) {
  const row = document.getElementById("chart-row");
  row.innerHTML = "";
  for (const cfg of CHARTS) {
    const value = data ? data[cfg.key] : null;
    const cls = stale ? "" : zoneClass(value, cfg);
    const card = document.createElement("div");
    card.className = "chart-card";
    card.innerHTML = `
      <div class="chart-card__head">
        <span class="chart-card__label">${cfg.label}</span>
        <span class="chart-card__value ${stale ? "stale" : cls}">${fmtChartValue(value, cfg)}</span>
      </div>
      <div class="chart-card__svg-wrap">${lineChartSvg(history[cfg.key], zoneColor(cls))}</div>
    `;
    row.appendChild(card);
  }
}

function renderStatusStrip(pills) {
  const strip = document.getElementById("status-strip");
  strip.innerHTML = "";
  if (!pills) return;

  for (const def of STATUS_PILLS) {
    const state = pills[def.key];
    const tone = def.good.includes(state) ? "good" : def.bad.includes(state) ? "bad" : "neutral";
    const text = state ? (def.text[state] || state.toUpperCase()) : "—";
    strip.insertAdjacentHTML("beforeend", `
      <div class="status-pill" data-tone="${tone}">
        <span class="status-pill__dot"></span>
        <span class="status-pill__text">
          <span class="status-pill__label">${def.label}</span>
          <span class="status-pill__value">${text}</span>
        </span>
      </div>
    `);
  }

  const anomalies = pills.anomalies;
  const alerts = pills.alerts;
  strip.insertAdjacentHTML("beforeend", `
    <div class="status-pill" data-tone="${anomalies ? "bad" : "neutral"}">
      <span class="status-pill__dot"></span>
      <span class="status-pill__text">
        <span class="status-pill__label">Anomalies</span>
        <span class="status-pill__value">${anomalies === null || anomalies === undefined ? "—" : anomalies}</span>
      </span>
    </div>
    <div class="status-pill" data-tone="${alerts ? "bad" : "neutral"}">
      <span class="status-pill__dot"></span>
      <span class="status-pill__text">
        <span class="status-pill__label">Alerts</span>
        <span class="status-pill__value">${alerts === null || alerts === undefined ? "—" : alerts}</span>
      </span>
    </div>
  `);
}

(() => {
  const hmi = document.querySelector(".hmi");
  const stateLabel = document.getElementById("state-label");
  const connBadge = document.getElementById("conn-badge");
  const connLabel = connBadge.querySelector(".badge__label");
  const toggleBtn = document.getElementById("toggle-btn");
  const toggleText = document.getElementById("toggle-text");
  const heartbeatValue = document.getElementById("heartbeat-value");
  const loadValue = document.getElementById("load-value");
  const updatedValue = document.getElementById("updated-value");
  const linkPower = document.getElementById("link-power");

  let running = false;
  let pending = false;

  function setRunning(isRunning) {
    running = isRunning;
    hmi.dataset.running = String(isRunning);
    stateLabel.textContent = isRunning ? "RUNNING" : "STOPPED";
    toggleBtn.setAttribute("aria-checked", String(isRunning));
    toggleText.textContent = isRunning ? "TURN OFF" : "TURN ON";
    linkPower.dataset.active = String(isRunning);
  }

  function setConnection(online) {
    connBadge.dataset.state = online ? "online" : "offline";
    connLabel.textContent = online ? "plc online" : "plc unreachable";
    toggleBtn.disabled = !online;
  }

  function stampUpdated() {
    const now = new Date();
    updatedValue.textContent = now.toLocaleTimeString([], {
      hour12: false,
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  }

  async function poll() {
    try {
      const res = await fetch("/api/status");
      const data = await res.json();
      setConnection(Boolean(data.connected));
      if (data.connected && !pending) {
        setRunning(Boolean(data.running));
      }
      if (data.connected) {
        heartbeatValue.textContent = data.heartbeat ?? "—";
        loadValue.textContent = Number.isFinite(data.power_w) ? `${data.power_w.toFixed(0)} W` : "—";
        stampUpdated();
      } else {
        heartbeatValue.textContent = "—";
        loadValue.textContent = "—";
      }
      pushHistory(data.connected ? data : null);
      renderCharts(data, !data.connected);
      renderStatusStrip(data.pills);
    } catch (err) {
      setConnection(false);
      pushHistory(null);
      renderCharts(null, true);
      renderStatusStrip(null);
    }
  }

  async function toggle() {
    if (toggleBtn.disabled || pending) return;
    pending = true;
    const desired = !running;
    setRunning(desired); // optimistic — the physical SSR follows once the write lands
    try {
      const res = await fetch("/api/motor", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ on: desired }),
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setRunning(!desired); // write failed — roll back the optimistic flip
      } else {
        stampUpdated();
      }
    } catch (err) {
      setRunning(!desired);
    } finally {
      pending = false;
    }
  }

  toggleBtn.addEventListener("click", toggle);

  poll();
  setInterval(poll, 1000);
})();
