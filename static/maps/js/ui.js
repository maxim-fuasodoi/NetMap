// Сообщения и формы

function toast(message, level = "info") {
  const stack = document.getElementById("toast-stack");
  const item = document.createElement("div");
  item.className = "app-toast";
  item.dataset.level = level;
  const body = document.createElement("span");
  body.className = "app-toast-body";
  body.textContent = message;
  const close = document.createElement("button");
  close.type = "button";
  close.className = "btn-close";
  close.setAttribute("aria-label", "Закрыть");
  close.addEventListener("click", () => item.remove());
  item.append(body, close);
  stack.append(item);
  if (stack.children.length > 3) stack.firstElementChild.remove();
  window.setTimeout(() => item.remove(), level === "error" ? 8000 : 3500);
}

function clearErrors(form) {
  form.querySelectorAll(".is-invalid").forEach((input) => input.classList.remove("is-invalid"));
  form.querySelectorAll(".invalid-feedback").forEach((item) => { item.textContent = ""; });
}

function fieldErrors(form, error) {
  clearErrors(form);
  let first = null;
  for (const [name, message] of Object.entries(error.fields ?? {})) {
    const input = form.elements.namedItem(name);
    if (!input) continue;
    input.classList.add("is-invalid");
    input.closest(".field-group").querySelector(".invalid-feedback").textContent = message;
    first ??= input;
  }
  if (first) queueMicrotask(() => first.focus());
  else toast(error.message, "error");
}

function confirmAction({ title, text, label, url, onConfirm }) {
  const modal = document.getElementById("confirm-modal");
  const form = document.getElementById("confirm-form");
  const dialog = bootstrap.Modal.getOrCreateInstance(modal);
  document.getElementById("confirm-title").textContent = title;
  document.getElementById("confirm-text").textContent = text;
  document.getElementById("confirm-submit").textContent = label;
  if (url) form.action = url;
  form.onsubmit = onConfirm ? (event) => {
    event.preventDefault();
    dialog.hide();
    onConfirm();
  } : null;
  dialog.show();
}

const NetMapUi = { toast, clearErrors, fieldErrors, confirm: confirmAction };

document.querySelectorAll("#toast-stack .app-toast").forEach((item) => {
  item.remove();
  toast(item.textContent.trim(), item.dataset.level);
});

document.querySelectorAll("[data-confirm-url]").forEach((button) => {
  button.addEventListener("click", () => {
    confirmAction({
      title: button.dataset.confirmTitle,
      text: button.dataset.confirmText,
      label: button.dataset.confirmLabel,
      url: button.dataset.confirmUrl,
    });
  });
});

const mapModal = document.getElementById("map-modal");
if (mapModal) {
  const form = document.getElementById("map-form");
  const dialog = bootstrap.Modal.getOrCreateInstance(mapModal);
  document.querySelectorAll("[data-map-url]").forEach((button) => {
    button.addEventListener("click", () => {
      form.action = button.dataset.mapUrl;
      document.getElementById("map-modal-title").textContent = button.dataset.mapTitle;
      form.elements.name.value = button.dataset.mapName ?? "";
      form.elements.description.value = button.dataset.mapDescription ?? "";
      clearErrors(form);
      dialog.show();
    });
  });
  mapModal.addEventListener("shown.bs.modal", () => form.elements.name.focus());
  if (mapModal.dataset.autoOpen) dialog.show();
}
