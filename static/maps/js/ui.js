// Тосты, подтверждения, формы и интерактив холста

const TOAST_DELAY = { error: 8000, warning: 6000 };
const TOAST_DEFAULT_DELAY = 4000;

function dismissToast(element) {
  if (element.dataset.closing) return;
  element.dataset.closing = "true";
  const animation = element.animate([{ opacity: 1 }, { opacity: 0 }], {
    duration: 150,
    easing: "ease-in",
  });
  animation.onfinish = () => element.remove();
}

function showToast(message, level = "info") {
  const stack = document.getElementById("toast-stack");
  if (!stack || !message) return;

  const element = document.createElement("div");
  element.className = "app-toast";
  element.dataset.level = level;
  element.setAttribute("role", "status");

  const body = document.createElement("div");
  body.className = "app-toast-body";
  body.textContent = message;

  const closeButton = document.createElement("button");
  closeButton.type = "button";
  closeButton.className = "btn-close";
  closeButton.setAttribute("aria-label", "Закрыть");

  element.append(body, closeButton);
  stack.appendChild(element);
  element.animate(
    [{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }],
    { duration: 180, easing: "ease-out" },
  );

  const timer = window.setTimeout(
    () => dismissToast(element),
    TOAST_DELAY[level] ?? TOAST_DEFAULT_DELAY,
  );
  closeButton.addEventListener("click", () => {
    window.clearTimeout(timer);
    dismissToast(element);
  });
}

function showServerToasts() {
  document.querySelectorAll("#toast-stack .app-toast").forEach((element) => {
    const body = element.querySelector(".app-toast-body");
    const level = element.dataset.level ?? "info";
    element.remove();
    if (body && body.textContent.trim()) {
      showToast(body.textContent.trim(), level);
    }
  });
}

const NetMapUi = { toast: showToast };

let confirmModal = null;
let confirmTitle = null;
let confirmText = null;
let confirmSubmit = null;
let pendingConfirm = null;

function showConfirm({ title, text, label, onConfirm }) {
  if (!confirmModal) return;
  pendingConfirm = onConfirm;
  confirmTitle.textContent = title;
  confirmText.textContent = text;
  confirmSubmit.textContent = label;
  bootstrap.Modal.getOrCreateInstance(confirmModal).show();
}

function initConfirm() {
  confirmModal = document.getElementById("confirm-modal");
  if (!confirmModal) return;
  const form = document.getElementById("confirm-form");
  confirmTitle = document.getElementById("confirm-title");
  confirmText = document.getElementById("confirm-text");
  confirmSubmit = document.getElementById("confirm-submit");

  document.querySelectorAll("[data-confirm-url]").forEach((button) => {
    button.addEventListener("click", () => {
      form.action = button.dataset.confirmUrl;
      confirmTitle.textContent = button.dataset.confirmTitle;
      confirmText.textContent = button.dataset.confirmText;
      confirmSubmit.textContent = button.dataset.confirmLabel;
      bootstrap.Modal.getOrCreateInstance(confirmModal).show();
    });
  });

  form.addEventListener("submit", (event) => {
    if (!pendingConfirm) return;
    event.preventDefault();
    const action = pendingConfirm;
    pendingConfirm = null;
    bootstrap.Modal.getOrCreateInstance(confirmModal).hide();
    action();
  });

  confirmModal.addEventListener("hidden.bs.modal", () => {
    pendingConfirm = null;
  });
}

function clearFieldErrors(form) {
  form.querySelectorAll(".is-invalid").forEach((field) => field.classList.remove("is-invalid"));
  form.querySelectorAll(".invalid-feedback").forEach((node) => {
    node.textContent = "";
  });
}

function applyApiErrors(form, error) {
  clearFieldErrors(form);
  const fields = error instanceof NetMapApi.ApiError ? error.fields : null;
  if (!fields || Object.keys(fields).length === 0) {
    NetMapUi.toast(error.message || "Не удалось сохранить изменения.", "error");
    return;
  }
  for (const [name, message] of Object.entries(fields)) {
    const input = form.elements[name];
    if (!input) continue;
    input.classList.add("is-invalid");
    const feedback = input.closest(".field-group")?.querySelector(".invalid-feedback");
    if (feedback) feedback.textContent = message;
  }
}

function initMapForm() {
  const modal = document.getElementById("map-modal");
  if (!modal) return;
  const form = document.getElementById("map-form");
  const title = document.getElementById("map-modal-title");

  document.querySelectorAll("[data-map-url]").forEach((button) => {
    button.addEventListener("click", () => {
      form.action = button.dataset.mapUrl;
      title.textContent = button.dataset.mapTitle;
      form.elements.name.value = button.dataset.mapName ?? "";
      form.elements.description.value = button.dataset.mapDescription ?? "";
      clearFieldErrors(form);
      bootstrap.Modal.getOrCreateInstance(modal).show();
    });
  });

  modal.addEventListener("shown.bs.modal", () => form.elements.name.focus());
}

