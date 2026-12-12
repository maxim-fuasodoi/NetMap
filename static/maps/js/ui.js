// Тосты, подтверждение удаления и форма карты

const TOAST_DELAY = { error: 8000, warning: 6000 };
const TOAST_DEFAULT_DELAY = 4000;

function showToast(message, level = "info") {
  const stack = document.getElementById("toast-stack");
  if (!stack) return;
  const element = document.createElement("div");
  element.className = "app-toast toast";
  element.dataset.level = level;
  element.setAttribute("role", "status");

  const body = document.createElement("div");
  body.className = "app-toast-body";
  body.textContent = message;

  const closeButton = document.createElement("button");
  closeButton.type = "button";
  closeButton.className = "btn-close";
  closeButton.setAttribute("aria-label", "Закрыть");
  closeButton.addEventListener("click", () => toast.hide());

  element.append(body, closeButton);
  stack.appendChild(element);

  const toast = new bootstrap.Toast(element, { delay: TOAST_DELAY[level] ?? TOAST_DEFAULT_DELAY });
  element.addEventListener("hidden.bs.toast", () => element.remove());
  toast.show();
}

const NetMapUi = { toast: showToast };

function showServerToasts() {
  document.querySelectorAll(".app-toast").forEach((element) => {
    const delay = TOAST_DELAY[element.dataset.level] ?? TOAST_DEFAULT_DELAY;
    const toast = new bootstrap.Toast(element, { delay });
    element.addEventListener("hidden.bs.toast", () => element.remove());
    toast.show();
  });
}

function initConfirm() {
  const modal = document.getElementById("confirm-modal");
  if (!modal) return;
  const form = document.getElementById("confirm-form");
  const title = document.getElementById("confirm-title");
  const text = document.getElementById("confirm-text");
  const submit = document.getElementById("confirm-submit");

  document.querySelectorAll("[data-confirm-url]").forEach((button) => {
    button.addEventListener("click", () => {
      form.action = button.dataset.confirmUrl;
      title.textContent = button.dataset.confirmTitle;
      text.textContent = button.dataset.confirmText;
      submit.textContent = button.dataset.confirmLabel;
      bootstrap.Modal.getOrCreateInstance(modal).show();
    });
  });
}

function clearFieldErrors(form) {
  form.querySelectorAll(".is-invalid").forEach((field) => field.classList.remove("is-invalid"));
  form.querySelectorAll(".invalid-feedback").forEach((node) => node.remove());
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

document.addEventListener("DOMContentLoaded", () => {
  showServerToasts();
  initConfirm();
  initMapForm();
  openMarkedModals();
});