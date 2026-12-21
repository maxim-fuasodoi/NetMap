// Сохранение расположения

const same = (a, b) => a && b && a.x === b.x && a.y === b.y;

export function positionQueue(config) {
  const pending = new Map();
  const stored = new Map();
  const unconfirmed = new Set();
  const button = document.getElementById("save-positions");
  const status = document.getElementById("save-status");
  const toggle = document.getElementById("autosave-toggle");
  const preference = `netmap:${config.mapId}:autosave`;
  let timer = 0;
  let saving = null;
  let failed = false;
  let repeat = false;
  let paused = false;

  function display() {
    const count = pending.size;
    if (!count) failed = false;
    button.disabled = paused || Boolean(saving) || !count;
    button.querySelector("span").textContent = failed ? "Повторить" : "Сохранить";
    status.dataset.state = saving ? "busy" : failed ? "error" : count ? "dirty" : "saved";
    status.textContent = saving ? "Сохраняю…" : failed ? "Ошибка записи" :
      count ? `Не сохранено: ${count}` : "Сохранено";
  }

  function schedule() {
    clearTimeout(timer);
    if (!paused && toggle.checked && pending.size) timer = window.setTimeout(save, 1100);
  }

  function moved(points) {
    for (const point of points) {
      if (!saving && !unconfirmed.has(point.id) && same(stored.get(point.id), point)) {
        pending.delete(point.id);
      } else {
        pending.set(point.id, { ...point });
      }
    }
    display();
    schedule();
  }

  async function send(positions) {
    try {
      const result = await NetMapApi.post(config.positionsUrl, { positions });
      if (result.saved !== positions.length) throw new Error("Сохранены не все позиции.");
      for (const point of positions) {
        if (!stored.has(point.id)) continue;
        unconfirmed.delete(point.id);
        stored.set(point.id, point);
        if (same(pending.get(point.id), point)) pending.delete(point.id);
      }
      failed = false;
      return true;
    } catch (error) {
      for (const point of positions) unconfirmed.add(point.id);
      failed = true;
      NetMapUi.toast(`${error.message} Повторите сохранение расположения.`, "error");
      return false;
    }
  }

  function save() {
    clearTimeout(timer);
    if (paused || saving) {
      repeat = true;
      return saving ?? Promise.resolve(false);
    }
    if (!pending.size) return Promise.resolve(true);
    saving = send([...pending.values()]).then((ok) => {
      const again = repeat;
      saving = null;
      repeat = false;
      display();
      if (ok && pending.size) {
        if (again) return save();
        schedule();
      }
      return ok;
    });
    display();
    return saving;
  }

  try {
    toggle.checked = localStorage.getItem(preference) === "true";
  } catch {
    toggle.checked = false;
  }
  toggle.addEventListener("change", () => {
    schedule();
    try {
      localStorage.setItem(preference, String(toggle.checked));
    } catch {
      NetMapUi.toast("Настройка действует до закрытия страницы.");
    }
  });
  button.addEventListener("click", save);

  return {
    save,
    moved,
    count: () => pending.size,
    pause() {
      paused = true;
      clearTimeout(timer);
      display();
      return saving ?? Promise.resolve();
    },
    resume() {
      paused = false;
      display();
      if (repeat) {
        repeat = false;
        save();
      } else if (!failed) schedule();
    },
    remember(nodes) {
      for (const { id, x, y } of nodes) stored.set(id, { id, x, y });
      display();
    },
    forget(ids) {
      for (const id of ids) {
        pending.delete(id);
        stored.delete(id);
        unconfirmed.delete(id);
      }
      display();
    },
  };
}
