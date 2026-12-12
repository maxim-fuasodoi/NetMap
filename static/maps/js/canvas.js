// Холст: граф, навигация, расположение узлов

const URL_SENTINEL = "00000000-0000-0000-0000-000000000000";
const LINE_STYLES = { wired: "solid", wireless: "dashed", other: "dotted" };
const FIT_PADDING = 40;
const AUTOSAVE_DELAY = 1500;
const COORDINATE_PRECISION = 100;

function readCanvasConfig() {
  const element = document.getElementById("canvas-config");
  return element ? JSON.parse(element.textContent) : null;
}

function roundCoordinate(value) {
  return Math.round(value * COORDINATE_PRECISION) / COORDINATE_PRECISION;
}

function readPalette() {
  const styles = getComputedStyle(document.documentElement);
  const variable = (name) => styles.getPropertyValue(name).trim();
  return {
    nodeFill: variable("--node-fill"),
    nodeLabel: variable("--node-label"),
    linkLine: variable("--link-line"),
    linkLabel: variable("--link-label"),
    selection: variable("--selection"),
    canvasBg: variable("--canvas-bg"),
    fontUi: variable("--font-ui"),
    devices: {
      computer: variable("--device-computer"),
      server: variable("--device-server"),
      router: variable("--device-router"),
      switch: variable("--device-switch"),
      other: variable("--device-other"),
    },
  };
}

function buildStyle(palette) {
  return [
    {
      selector: "node",
      style: {
        shape: "round-rectangle",
        width: 52,
        height: 52,
        "background-color": palette.nodeFill,
        "background-image": "data(icon)",
        "background-fit": "contain",
        "background-width": "58%",
        "background-height": "58%",
        "background-clip": "none",
        "border-width": 2,
        "border-color": "data(color)",
        label: "data(name)",
        "text-valign": "bottom",
        "text-margin-y": 6,
        "font-family": palette.fontUi,
        "font-size": 12,
        color: palette.nodeLabel,
        "text-background-color": palette.canvasBg,
        "text-background-opacity": 0.85,
        "text-background-padding": 2,
        "overlay-opacity": 0,
      },
    },
    {
      selector: "edge",
      style: {
        "curve-style": "straight",
        width: 2,
        "line-color": palette.linkLine,
        "line-style": "data(lineStyle)",
        label: "data(label)",
        "font-family": palette.fontUi,
        "font-size": 11,
        color: palette.linkLabel,
        "text-background-color": palette.canvasBg,
        "text-background-opacity": 0.9,
        "text-background-padding": 2,
        "text-rotation": "autorotate",
        "overlay-opacity": 0,
      },
    },
    {
      selector: "node:selected",
      style: { "border-width": 4, "border-color": palette.selection },
    },
    {
      selector: "edge:selected",
      style: { width: 3, "line-color": palette.selection },
    },
  ];
}

