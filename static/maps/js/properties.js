// Свойства выбранных объектов

import { positionOf } from "./canvas.js";

export function properties(view, actions) {
  const card = document.getElementById("props-card");
  const title = document.getElementById("props-kind");
  const draft = document.getElementById("props-draft");
  const nodeForm = document.getElementById("node-form");
  const linkForm = document.getElementById("link-form");
  const group = document.getElementById("group-props");
  const coords = document.getElementById("node-coords");
  let edited = null;
  let initial = "";

  function showCoordinates() {
    if (nodeForm.hidden || !edited) return;
    const { x, y } = positionOf(edited);
    coords.textContent = `X ${x}  ·  Y ${y}`;
  }

  function endpoints() {
    const nodes = view.cy.nodes().map((node) => node.data("record"));
    nodes.sort((a, b) => a.name.localeCompare(b.name, "ru", { numeric: true }));
    const labels = nodes.map((node) => [node.name, node.ip_address].filter(Boolean).join(" · "));
    const counts = new Map();
    for (const label of labels) counts.set(label, (counts.get(label) ?? 0) + 1);
    for (const select of [linkForm.elements.node_a, linkForm.elements.node_b]) {
      select.replaceChildren();
      for (const [i, node] of nodes.entries()) {
        const label = labels[i];
        const suffix = counts.get(label) > 1 ? ` · ${node.id.slice(0, 6)}` : "";
        select.add(new Option(label + suffix, node.id));
      }
    }
  }

  function data(form) {
    const fields = [...form.elements].filter((input) => input.name);
    return Object.fromEntries(fields.map((input) => [input.name, input.value]));
  }

  function currentForm() {
    if (!edited) return null;
    return edited.isNode() ? nodeForm : linkForm;
  }

  function dirty() {
    const form = currentForm();
    return form && initial !== JSON.stringify(data(form));
  }

  function canLeave() {
    return !dirty() || window.confirm("Свойства ещё не применены. Отменить изменения?");
  }

  function showState() {
    const form = currentForm();
    const changed = Boolean(dirty());
    card.classList.toggle("changed", changed);
    draft.hidden = !changed;
    if (form) form.querySelector("[type=submit]").disabled = !changed;
  }

  function render() {
    const selection = view.selected();
    card.hidden = !selection.length;
    nodeForm.hidden = true;
    linkForm.hidden = true;
    group.hidden = true;
    edited = null;
    initial = "";
    card.classList.remove("changed");
    draft.hidden = true;
    if (!selection.length) return;
    if (selection.length > 1) {
      group.hidden = false;
      title.textContent = `Выбрано узлов: ${selection.length}`;
      document.getElementById("group-summary").textContent =
        `Связей с участием группы: ${selection.connectedEdges().length}`;
      return;
    }
    edited = selection[0];
    const record = edited.data("record");
    const form = currentForm();
    title.textContent = edited.isNode() ? "Свойства узла" : "Свойства связи";
    if (edited.isEdge()) endpoints();
    form.hidden = false;
    NetMapUi.clearErrors(form);
    for (const input of form.elements) {
      if (input.name) input.value = record[input.name] ?? "";
    }
    initial = JSON.stringify(data(form));
    showState();
    showCoordinates();
  }

  for (const form of [nodeForm, linkForm]) {
    form.addEventListener("input", showState);
    form.addEventListener("change", showState);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!edited || !dirty() || form !== currentForm()) return;
      const before = JSON.parse(initial);
      const after = data(form);
      actions.edit(edited.id(), edited.isNode(), before, after, form);
    });
  }
  card.querySelectorAll("[data-delete]").forEach((button) => {
    button.onclick = actions.remove;
  });
  document.getElementById("props-close").onclick = actions.close;
  return {
    render, dirty, canLeave, showCoordinates,
    focus() {
      const form = currentForm();
      if (form) form.querySelector("input").select();
    },
    lock(value) {
      for (const item of card.querySelectorAll("button, input, select, textarea")) {
        item.disabled = value;
      }
      if (!value) showState();
    },
  };
}
