// Редактор

import { createCanvas, snapshot } from "./canvas.js";
import { installGestures } from "./gestures.js";
import { navigation, overview } from "./navigation.js";
import { positionQueue } from "./positions.js";
import { properties } from "./properties.js";

const config = JSON.parse(document.getElementById("canvas-config").textContent);
const view = createCanvas(config);
const { cy } = view;
const positions = positionQueue(config);
const undo = document.getElementById("undo-button");
const redo = document.getElementById("redo-button");
const help = document.getElementById("shortcuts");
const loading = document.getElementById("map-loading");
const hint = document.getElementById("brush-hint");
const tools = [...document.querySelectorAll("[data-brush]")];
const pasteStep = 96;
const done = [];
const undone = [];
let tool = null;
let origin = null;
let busy = true;
let brushQueue = null;
let clipboard = null;

const props = properties(view, {
  edit, remove: confirmRemoval,
  close: () => select([]),
});
const nav = navigation(view, config, {
  canChange, tool: () => Boolean(tool),
  filtered: () => {
    setTool(null);
    props.render();
  },
  focus(node) {
    setTool(null);
    display([node.id()]);
    view.focus(node, true);
  },
});
const miniMap = overview(view);
const gestures = installGestures(view, {
  tap, choose, select, moved,
  dragging: props.showCoordinates,
  busy: () => busy && !(brushQueue && tool),
  tool: () => Boolean(tool),
});

function detail(id, node) {
  const url = node ? config.nodeDetailUrl : config.linkDetailUrl;
  return url.replace("00000000-0000-0000-0000-000000000000", id);
}

function canChange() {
  return !busy && props.canLeave();
}

function display(ids, focus = false) {
  view.pick(ids);
  props.render();
  if (focus && view.selected().length === 1) view.focus(view.selected()[0]);
}

function select(ids, focus = false) {
  if (!canChange()) return false;
  display(ids, focus);
  return true;
}

function choose(target, add, moving = false) {
  if (add && target.isNode()) {
    const ids = new Set(view.selected().nodes().map((node) => node.id()));
    if (ids.has(target.id())) ids.delete(target.id());
    else ids.add(target.id());
    return select([...ids], !moving);
  }
  if (target.hasClass("picked") && view.selected().length === 1) return true;
  return select([target.id()], !moving);
}

function setTool(next) {
  tool = next;
  origin = null;
  cy.$(".origin").removeClass("origin");
  for (const button of tools) button.setAttribute("aria-pressed", String(button === tool));
  view.container.classList.toggle("placing", Boolean(tool));
  hint.hidden = !tool;
  if (tool) {
    const label = config.types[tool.dataset.deviceType];
    hint.querySelector("span").textContent = label ? `${label} · Ctrl + щелчок — оставить кисть` : "Выберите первый узел";
  }
  nav.refresh();
  gestures.updateGuide();
}

function tap(target, add, point) {
  if (busy && !(brushQueue && tool)) return;
  if (!tool) {
    if (target !== cy) choose(target, add);
    else if (!add) select([]);
    return;
  }
  if (tool.dataset.brush === "node") {
    if (target !== cy) NetMapUi.toast("Выберите свободное место на поле.");
    else if (brushQueue) {
      brushQueue.push({ point, keep: add });
      if (!add) setTool(null);
    } else {
      createNode(tool.dataset.deviceType, point, add);
    }
    return;
  }
  if (target === cy || !target.isNode()) return;
  if (!origin) {
    origin = target.id();
    target.addClass("origin");
    hint.querySelector("span").textContent = "Выберите второй узел";
  } else if (origin === target.id()) {
    NetMapUi.toast("Выберите другое устройство.", "error");
  } else {
    const link = {
      id: crypto.randomUUID(), node_a: origin, node_b: target.id(),
      connection_type: tool.dataset.connectionType,
    };
    run(async () => {
      const record = await addLink(link);
      remember("создание связи", () => removeLink(record.id), () => addLink(record));
    });
  }
}

// История

