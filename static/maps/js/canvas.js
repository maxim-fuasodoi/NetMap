// Схема сети

const lineStyles = {
  wired: ["solid", "#738a98"],
  wireless: ["dashed", "#278e7b"],
  other: ["dotted", "#ad732a"],
};

const labels = {
  "font-family": "Onest, sans-serif",
  "text-background-color": "#f5f8f5",
  "text-background-opacity": 0.94,
  "text-background-padding": 2,
  "text-wrap": "ellipsis",
  "text-max-width": 132,
  "text-events": "yes",
  "overlay-opacity": 0,
  color: "#183837",
};

const style = [
  {
    selector: "node",
    style: {
      ...labels,
      width: 62,
      height: 62,
      shape: "round-rectangle",
      "background-color": "#f5f8f5",
      "background-image": "data(icon)",
      "background-fit": "contain",
      "background-clip": "none",
      label: "data(name)",
      "text-valign": "bottom",
      "text-margin-y": 3,
      "font-size": 14,
      "min-zoomed-font-size": 5,
    },
  },
  {
    selector: "edge",
    style: {
      ...labels,
      width: 3,
      "curve-style": "straight",
      "line-style": "data(pattern)",
      "line-color": "data(color)",
      "line-dash-pattern": [9, 6],
      label: "data(label)",
      "font-size": 12,
      "min-zoomed-font-size": 7,
      "text-rotation": "autorotate",
    },
  },
  {
    selector: "node.compact",
    style: { label: "data(shortName)", "font-size": 19, "text-max-width": 112 },
  },
  {
    selector: "node.picked, node.origin",
    style: {
      "border-color": "#087763",
      "border-width": 3,
      "background-color": "#dcf8dc",
      "text-background-color": "#c7f1d1",
      "font-weight": 600,
    },
  },
  { selector: "node.origin", style: { "border-style": "dashed", "border-width": 5 } },
  {
    selector: "edge.picked",
    style: {
      "line-color": "#086958",
      width: 5,
      "overlay-color": "#0f795b",
      "overlay-opacity": 0.14,
      "overlay-padding": 5,
    },
  },
  { selector: ".filtered", style: { display: "none" } },
];

export function positionOf(node) {
  const { x, y } = node.position();
  return { id: node.id(), x: Number(x.toFixed(2)), y: Number(y.toFixed(2)) };
}

export function snapshot(element) {
  const record = element.data("record");
  return element.isNode() ? { ...record, ...positionOf(element) } : { ...record };
}