function openMarkedModals() {
  document.querySelectorAll('[data-auto-open="true"]').forEach((modal) => {
    bootstrap.Modal.getOrCreateInstance(modal).show();
  });
}

let activeBrush = null;
let currentProps = null;
let propsCard = null;
let propsKind = null;
let nodeForm = null;
let nodeCoords = null;

function isModalOpen() {
  return Boolean(document.querySelector(".modal.show"));
}

function updateBrushHint() {
  const hint = document.getElementById("brush-hint");
  if (!hint) return;
  if (!activeBrush || activeBrush.kind !== "node") {
    hint.hidden = true;
    hint.textContent = "";
    return;
  }
  hint.hidden = false;
  hint.textContent = "Кисть: новый узел. Кликните по полю, чтобы добавить. Esc — отмена.";
}

function refreshBrushUI() {
  document.querySelectorAll("[data-brush]").forEach((button) => {
    const matches =
      Boolean(activeBrush) &&
      button.dataset.brush === activeBrush.kind &&
      button.dataset.deviceType === (activeBrush.deviceType ?? "");
    button.classList.toggle("is-active", matches);
  });
  window.NetMapCanvas?.setPlacing(Boolean(activeBrush));
  updateBrushHint();
}

function deactivateBrush() {
  activeBrush = null;
  refreshBrushUI();
}

function toggleBrush(brush) {
  if (activeBrush && activeBrush.kind === brush.kind && activeBrush.deviceType === brush.deviceType) {
    deactivateBrush();
    return;
  }
  activeBrush = brush;
  refreshBrushUI();
}

function initBrushes() {
  document.querySelectorAll('[data-brush="node"]').forEach((button) => {
    button.addEventListener("click", () => {
      toggleBrush({ kind: "node", deviceType: button.dataset.deviceType });
    });
    button.addEventListener("dragstart", (event) => {
      event.dataTransfer.setData(
        "text/plain",
        JSON.stringify({ kind: "node", deviceType: button.dataset.deviceType }),
      );
      event.dataTransfer.effectAllowed = "copy";
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || isModalOpen()) return;
    if (activeBrush) deactivateBrush();
    else if (propsCard && !propsCard.hidden) closePropsCard();
  });
}

function initDragDrop() {
  const holder = document.getElementById("canvas-holder");
  if (!holder) return;
  holder.addEventListener("dragover", (event) => {
    if (Array.from(event.dataTransfer?.types ?? []).includes("text/plain")) {
      event.preventDefault();
    }
  });
  holder.addEventListener("drop", (event) => {
    const raw = event.dataTransfer?.getData("text/plain");
    if (!raw) return;
    let payload = null;
    try {
      payload = JSON.parse(raw);
    } catch {
      return;
    }
    if (payload?.kind !== "node") return;
    event.preventDefault();
    createNodeAt(payload.deviceType, window.NetMapCanvas.modelPosition(event.clientX, event.clientY));
  });
}

async function createNodeAt(deviceType, position) {
  const canvas = window.NetMapCanvas;
  const payload = {
    id: crypto.randomUUID(),
    name: `Узел ${canvas.graph().nodes.length + 1}`,
    device_type: deviceType,
    x: Math.round(position.x * COORDINATE_PRECISION_UI) / COORDINATE_PRECISION_UI,
    y: Math.round(position.y * COORDINATE_PRECISION_UI) / COORDINATE_PRECISION_UI,
  };
  try {
    const record = await NetMapApi.post(canvas.config().nodesUrl, payload);
    canvas.addNodeRecord(record);
    canvas.selectElement(record.id);
    showNodeProps(record);
  } catch (error) {
    NetMapUi.toast(error.message || "Не удалось создать узел.", "error");
  }
}

const COORDINATE_PRECISION_UI = 100;

function closePropsCard() {
  currentProps = null;
  if (propsCard) propsCard.hidden = true;
  window.NetMapCanvas?.clearSelection();
}

function formatCoord(value) {
  return String(Math.round(value * COORDINATE_PRECISION_UI) / COORDINATE_PRECISION_UI);
}

function updateCoordsDisplay(detail) {
  if (!nodeCoords || !currentProps || currentProps.kind !== "node" || currentProps.id !== detail.id) {
    return;
  }
  nodeCoords.textContent = `x: ${formatCoord(detail.x)} · y: ${formatCoord(detail.y)}`;
}

function showNodeProps(record) {
  if (!propsCard || !nodeForm) return;
  currentProps = { kind: "node", id: record.id };
  propsKind.textContent = "Узел";
  propsCard.hidden = false;
  nodeForm.hidden = false;
  nodeForm.elements.name.value = record.name;
  nodeForm.elements.device_type.value = record.device_type;
  nodeForm.elements.ip_address.value = record.ip_address ?? "";
  nodeForm.elements.description.value = record.description;
  clearFieldErrors(nodeForm);
  updateCoordsDisplay({ id: record.id, x: record.x, y: record.y });
}

function pluralize(count, one, few, many) {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}

function initNodeForm() {
  propsCard = document.getElementById("props-card");
  propsKind = document.getElementById("props-kind");
  nodeForm = document.getElementById("node-form");
  nodeCoords = document.getElementById("node-coords");
  if (!propsCard || !nodeForm) return;

  document.getElementById("props-close").addEventListener("click", closePropsCard);

  nodeForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!currentProps || currentProps.kind !== "node") return;
    const canvas = window.NetMapCanvas;
    const url = canvas.detailUrl(canvas.config().nodeDetailUrl, currentProps.id);
    const payload = {
      name: nodeForm.elements.name.value,
      device_type: nodeForm.elements.device_type.value,
      ip_address: nodeForm.elements.ip_address.value.trim(),
      description: nodeForm.elements.description.value,
    };
    try {
      const record = await NetMapApi.patch(url, payload);
      canvas.updateNodeRecord(record);
      showNodeProps(record);
      NetMapUi.toast("Узел сохранён.", "success");
    } catch (error) {
      applyApiErrors(nodeForm, error);
    }
  });

  document.getElementById("node-delete").addEventListener("click", () => {
    if (!currentProps || currentProps.kind !== "node") return;
    const canvas = window.NetMapCanvas;
    const record = canvas.graph().nodes.find((item) => item.id === currentProps.id);
    if (!record) return;
    const linkCount = canvas
      .graph()
      .links.filter((link) => link.node_a === record.id || link.node_b === record.id).length;
    showConfirm({
      title: "Удалить узел?",
      text: `Узел «${record.name}» будет удалён вместе с ${linkCount} ${pluralize(linkCount, "связью", "связями", "связями")}.`,
      label: "Удалить узел",
      onConfirm: async () => {
        try {
          const url = canvas.detailUrl(canvas.config().nodeDetailUrl, record.id);
          await NetMapApi.remove(url);
          canvas.removeElement(record.id);
          closePropsCard();
          NetMapUi.toast("Узел удалён.", "success");
        } catch (error) {
          NetMapUi.toast(error.message || "Не удалось удалить узел.", "error");
        }
      },
    });
  });
}