function controls() {
  undo.disabled = busy || !done.length;
  redo.disabled = busy || !undone.length;
  undo.title = `Отменить ${done.at(-1)?.name ?? ""} (Ctrl+Z)`;
  redo.title = `Повторить ${undone.at(-1)?.name ?? ""} (Ctrl+Y)`;
  for (const button of tools) button.disabled = busy;
}

function remember(name, revert, apply) {
  done.push({ name, revert, apply });
  if (done.length > 60) done.shift();
  undone.length = 0;
  controls();
}

async function run(action, form) {
  if (busy) return;
  busy = true;
  props.lock(true);
  controls();
  try {
    await positions.pause();
    await action();
  } catch (error) {
    if (form) NetMapUi.fieldErrors(form, error);
    else NetMapUi.toast(error.message, "error");
  } finally {
    busy = false;
    positions.resume();
    props.lock(false);
    controls();
  }
}

function replay(forward) {
  const source = forward ? undone : done;
  const destination = forward ? done : undone;
  if (!source.length || gestures.active() || !canChange()) return;
  if (props.dirty()) props.render();
  setTool(null);
  run(async () => {
    const item = source.at(-1);
    await (forward ? item.apply() : item.revert());
    destination.push(source.pop());
  });
}

undo.onclick = () => replay(false);
redo.onclick = () => replay(true);

function move(points) {
  cy.batch(() => {
    for (const { id, x, y } of points) cy.getElementById(id).position({ x, y });
  });
  positions.moved(points);
  props.showCoordinates();
}

function moved(before, after) {
  if (!after.some((point, i) => point.x !== before[i].x || point.y !== before[i].y)) return;
  move(after);
  remember("перемещение", () => move(before), () => move(after));
}

// Изменения графа

function showChanges(ids) {
  setTool(null);
  display(ids, true);
}

async function addNode(data, keep = false) {
  const node = await NetMapApi.post(config.nodesUrl, data);
  if (node.id !== data.id) throw new Error("Сервер не подтвердил создание узла.");
  view.add([node], []);
  positions.remember([node]);
  nav.showType(node.device_type);
  if (keep) nav.refresh();
  else showChanges([node.id]);
  return node;
}

function newNode(type, point) {
  const names = new Set(cy.nodes().map((node) => node.data("name")));
  let index = 1;
  while (names.has(`${config.types[type]} ${index}`)) index++;
  return {
    id: crypto.randomUUID(), name: `${config.types[type]} ${index}`, device_type: type,
    x: Math.round(point.x * 100) / 100, y: Math.round(point.y * 100) / 100,
  };
}

function createNode(type, point, keep = false) {
  if (!config.types[type] || !canChange()) return;
  const queue = [{ point, keep }];
  if (keep) brushQueue = queue;
  run(async () => {
    try {
      // Быстрые щелчки могут прийти до ответа на предыдущий запрос.
      for (const placement of queue) {
        const node = await addNode(newNode(type, placement.point), placement.keep);
        remember("создание узла", () => removeNodes([node.id]), () => addNode(node));
      }
    } finally {
      brushQueue = null;
    }
  });
}

async function addLink(data) {
  const link = await NetMapApi.post(config.linksUrl, data);
  if (link.id !== data.id) throw new Error("Сервер не подтвердил создание связи.");
  view.add([], [link]);
  showChanges([link.id]);
  return link;
}

async function applyEdit(id, isNode, fields) {
  const record = await NetMapApi.patch(detail(id, isNode), fields);
  if (record.id !== id) throw new Error("Не удалось проверить сохранённые свойства.");
  view.update(record);
  showChanges([id]);
}

function edit(id, isNode, before, after, form) {
  run(async () => {
    await applyEdit(id, isNode, after);
    remember(isNode ? "изменение узла" : "изменение связи",
      () => applyEdit(id, isNode, before), () => applyEdit(id, isNode, after));
    NetMapUi.toast("Свойства сохранены.", "success");
  }, form);
}

async function removeLink(id) {
  const data = await NetMapApi.remove(detail(id, false));
  if (!data.deleted) throw new Error("Сервер не подтвердил удаление связи.");
  view.remove([id]);
  showChanges([]);
}

