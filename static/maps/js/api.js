// Запросы к серверу с CSRF-токеном

class ApiError extends Error {
  constructor(message, status, fields = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fields = fields;
  }
}

function csrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.content : "";
}

async function readPayload(response) {
  const text = await response.text();
  if (!text) return {};
  try {
    return JSON.parse(text);
  } catch {
    return { error: `Сервер вернул неожиданный ответ (${response.status}).` };
  }
}

async function request(method, url, body) {
  const headers = { "X-CSRFToken": csrfToken(), "X-Requested-With": "XMLHttpRequest" };
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let response;
  try {
    response = await fetch(url, {
      method,
      headers,
      credentials: "same-origin",
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Сервер недоступен.", 0);
  }

  const payload = await readPayload(response);
  if (!response.ok) {
    throw new ApiError(
      payload.error ?? "Не удалось выполнить запрос.",
      response.status,
      payload.errors,
    );
  }
  return payload;
}

const NetMapApi = {
  ApiError,
  get: (url) => request("GET", url),
  post: (url, body) => request("POST", url, body ?? {}),
  patch: (url, body) => request("PATCH", url, body),
  remove: (url) => request("DELETE", url),
};