function initCanvasEvents() {
  document.addEventListener("netmap:canvas-tap", (event) => {
    if (activeBrush && activeBrush.kind === "node") {
      createNodeAt(activeBrush.deviceType, event.detail);
    } else if (!activeBrush) {
      closePropsCard();
    }
  });

  document.addEventListener("netmap:select-node", (event) => {
    if (activeBrush) return;
    showNodeProps(event.detail);
  });

  document.addEventListener("netmap:node-moved", (event) => {
    updateCoordsDisplay(event.detail);
  });
}

function initSearchToggle() {
  const wrap = document.getElementById("dock-search");
  const toggle = document.getElementById("search-toggle");
  const input = document.getElementById("node-search");
  if (!wrap || !toggle || !input) return;
  let collapseTimer = 0;

  const collapse = () => {
    wrap.classList.remove("is-open");
    input.blur();
  };
  const scheduleCollapse = () => {
    clearTimeout(collapseTimer);
    collapseTimer = window.setTimeout(() => {
      if (!input.value.trim()) collapse();
    }, 3000);
  };

  toggle.addEventListener("click", () => {
    if (wrap.classList.contains("is-open")) {
      if (input.value.trim()) {
        input.focus();
        return;
      }
      clearTimeout(collapseTimer);
      collapse();
    } else {
      wrap.classList.add("is-open");
      input.focus();
    }
  });

  input.addEventListener("input", () => {
    if (input.value.trim()) clearTimeout(collapseTimer);
    else if (wrap.classList.contains("is-open")) scheduleCollapse();
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      clearTimeout(collapseTimer);
      collapse();
    }
  });
}

function initLegendToggle() {
  const legend = document.getElementById("legend");
  const toggle = document.getElementById("legend-toggle");
  if (!legend || !toggle) return;
  toggle.addEventListener("click", () => {
    const open = legend.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", String(open));
  });
}

document.addEventListener("DOMContentLoaded", () => {
  showServerToasts();
  initConfirm();
  initMapForm();
  openMarkedModals();
  if (document.getElementById("canvas-holder")) {
    initBrushes();
    initDragDrop();
    initNodeForm();
    initCanvasEvents();
    initSearchToggle();
    initLegendToggle();
  }
});