async function removeNodes(ids) {
  const data = await NetMapApi.post(config.deleteNodesUrl, { ids });
  if (data.deleted_nodes !== ids.length) throw new Error("Сервер не подтвердил удаление узлов.");
  positions.forget(ids);
  view.remove(ids);
  showChanges([]);
}

async function restore(nodes, links, reveal = false) {
  const data = await NetMapApi.post(config.restoreNodesUrl, { nodes, links });
  if (data.nodes?.length !== nodes.length || data.links?.length !== links.length) {
    throw new Error("Не удалось проверить восстановленные объекты.");
  }
  view.add(data.nodes, data.links);
  positions.remember(data.nodes);
  if (reveal) {
    for (const type of new Set(data.nodes.map((node) => node.device_type))) nav.showType(type);
  }
  showChanges(data.nodes.map((node) => node.id));
  if (reveal) view.revealSelection();
}

function copyNodes(selection) {
  const nodes = selection.map(snapshot);
  const ids = new Set(nodes.map((node) => node.id));
  const links = selection.connectedEdges().filter((edge) =>
    ids.has(edge.source().id()) && ids.has(edge.target().id())
  ).map(snapshot);
  clipboard = { nodes, links, offset: pasteStep };
  NetMapUi.toast(`Скопировано узлов: ${nodes.length}, связей: ${links.length}.`);
}

function pasteNodes() {
  if (!canChange()) return;
  const { nodes, links, offset } = clipboard;
  const ids = new Map(nodes.map((node) => [node.id, crypto.randomUUID()]));
  const copies = nodes.map((node) => ({
    ...node, id: ids.get(node.id),
    x: Number((node.x + offset).toFixed(2)), y: Number((node.y + offset).toFixed(2)),
  }));
  const connections = links.map((link) => ({
    ...link, id: crypto.randomUUID(), node_a: ids.get(link.node_a), node_b: ids.get(link.node_b),
  }));
  const insert = () => restore(copies, connections, true);
  run(async () => {
    await insert();
    clipboard.offset += pasteStep;
    remember("вставку узлов", () => removeNodes([...ids.values()]), insert);
  });
}

function confirmRemoval() {
  const selection = view.selected();
  if (!selection.length || busy || gestures.active()) return;
  if (selection.isEdge()) {
    const link = snapshot(selection);
    const a = selection.source().data("name");
    const b = selection.target().data("name");
    NetMapUi.confirm({
      title: "Удалить связь?", text: `«${a}» и «${b}» останутся на карте.`, label: "Удалить связь",
      onConfirm: () => run(async () => {
        await removeLink(link.id);
        remember("удаление связи", () => addLink(link), () => removeLink(link.id));
      }),
    });
    return;
  }
  const nodes = selection.map(snapshot);
  const links = selection.connectedEdges().map(snapshot);
  const ids = nodes.map((node) => node.id);
  const single = ids.length === 1;
  NetMapUi.confirm({
    title: single ? "Удалить узел?" : "Удалить группу?",
    text: `${single ? `Узел «${nodes[0].name}»` : `Узлов: ${ids.length}`}. Связей будет удалено: ${links.length}.`,
    label: single ? "Удалить узел" : "Удалить группу",
    onConfirm: () => run(async () => {
      await removeNodes(ids);
      remember("удаление", () => restore(nodes, links), () => removeNodes(ids));
    }),
  });
}

// Инструменты и клавиши

for (const button of tools) {
  button.onclick = () => {
    if (!canChange()) return;
    if (button.dataset.brush === "link" && cy.nodes(":visible").length < 2) {
      NetMapUi.toast("Для связи нужны два видимых узла.");
      return;
    }
    display([]);
    setTool(tool === button ? null : button);
  };
  if (button.dataset.brush === "node") {
    button.ondragstart = (event) => {
      event.dataTransfer.setData("application/x-netmap-device", button.dataset.deviceType);
      event.dataTransfer.effectAllowed = "copy";
    };
  }
}

