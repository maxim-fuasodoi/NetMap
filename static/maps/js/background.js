// Фон: сеть из точек и связей

const TAU = Math.PI * 2;
const MAX_DPR = 2;
const LINK_DISTANCE = 140;
const POINTER_DISTANCE = 170;
const NODE_DENSITY = 1 / 22000;
const MIN_NODES = 24;
const MAX_NODES = 70;
const DRIFT_SPEED = 12;
const MAX_STEP = 0.05;
const EDGE_MARGIN = 60;

function readTheme(canvas) {
  const styles = getComputedStyle(canvas);
  return {
    node: styles.getPropertyValue("--net-node-rgb").trim() || "47, 107, 255",
    line: styles.getPropertyValue("--net-line-rgb").trim() || "47, 107, 255",
    nodeAlpha: Number(styles.getPropertyValue("--net-node-alpha")) || 0.4,
    lineAlpha: Number(styles.getPropertyValue("--net-line-alpha")) || 0.13,
  };
}

function createGlow(rgb) {
  const size = 64;
  const sprite = document.createElement("canvas");
  sprite.width = size;
  sprite.height = size;
  const context = sprite.getContext("2d");
  const gradient = context.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  gradient.addColorStop(0, `rgba(${rgb}, 0.5)`);
  gradient.addColorStop(1, `rgba(${rgb}, 0)`);
  context.fillStyle = gradient;
  context.fillRect(0, 0, size, size);
  return sprite;
}

function createNode(width, height) {
  const angle = Math.random() * TAU;
  return {
    x: Math.random() * width,
    y: Math.random() * height,
    vx: Math.cos(angle) * DRIFT_SPEED,
    vy: Math.sin(angle) * DRIFT_SPEED,
    radius: 1.2 + Math.random() * 1.8,
    age: 0,
    ttl: 10 + Math.random() * 12,
  };
}

function fadeOf(node) {
  return Math.sin(Math.PI * Math.min(node.age / node.ttl, 1));
}

function createBackground(canvas) {
  const context = canvas.getContext("2d");
  if (!context) return null;

  const theme = readTheme(canvas);
  const glow = createGlow(theme.node);
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const interactive = !canvas.classList.contains("nav-background");

  let width = 0;
  let height = 0;
  let nodes = [];
  let pointer = null;
  let frameId = 0;
  let lastTime = 0;
  let resizeTimer = 0;

  function syncNodeCount() {
    const target = Math.max(
      MIN_NODES,
      Math.min(MAX_NODES, Math.round(width * height * NODE_DENSITY)),
    );
    while (nodes.length < target) {
      const node = createNode(width, height);
      node.age = Math.random() * node.ttl;
      nodes.push(node);
    }
    if (nodes.length > target) nodes = nodes.slice(0, target);
  }

  function resize() {
    const ratio = Math.min(window.devicePixelRatio || 1, MAX_DPR);
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    syncNodeCount();
  }

  function moveNodes(delta) {
    for (const node of nodes) {
      node.x += node.vx * delta;
      node.y += node.vy * delta;
      node.age += delta;
      if (node.age >= node.ttl) Object.assign(node, createNode(width, height));
      if (node.x < -EDGE_MARGIN || node.x > width + EDGE_MARGIN) node.vx *= -1;
      if (node.y < -EDGE_MARGIN || node.y > height + EDGE_MARGIN) node.vy *= -1;
    }
  }

  function drawPointerLink(node, fade) {
    const distance = Math.hypot(node.x - pointer.x, node.y - pointer.y);
    if (distance > POINTER_DISTANCE) return;
    context.globalAlpha = (1 - distance / POINTER_DISTANCE) * theme.lineAlpha * 2.4 * fade;
    context.beginPath();
    context.moveTo(node.x, node.y);
    context.lineTo(pointer.x, pointer.y);
    context.stroke();
  }

  function drawLinks() {
    context.strokeStyle = `rgb(${theme.line})`;
    context.lineWidth = 1;
    for (let i = 0; i < nodes.length; i += 1) {
      const first = nodes[i];
      const firstFade = fadeOf(first);
      for (let j = i + 1; j < nodes.length; j += 1) {
        const second = nodes[j];
        const distance = Math.hypot(first.x - second.x, first.y - second.y);
        if (distance > LINK_DISTANCE) continue;
        context.globalAlpha =
          (1 - distance / LINK_DISTANCE) * theme.lineAlpha * firstFade * fadeOf(second);
        context.beginPath();
        context.moveTo(first.x, first.y);
        context.lineTo(second.x, second.y);
        context.stroke();
      }
      if (pointer) drawPointerLink(first, firstFade);
    }
  }

  function drawNodes() {
    context.fillStyle = `rgb(${theme.node})`;
    for (const node of nodes) {
      const fade = fadeOf(node);
      const halo = node.radius * 7;
      context.globalAlpha = fade * theme.nodeAlpha * 0.5;
      context.drawImage(glow, node.x - halo, node.y - halo, halo * 2, halo * 2);
      context.globalAlpha = fade * theme.nodeAlpha;
      context.beginPath();
      context.arc(node.x, node.y, node.radius, 0, TAU);
      context.fill();
    }
  }

  function draw() {
    context.clearRect(0, 0, width, height);
    drawLinks();
    drawNodes();
    context.globalAlpha = 1;
  }

  function tick(time) {
    const delta = Math.min((time - lastTime) / 1000 || 0, MAX_STEP);
    lastTime = time;
    moveNodes(delta);
    draw();
    frameId = requestAnimationFrame(tick);
  }

  function play() {
    if (still || frameId) return;
    lastTime = performance.now();
    frameId = requestAnimationFrame(tick);
  }

  function pause() {
    cancelAnimationFrame(frameId);
    frameId = 0;
  }

  function onResize() {
    clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(() => {
      resize();
      draw();
    }, 150);
  }

  function onPointerMove(event) {
    const rect = canvas.getBoundingClientRect();
    pointer = { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  function onPointerLeave() {
    pointer = null;
  }

  function onVisibility() {
    if (document.hidden) pause();
    else play();
  }

  resize();
  if (still) {
    for (const node of nodes) node.age = node.ttl / 2;
    draw();
  } else {
    play();
  }

  const observer = new ResizeObserver(onResize);
  observer.observe(canvas);
  document.addEventListener("visibilitychange", onVisibility);
  if (interactive) {
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    document.addEventListener("pointerleave", onPointerLeave);
  }

  return {
    destroy() {
      pause();
      clearTimeout(resizeTimer);
      observer.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pointermove", onPointerMove);
      document.removeEventListener("pointerleave", onPointerLeave);
    },
  };
}

function startBackground() {
  document.querySelectorAll("canvas.app-background").forEach((canvas) => createBackground(canvas));
}

document.addEventListener("DOMContentLoaded", startBackground);