export function createCanvas(config) {
  const container = document.getElementById("cy");
  const panel = document.getElementById("props-card");
  const tip = document.getElementById("object-tip");
  const zoomLevel = document.getElementById("zoom-level");
  const cy = cytoscape({
    container, style,
    layout: { name: "preset" },
    autoungrabify: true,
    autounselectify: true,
    boxSelectionEnabled: false,
    userPanningEnabled: false,
    userZoomingEnabled: false,
    minZoom: 1e-10,
    maxZoom: 4,
  });
  let compact = false;

  function nodeData(node) {
    const { id, name, device_type: type } = node;
    const suffix = name.match(/ (\d+)$/)?.[0];
    const autoName = suffix && name === config.types[type] + suffix;
    const shortName = autoName && config.shortTypes[type] ? config.shortTypes[type] + suffix : name;
    return { id, name, shortName, record: node, icon: config.icons[type] };
  }

  function linkData(link) {
    const [pattern, color] = lineStyles[link.connection_type];
    return { id: link.id, record: link, label: link.label, pattern, color };
  }

  function add(nodes, links) {
    cy.batch(() => {
      const added = cy.add(nodes.map((node) => ({
        group: "nodes",
        data: nodeData(node),
        position: { x: node.x, y: node.y },
      })));
      if (compact) added.addClass("compact");
      cy.add(links.map((link) => ({
        group: "edges",
        data: { ...linkData(link), source: link.node_a, target: link.node_b },
      })));
    });
  }

  function update(record) {
    const el = cy.getElementById(record.id);
    if (el.isNode()) el.data(nodeData(record));
    else {
      el.data(linkData(record));
      if (el.source().id() !== record.node_a || el.target().id() !== record.node_b) {
        el.move({ source: record.node_a, target: record.node_b });
      }
    }
  }

  function filter(hiddenTypes) {
    cy.batch(() => {
      cy.nodes().forEach((node) => {
        node.toggleClass("filtered", hiddenTypes.has(node.data("record").device_type));
      });
      cy.edges().forEach((edge) => {
        const hidden = edge.source().hasClass("filtered") || edge.target().hasClass("filtered");
        edge.toggleClass("filtered", hidden);
      });
      cy.$(".filtered").removeClass("picked");
    });
  }

  function pick(ids) {
    cy.batch(() => {
      cy.$(".picked").removeClass("picked");
      for (const id of ids) {
        const el = cy.getElementById(id);
        if (el.length && !el.hasClass("filtered")) el.addClass("picked");
      }
    });
  }

  function modelPosition(clientX, clientY) {
    const rect = container.getBoundingClientRect();
    const pan = cy.pan();
    return {
      x: (clientX - rect.left - pan.x) / cy.zoom(),
      y: (clientY - rect.top - pan.y) / cy.zoom(),
    };
  }

  function area() {
    const width = cy.width() - (panel.hidden ? 0 : panel.offsetWidth + 26);
    return { width: Math.max(100, width), height: cy.height() };
  }

  function center(x, y, zoom = cy.zoom()) {
    const box = area();
    cy.viewport({ zoom, pan: { x: box.width / 2 - x * zoom, y: box.height / 2 - y * zoom } });
  }

  function fit() {
    const elements = cy.elements(":visible");
    if (!elements.length) return center(0, 0, 1);
    const bounds = elements.boundingBox();
    const box = area();
    const zoom = Math.min(
      1.4,
      Math.max(20, box.width / 2 - 46) / Math.max(0.5, bounds.x2 / 2 - bounds.x1 / 2),
      Math.max(20, box.height / 2 - 64) / Math.max(0.5, bounds.y2 / 2 - bounds.y1 / 2),
    );
    if (zoom < cy.minZoom()) cy.minZoom(zoom);
    center(bounds.x1 / 2 + bounds.x2 / 2, bounds.y1 / 2 + bounds.y2 / 2, zoom);
  }

  function focus(el, force = false) {
    const point = el.isNode() ? el.position() : el.midpoint();
    if (force) return center(point.x, point.y, Math.max(1, cy.zoom()));
    const x = point.x * cy.zoom() + cy.pan().x;
    const width = area().width;
    if (x + 48 > width) cy.panBy({ x: width - x - 48, y: 0 });
  }

  function revealSelection() {
    const bounds = cy.$(".picked").renderedBoundingBox();
    const { width, height } = area();
    function shift(low, high, size) {
      if (high - low > size - 32) return (size - low - high) / 2;
      if (low < 16) return 16 - low;
      return Math.min(0, size - 16 - high);
    }
    cy.panBy({ x: shift(bounds.x1, bounds.x2, width), y: shift(bounds.y1, bounds.y2, height) });
  }

  function zoomBy(factor, point) {
    const box = area();
    const minimum = Math.min(0.06, cy.zoom());
    const level = Math.min(cy.maxZoom(), Math.max(minimum, cy.zoom() * factor));
    cy.zoom({ level, renderedPosition: point ?? { x: box.width / 2, y: box.height / 2 } });
  }

  function refreshGrid() {
    tip.hidden = true;
    const zoom = cy.zoom();
    if (compact !== (zoom < 0.68)) {
      compact = !compact;
      cy.nodes().toggleClass("compact", compact);
    }
    const step = 24 * zoom * 2 ** -Math.floor(Math.log2(zoom) + 0.5);
    const { x, y } = cy.pan();
    container.style.backgroundSize = `${step}px ${step}px`;
    container.style.backgroundPosition = `${x % step - step / 2}px ${y % step - step / 2}px`;
    zoomLevel.textContent = zoom < 0.01 ? "<1%" : `${Math.round(zoom * 100)}%`;
  }

  cy.on("viewport", refreshGrid);
  function hideTip() {
    tip.hidden = true;
    container.classList.remove("over-element");
  }

  cy.on("mouseover", "node, edge", (event) => {
    const el = event.target;
    const data = el.data("record");
    container.classList.add("over-element");
    if (event.originalEvent?.buttons || !event.renderedPosition) return;
    const ends = () => `${el.source().data("name")} — ${el.target().data("name")}`;
    tip.querySelector("strong").textContent = el.isNode() ? data.name : data.label || ends();
    tip.querySelector("span").textContent = el.isNode()
      ? [config.types[data.device_type], data.ip_address].filter(Boolean).join(" · ")
      : data.label ? ends() : config.linkTypes[data.connection_type];
    tip.hidden = false;
    const { x, y } = event.renderedPosition;
    const left = x + tip.offsetWidth + 26 > cy.width() ? x - tip.offsetWidth - 16 : x + 16;
    tip.style.left = `${Math.max(4, left)}px`;
    tip.style.top = `${Math.max(4, y - tip.offsetHeight - 14)}px`;
  });
  cy.on("mouseout remove", "node, edge", hideTip);
  container.addEventListener("mousedown", hideTip, true);
  container.addEventListener("mouseleave", hideTip);
  document.getElementById("zoom-in").onclick = () => zoomBy(1.25);
  document.getElementById("zoom-out").onclick = () => zoomBy(0.8);
  zoomLevel.onclick = () => zoomBy(1 / cy.zoom());
  new ResizeObserver(() => cy.resize()).observe(container);
  refreshGrid();

  return {
    cy, container, add, update, filter, pick, modelPosition, center, fit, focus, revealSelection, zoomBy,
    selected: () => cy.$(".picked"),
    graph: () => ({ nodes: cy.nodes().map(snapshot), links: cy.edges().map(snapshot) }),
    remove: (ids) => cy.batch(() => ids.forEach((id) => cy.getElementById(id).remove())),
  };
}