const holder = document.getElementById("canvas-holder");
holder.ondragover = (event) => {
  if (event.dataTransfer.types.includes("application/x-netmap-device")) event.preventDefault();
};
holder.ondrop = (event) => {
  const type = event.dataTransfer.getData("application/x-netmap-device");
  if (!Object.hasOwn(config.types, type)) return;
  event.preventDefault();
  createNode(type, view.modelPosition(event.clientX, event.clientY));
};
document.getElementById("add-first").onclick = () => {
  const rect = view.container.getBoundingClientRect();
  createNode("computer", view.modelPosition(rect.left + rect.width / 2, rect.top + rect.height / 2));
};
document.getElementById("cancel-brush").onclick = () => setTool(null);
document.getElementById("help-open").onclick = () => help.showModal();
document.getElementById("help-close").onclick = () => help.close();

function fit() {
  nav.escape();
  if (miniMap.getAttribute("aria-expanded") === "true") miniMap.click();
  view.fit();
}

document.getElementById("zoom-fit").onclick = fit;

document.addEventListener("keydown", (event) => {
  if (event.isComposing || event.altKey || help.open || document.querySelector(".modal.show")) return;
  const ctrl = event.ctrlKey || event.metaKey;
  const code = event.code;
  const field = event.target.closest("input:not([type=checkbox]), textarea, select, [contenteditable=true]");
  if (field && !(ctrl && ["KeyS", "KeyF"].includes(code))) {
    if (code === "Escape" && field.closest("#props-card")) field.blur();
    return;
  }
  if (ctrl && code === "KeyS") {
    event.preventDefault();
    if (!gestures.active()) positions.save();
    return;
  }
  if (busy && brushQueue && code === "Escape") setTool(null);
  if (busy || (gestures.active() && code !== "Escape")) return;
  if (ctrl && code === "KeyF") nav.openSearch();
  else if (ctrl && !event.shiftKey && code === "KeyC") {
    const selection = view.selected().nodes();
    if (!selection.length) return;
    if (!event.repeat) copyNodes(selection);
  } else if (ctrl && !event.shiftKey && code === "KeyV" && clipboard) {
    if (!event.repeat) pasteNodes();
  } else if (ctrl && code === "KeyA" && canChange()) {
    setTool(null);
    display(cy.nodes(":visible").map((node) => node.id()));
  } else if (ctrl && code === "KeyZ") replay(event.shiftKey);
  else if (ctrl && code === "KeyY") replay(true);
  else if (ctrl) return;
  else if (code === "Escape") {
    if (!gestures.cancel() && !nav.escape()) {
      if (tool) setTool(null);
      else select([]);
    }
  } else if (code === "Delete" && !event.repeat) confirmRemoval();
  else if (code === "KeyF") fit();
  else if (code === "F2") props.focus();
  else if (code === "KeyM") miniMap.click();
  else if (["Equal", "NumpadAdd"].includes(code)) view.zoomBy(1.25);
  else if (["Minus", "NumpadSubtract"].includes(code)) view.zoomBy(0.8);
  else if (event.key === "?" || code === "Slash") help.showModal();
  else return;
  event.preventDefault();
});

window.addEventListener("beforeunload", (event) => {
  if (positions.count() || props.dirty() || (busy && loading.hidden)) {
    event.preventDefault();
    event.returnValue = "";
  }
});

async function load() {
  controls();
  try {
    const graph = await NetMapApi.get(config.graphUrl);
    if (!Array.isArray(graph.nodes) || !Array.isArray(graph.links)) throw new Error("Ошибка данных карты.");
    view.add(graph.nodes, graph.links);
    positions.remember(graph.nodes);
    nav.refresh();
    view.fit();
    loading.hidden = true;
    busy = false;
    controls();
    window.NetMapCanvas = { ...view, savePositions: positions.save, dirtyCount: positions.count };
  } catch (error) {
    loading.textContent = error.message;
    const status = document.getElementById("save-status");
    status.dataset.state = "error";
    status.textContent = "Нет данных";
    const retry = document.createElement("button");
    retry.className = "btn btn-primary";
    retry.textContent = "Открыть заново";
    retry.onclick = () => location.reload();
    loading.append(retry);
  }
}

load();
