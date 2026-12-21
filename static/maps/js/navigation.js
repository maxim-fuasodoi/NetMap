// Поиск, фильтрация и мини-карта

export function navigation(view, config, actions) {
  const { cy } = view;
  const hidden = new Set();
  const inputs = [...document.querySelectorAll("[data-filter-type]")];
  const legend = document.getElementById("legend");
  const toggle = document.getElementById("legend-toggle");
  const count = document.getElementById("hidden-count");
  const search = document.getElementById("node-search");
  const results = document.getElementById("search-results");
  let matches = [];
  let active = 0;

  function closeResults() {
    results.hidden = true;
    search.setAttribute("aria-expanded", "false");
    search.removeAttribute("aria-activedescendant");
  }

  function closeLegend() {
    legend.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
  }

  function highlight(index) {
    active = index;
    for (const [i, child] of [...results.children].entries()) {
      child.setAttribute("aria-selected", String(index === i));
    }
    const option = results.children[index];
    if (option) {
      search.setAttribute("aria-activedescendant", option.id);
      option.scrollIntoView({ block: "nearest" });
    }
  }

  function find(index) {
    const node = matches[index];
    if (!node || !actions.canChange()) return;
    closeResults();
    showType(node.data("record").device_type);
    actions.focus(node);
    search.value = "";
    view.container.focus({ preventScroll: true });
  }

  function renderResults() {
    const query = search.value.trim().toLowerCase();
    if (!query) return closeResults();
    results.replaceChildren();
    results.hidden = false;
    search.setAttribute("aria-expanded", "true");
    matches = cy.nodes().filter((node) => {
      const { name, ip_address: ip } = node.data("record");
      return name.toLowerCase().includes(query) || ip?.toLowerCase().includes(query);
    }).toArray();
    if (!matches.length) {
      const empty = document.createElement("p");
      empty.textContent = "Нет подходящих устройств";
      results.append(empty);
      return;
    }
    matches.forEach((node, index) => {
      const { name, ip_address: ip, device_type: type } = node.data("record");
      const option = document.createElement("button");
      option.type = "button";
      option.role = "option";
      option.tabIndex = -1;
      option.id = `result-${index}`;
      const icon = document.createElement("img");
      icon.src = config.icons[type];
      icon.alt = "";
      const title = document.createElement("span");
      title.textContent = name;
      const detail = document.createElement("small");
      detail.textContent = (ip || config.types[type]) + (hidden.has(type) ? " · Показать тип" : "");
      title.append(detail);
      option.append(icon, title);
      option.addEventListener("mousedown", (event) => event.preventDefault());
      option.addEventListener("click", () => find(index));
      results.append(option);
    });
    highlight(0);
  }

  function refresh() {
    view.filter(hidden);
    const totals = new Map();
    const all = cy.nodes();
    all.forEach((node) => {
      const type = node.data("record").device_type;
      totals.set(type, (totals.get(type) ?? 0) + 1);
    });
    for (const input of inputs) {
      const type = input.dataset.filterType;
      input.checked = !hidden.has(type);
      input.parentNode.querySelector("span").textContent = totals.get(type) ?? 0;
    }
    count.textContent = hidden.size;
    count.hidden = !hidden.size;
    const nodes = cy.nodes(":visible").length;
    const links = cy.edges(":visible").length;
    document.getElementById("node-count").textContent = hidden.size ? `${nodes} / ${all.length}` : nodes;
    document.getElementById("link-count").textContent = hidden.size ? `${links} / ${cy.edges().length}` : links;
    document.getElementById("canvas-empty").hidden = all.length > 0 || actions.tool();
    document.getElementById("no-visible").hidden = !all.length || nodes > 0 || actions.tool();
    if (!results.hidden) renderResults();
  }

  function showType(type) {
    if (hidden.delete(type)) refresh();
  }

  toggle.onclick = () => {
    if (!legend.hidden) return closeLegend();
    closeResults();
    legend.hidden = false;
    toggle.setAttribute("aria-expanded", "true");
  };
  for (const input of inputs) {
    input.addEventListener("change", () => {
      if (!actions.canChange()) {
        input.checked = !input.checked;
        return;
      }
      if (input.checked) hidden.delete(input.dataset.filterType);
      else hidden.add(input.dataset.filterType);
      refresh();
      actions.filtered();
    });
  }
  document.querySelectorAll("[data-reset]").forEach((button) => {
    button.onclick = () => {
      if (!actions.canChange()) return;
      hidden.clear();
      refresh();
      actions.filtered();
    };
  });
  search.addEventListener("input", renderResults);
  search.addEventListener("focus", renderResults);
  search.addEventListener("blur", closeResults);
  search.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      search.value = "";
      search.blur();
    } else if (matches.length && !results.hidden) {
      if (event.key === "Enter") find(active);
      else if (["ArrowDown", "ArrowUp"].includes(event.key)) {
        event.preventDefault();
        const step = event.key === "ArrowDown" ? 1 : -1;
        highlight((active + matches.length + step) % matches.length);
      }
    }
  });
  document.addEventListener("pointerdown", (event) => {
    if (!event.target.closest(".filters")) closeLegend();
  });
  return {
    refresh, showType,
    openSearch() {
      closeLegend();
      search.focus();
      search.select();
    },
    escape() {
      if (legend.hidden) return false;
      closeLegend();
      return true;
    },
  };
}

