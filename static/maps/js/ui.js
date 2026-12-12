// Тосты, подтверждение удаления и форма карты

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