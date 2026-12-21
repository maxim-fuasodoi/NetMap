// Мышь и выделение

import { positionOf } from "./canvas.js";

export function installGestures(view, actions) {
  const { cy, container } = view;
  const band = document.getElementById("rubber-band");
  const coords = document.getElementById("cursor-position");
  const guide = document.getElementById("link-guide");
  const line = guide.querySelector("line");
  let drag = null;
  let pointer = null;

  function local(event) {
    const rect = container.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  function updateGuide() {
    const origin = cy.$("node.origin");
    if (!origin.length || !pointer) {
      guide.setAttribute("hidden", "");
      return;
    }
    const start = origin.renderedPosition();
    line.setAttribute("x1", start.x);
    line.setAttribute("y1", start.y);
    line.setAttribute("x2", pointer.x);
    line.setAttribute("y2", pointer.y);
    guide.removeAttribute("hidden");
  }

  function start(event, target) {
    if (drag || (event.button !== 0 && event.button !== 2)) return;
    const pan = event.button === 2;
    if (!pan && actions.busy()) return;
    container.focus({ preventScroll: true });
    const node = target !== cy && target.isNode();
    const kind = pan ? "pan" : actions.tool() ? "tool" : node ? "move" : "box";
    drag = {
      kind, target, from: local(event), pan: { ...cy.pan() }, moved: false,
      add: event.ctrlKey || event.metaKey, button: event.button,
    };
    if (pan) container.classList.add("panning");
    event.preventDefault();
  }

  function bounds(point) {
    return {
      x1: Math.min(drag.from.x, point.x), y1: Math.min(drag.from.y, point.y),
      x2: Math.max(drag.from.x, point.x), y2: Math.max(drag.from.y, point.y),
    };
  }

  function move(event) {
    if (!drag && !container.contains(event.target)) return;
    pointer = local(event);
    const model = view.modelPosition(event.clientX, event.clientY);
    coords.textContent = `X ${Math.round(model.x)}  ·  Y ${Math.round(model.y)}`;
    if (actions.tool()) updateGuide();
    if (!drag) return;
    const dx = pointer.x - drag.from.x;
    const dy = pointer.y - drag.from.y;
    if (!drag.moved && Math.hypot(dx, dy) < 3) return;
    if (!drag.moved && drag.kind === "move") {
      if (!drag.target.hasClass("picked") && !actions.choose(drag.target, drag.add, true)) {
        cancel();
        return;
      }
      if (!drag) return;
      drag.before = view.selected().nodes().map(positionOf);
      container.classList.add("moving");
    }
    drag.moved = true;
    if (drag.kind === "pan") {
      cy.pan({ x: drag.pan.x + dx, y: drag.pan.y + dy });
    } else if (drag.kind === "box") {
      const { x1, x2, y1, y2 } = bounds(pointer);
      band.hidden = false;
      Object.assign(band.style, {
        transform: `translate(${x1}px,${y1}px)`, width: `${x2 - x1}px`, height: `${y2 - y1}px`,
      });
    } else if (drag.kind === "move") {
      const zoom = cy.zoom();
      cy.batch(() => {
        for (const { id, x, y } of drag.before) {
          cy.getElementById(id).position({ x: x + dx / zoom, y: y + dy / zoom });
        }
      });
      actions.dragging();
    }
  }

  function reset() {
    drag = null;
    band.hidden = true;
    container.classList.remove("panning", "moving");
  }

  function end(event) {
    if (!drag || drag.button !== event.button) return;
    const { kind, moved, target, add, before } = drag;
    const box = bounds(local(event));
    reset();
    if (kind === "pan") return;
    if (!moved) {
      actions.tap(target, add, view.modelPosition(event.clientX, event.clientY));
    } else if (kind === "move") {
      const after = before.map(({ id }) => positionOf(cy.getElementById(id)));
      actions.moved(before, after);
    } else if (kind === "box") {
      const ids = new Set(add ? view.selected().nodes().map((n) => n.id()) : []);
      cy.nodes(":visible").forEach((node) => {
        const { x, y } = node.renderedPosition();
        if (x >= box.x1 && x <= box.x2 && y >= box.y1 && y <= box.y2) ids.add(node.id());
      });
      actions.select([...ids]);
    }
    updateGuide();
  }

  function cancel() {
    if (!drag) return false;
    if (drag.before) {
      for (const { id, x, y } of drag.before) cy.getElementById(id).position({ x, y });
      actions.dragging();
    }
    reset();
    return true;
  }

  cy.on("mousedown", (event) => {
    if (event.originalEvent.button === 0) start(event.originalEvent, event.target);
  });
  container.addEventListener("mousedown", (event) => {
    if (event.button !== 2) return;
    event.stopImmediatePropagation();
    start(event, cy);
  }, true);
  container.addEventListener("contextmenu", (event) => event.preventDefault());
  container.addEventListener("wheel", (event) => {
    event.preventDefault();
    if (drag) return;
    const speed = event.deltaMode ? 0.05 : 0.0017;
    view.zoomBy(Math.exp(Math.max(-0.45, Math.min(0.45, -event.deltaY * speed))), local(event));
  }, { passive: false });
  window.addEventListener("mousemove", move);
  window.addEventListener("mouseup", end, true);
  window.addEventListener("blur", cancel);
  container.addEventListener("mouseleave", () => { coords.textContent = ""; });
  cy.on("viewport", updateGuide);
  return { cancel, updateGuide, active: () => Boolean(drag) };
}
