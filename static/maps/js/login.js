// Вход

import { CompactEncrypt, importJWK } from "../../vendor/jose/encrypt.js";

const form = document.getElementById("login");
const login = document.getElementById("login-user");
const password = document.getElementById("login-password");
const error = document.getElementById("login-error");
const button = form.querySelector("button[type=submit]");
const reveal = form.querySelector(".reveal");

reveal.addEventListener("click", () => {
  const visible = password.type === "password";
  password.type = visible ? "text" : "password";
  reveal.setAttribute("aria-label", visible ? "Скрыть пароль" : "Показать пароль");
  reveal.setAttribute("aria-pressed", String(visible));
});

function showError(message) {
  error.textContent = message;
  error.hidden = false;
}

if (window.crypto?.subtle) button.disabled = false;
else showError("Откройте сайт через HTTPS для защищённого входа.");

window.addEventListener("pageshow", (event) => {
  if (event.persisted) window.location.reload();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.disabled) return;
  button.disabled = true;
  error.hidden = true;
  try {
    const response = await fetch(form.dataset.keyUrl, {
      method: "POST",
      headers: { "X-CSRFToken": form.elements.csrfmiddlewaretoken.value },
      redirect: "error",
    });
    const data = await response.json();
    if (!response.ok) {
      showError(data.error || "Не удалось получить ключ входа.");
      button.disabled = false;
      return;
    }
    const key = await importJWK(data.key, "ECDH-ES");
    const payload = JSON.stringify({ username: login.value.trim(), password: password.value });
    form.elements.ticket.value = data.ticket;
    form.elements.credentials.value = await new CompactEncrypt(new TextEncoder().encode(payload))
      .setProtectedHeader({ alg: "ECDH-ES", enc: "A256GCM" })
      .encrypt(key);
    password.value = "";
    form.submit();
  } catch {
    showError("Не удалось защитить данные входа. Проверьте подключение и повторите.");
    button.disabled = false;
  }
});