function createCanvas(config, palette) {
  const holder = document.getElementById("canvas-holder");
  const emptyState = document.getElementById("canvas-empty");
  const saveButton = document.getElementById("save-positions");
  const saveCount = document.getElementById("save-count");
  const autosaveToggle = document.getElementById("autosave-toggle");

  const cy = cytoscape({
    container: document.getElementById("cy"),
    wheelSensitivity: 0.2,
    minZoom: 0.05,
    maxZoom: 4,
    boxSelectionEnabled: false,
    selectionType: "single",
    style: buildStyle(palette),
  });

  let graph = { nodes: [], links: [] };
  const dirty = new Map();
  let saving = false;
  let autosaveTimer = 0;

  function nodeElement(node) {
    return {
      group: "nodes",
      data: {
        id: node.id,
        name: node.name,
        color: palette.devices[node.device_type] ?? palette.devices.other,
        icon: config.icons[node.device_type] ?? config.icons.other,
        record: node,
      },
      position: { x: node.x, y: node.y },
    };
  }

  function linkElement(link) {
    return {
      group: "edges",
      data: {
        id: link.id,
        source: link.node_a,
        target: link.node_b,
        label: link.label,
        lineStyle: LINE_STYLES[link.connection_type] ?? "solid",
        record: link,
      },
    };
  }

  function updateEmptyState() {
    emptyState.hidden = cy.nodes().length > 0;
  }

  function renderGraph() {
    cy.batch(() => {
      cy.elements().remove();
      cy.add(graph.nodes.map(nodeElement));
      cy.add(graph.links.map(linkElement));
    });
    updateEmptyState();
  }

  async function load() {
    graph = await NetMapApi.get(config.graphUrl);
    renderGraph();
    if (!cy.nodes().empty()) cy.fit(cy.elements(), FIT_PADDING);
  }

  function updateSaveControls() {
    const count = dirty.size;
    saveCount.hidden = count === 0;
    saveCount.textContent = String(count);
    saveButton.disabled = count === 0 || saving;
  }

  function scheduleAutosave() {
    clearTimeout(autosaveTimer);
    if (!autosaveToggle.checked || dirty.size === 0) return;
    autosaveTimer = window.setTimeout(() => savePositions({ silent: true }), AUTOSAVE_DELAY);
  }

  function markMoved(nodeId, x, y) {
    dirty.set(nodeId, { x: roundCoordinate(x), y: roundCoordinate(y) });
    updateSaveControls();
    scheduleAutosave();
  }

  async function savePositions(options = {}) {
    const silent = options.silent === true;
    if (dirty.size === 0 || saving) return;
    saving = true;
    updateSaveControls();
    const positions = Array.from(dirty.entries()).map(([id, point]) => ({ id, ...point }));
    try {
      await NetMapApi.post(config.positionsUrl, { positions });
      for (const { id, x, y } of positions) {
        const pending = dirty.get(id);
        if (pending && pending.x === x && pending.y === y) {
          dirty.delete(id);
        }
        const record = graph.nodes.find((node) => node.id === id);
        if (record) {
          record.x = x;
          record.y = y;
        }
      }
      if (!silent && dirty.size === 0) {
        NetMapUi.toast("Расположение сохранено.", "success");
      }
    } catch (error) {
      if (!silent) {
        NetMapUi.toast(error.message || "Не удалось сохранить расположение.", "error");
      }
    } finally {
      saving = false;
      updateSaveControls();
    }
  }

  function zoomBy(factor) {
    cy.zoom({
      level: cy.zoom() * factor,
      renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
    });
  }

  function fitView() {
    const visible = cy.elements(":visible");
    if (!visible.empty()) cy.fit(visible, FIT_PADDING);
  }

  cy.on("dragfree", "node", (event) => {
    const position = event.target.position();
    markMoved(event.target.id(), position.x, position.y);
  });

  cy.on("tap", "node", (event) => {
    document.dispatchEvent(
      new CustomEvent("netmap:select-node", { detail: event.target.data("record") }),
    );
  });

  cy.on("tap", "edge", (event) => {
    document.dispatchEvent(
      new CustomEvent("netmap:select-link", { detail: event.target.data("record") }),
    );
  });

  cy.on("tap", (event) => {
    if (event.target === cy) {
      document.dispatchEvent(new CustomEvent("netmap:clear-selection"));
    }
  });

  document.getElementById("zoom-in").addEventListener("click", () => zoomBy(1.25));
  document.getElementById("zoom-out").addEventListener("click", () => zoomBy(0.8));
  document.getElementById("zoom-fit").addEventListener("click", fitView);
  saveButton.addEventListener("click", () => savePositions());
  autosaveToggle.addEventListener("change", scheduleAutosave);

  new ResizeObserver(() => cy.resize()).observe(holder);

  window.addEventListener("beforeunload", (event) => {
    if (dirty.size > 0) {
      event.preventDefault();
      event.returnValue = "";
    }
  });

  return {
    cy,
    load,
    savePositions,
    fitView,
    zoomBy,
    markMoved,
    graph: () => graph,
    dirtyCount: () => dirty.size,
    detailUrl: (template, objectId) => template.replace(URL_SENTINEL, objectId),
  };
}

async function startCanvas() {
  const config = readCanvasConfig();
  if (!config) return;
  const canvas = createCanvas(config, readPalette());
  window.NetMapCanvas = canvas;
  try {
    await canvas.load();
  } catch (error) {
    NetMapUi.toast(error.message || "Не удалось загрузить карту.", "error");
  }
}

startCanvas();