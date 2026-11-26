import { esc } from "../ui.js";

export function head(group, title, detail) {
  return `<header class="air-head"><p>${esc(group)}</p><h1>${esc(title)}</h1><div>${esc(detail)}</div></header>`;
}

export const notice = '<p class="air-feedback" data-feedback role="status" hidden></p>';
export const formValues = form => Object.fromEntries(new FormData(form));

export function note(root, message) {
  const status = root.querySelector("[data-feedback]");
  status.textContent = message;
  status.hidden = !message;
}

export function attempt(root, button, callback) {
  return async event => {
    event.preventDefault();
    button.disabled = true;
    try { await callback(); }
    catch (error) { note(root, error.message); }
    finally { button.disabled = false; }
  };
}

export function valve(circuit) {
  return `<div class="valve-stamp">
    <div aria-hidden="true" class="valve-shape"><i></i></div>
    <div><strong>${esc(circuit.code)} · ${esc(circuit.name)}</strong>
    <small>${esc(circuit.cabinet)} ｜ 停阀复位 ${circuit.rest_hours} 小时</small></div>
    <span>${circuit.demand_lpm} <small>L/min</small></span>
  </div>`;
}
