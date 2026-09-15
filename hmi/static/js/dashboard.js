(() => {
  const panel = document.querySelector(".panel");
  const rotor = document.getElementById("rotor");
  const shaftStripes = document.getElementById("shaft-stripes");
  const assembly = document.getElementById("motor-assembly");
  const stateLabel = document.getElementById("state-label");
  const connBadge = document.getElementById("conn-badge");
  const connLabel = connBadge.querySelector(".badge__label");
  const toggleBtn = document.getElementById("toggle-btn");
  const toggleText = document.getElementById("toggle-text");
  const heartbeatValue = document.getElementById("heartbeat-value");
  const targetValue = document.getElementById("target-value");
  const updatedValue = document.getElementById("updated-value");

  const COUPLING_CX = 266;
  const COUPLING_CY = 100;
  const STRIPE_PERIOD = 14; // px between stripes — keep offset bounded to this
  const MAX_VELOCITY = 6.2; // deg per animation frame at full speed
  const STRIPE_SPEED = 0.42; // px per animation frame, scaled with velocity below
  const ACCEL = 0.045; // how fast velocity eases toward its target each frame

  let angle = 0;
  let stripeOffset = 0;
  let frame = 0;
  let velocity = 0;
  let running = false; // last known/desired motor state, drives the animation
  let pending = false; // a toggle request is in flight

  function spin() {
    frame += 1;
    const target = running ? MAX_VELOCITY : 0;
    velocity += (target - velocity) * ACCEL;

    angle = (angle + velocity) % 360;
    rotor.setAttribute("transform", `rotate(${angle.toFixed(2)} ${COUPLING_CX} ${COUPLING_CY})`);

    const speedFraction = velocity / MAX_VELOCITY;
    stripeOffset = (stripeOffset + velocity * STRIPE_SPEED) % STRIPE_PERIOD;
    shaftStripes.setAttribute("transform", `translate(${-stripeOffset.toFixed(2)} 0)`);

    // subtle running "hum" — jitter amplitude ramps with speed, silent at rest
    const jAmp = speedFraction * 1.1;
    const jx = Math.sin(frame * 0.9) * jAmp;
    const jy = Math.sin(frame * 1.34) * jAmp * 0.4;
    assembly.setAttribute("transform", `translate(${jx.toFixed(2)} ${jy.toFixed(2)})`);

    requestAnimationFrame(spin);
  }
  requestAnimationFrame(spin);

  function setRunning(isRunning) {
    running = isRunning;
    panel.dataset.running = String(isRunning);
    stateLabel.textContent = isRunning ? "RUNNING" : "STOPPED";
    toggleBtn.setAttribute("aria-checked", String(isRunning));
    toggleText.textContent = isRunning ? "TURN OFF" : "TURN ON";
    targetValue.textContent = isRunning ? "ON" : "OFF";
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
        stampUpdated();
      } else {
        heartbeatValue.textContent = "—";
      }
    } catch (err) {
      setConnection(false);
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