export function overview(view) {
  const { cy } = view;
  const toggle = document.getElementById("overview-toggle");
  const canvas = document.getElementById("overview-map");
  const ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  let scheduled = false;
  let scale = 1;
  let left = 0;
  let top = 0;

  function draw() {
    scheduled = false;
    const nodes = cy.nodes(":visible");
    ctx.clearRect(0, 0, width, height);
    if (!nodes.length) return;
    const box = nodes.boundingBox();
    const extent = cy.extent();
    const x1 = Math.min(box.x1, extent.x1);
    const y1 = Math.min(box.y1, extent.y1);
    const x2 = Math.max(box.x2, extent.x2);
    const y2 = Math.max(box.y2, extent.y2);
    scale = Math.min((width - 20) / (x2 - x1), (height - 20) / (y2 - y1));
    left = (width - (x1 + x2) * scale) / 2;
    top = (height - (y1 + y2) * scale) / 2;
    ctx.save();
    ctx.setTransform(scale, 0, 0, scale, left, top);
    ctx.beginPath();
    cy.edges(":visible").forEach((edge) => {
      const a = edge.source().position();
      const b = edge.target().position();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
    });
    ctx.strokeStyle = "#a3bbb1";
    ctx.lineWidth = 1.6 / scale;
    ctx.stroke();
    nodes.forEach((node) => {
      const point = node.position();
      ctx.fillStyle = node.hasClass("picked") ? "#ed772c" : "#254e47";
      ctx.beginPath();
      ctx.arc(point.x, point.y, 3.8 / scale, 0, 2 * Math.PI);
      ctx.fill();
    });
    ctx.strokeStyle = "#15826c";
    ctx.fillStyle = "#13825919";
    ctx.lineWidth = 3 / scale;
    ctx.fillRect(extent.x1, extent.y1, extent.w, extent.h);
    ctx.strokeRect(extent.x1, extent.y1, extent.w, extent.h);
    ctx.restore();
  }

  function schedule() {
    if (canvas.hidden || scheduled) return;
    scheduled = true;
    requestAnimationFrame(draw);
  }
  toggle.onclick = () => {
    canvas.hidden = !canvas.hidden;
    toggle.setAttribute("aria-expanded", String(!canvas.hidden));
    schedule();
  };
  canvas.onclick = (event) => {
    if (!cy.nodes(":visible").length) return;
    const x = event.offsetX * width / canvas.clientWidth;
    const y = event.offsetY * height / canvas.clientHeight;
    view.center((x - left) / scale, (y - top) / scale);
  };
  cy.on("viewport position add remove resize class", schedule);
  return toggle;
}
