import { esc } from "../ui.js";
import { asStationTime, day, hour, localInput } from "./clock.js";
import { dispatchNames } from "./labels.js";

function hoursFields(order) {
  return `<label>开阀时间（中国标准时间）<input name="starts" type="datetime-local" step="3600"
      value="${order?.starts ? esc(localInput(order.starts)) : ""}" required></label>
    <label>连续时长（小时）<input name="duration_hours" type="number" min="1" max="3"
      value="${order?.duration_hours ?? 1}" required></label>
    <label>加留流量（L/min）<input name="reserve_lpm" type="number" min="0" max="100"
      value="${order?.reserve_lpm ?? 0}" required></label>`;
}

export function newOrder(circuits, start) {
  return `<form data-draft class="air-form">
    <label>档号<input name="code" placeholder="SHIFT-26" maxlength="20" required></label>
    <label>节目或演示名称<input name="title" maxlength="100" required></label>
    <label>供气回路<select name="circuit_code">${circuits.map(circuit =>
      `<option value="${esc(circuit.code)}">${esc(circuit.code)} · ${esc(circuit.name)}</option>`).join("")}</select></label>
    ${hoursFields({starts: start})}<button>保存草稿</button>
  </form>`;
}

export function orderCard(order, writable, signer, blocked = null) {
  const draft = order.state === "draft";
  return `<article class="shift-order${blocked?.kind === "quota" ? " is-over-quota" : ""}"
      data-signing-blocked="${blocked ? esc(blocked.kind) : "false"}">
    <header><span>${esc(order.code)} · ${dispatchNames[order.state]}</span><h3>${esc(order.title)}</h3>
      <p>${esc(order.circuit_code)} ｜ ${day(order.starts)} ${hour(order.starts)} ｜ ${order.duration_hours} 小时
      ｜ 合计 ${order.demand_lpm + order.reserve_lpm} L/min</p></header>
    ${draft && writable ? `<details><summary>调整档期或保留量</summary><form class="air-form" data-adjust="${esc(order.code)}">
      ${hoursFields(order)}<button>保存调整</button></form></details>` : ""}
    ${draft && signer ? `<button data-publish="${esc(order.code)}"
        data-signing-blocked="${blocked ? esc(blocked.kind) : "false"}"
        ${blocked ? "disabled aria-disabled=\"true\"" : ""}
        title="${blocked ? esc(blocked.reason) : "逐小时核对预测和已签预留"}">发布开阀令</button>` : ""}
    ${draft && signer && blocked ? `<p class="signing-paused" role="status"><strong>${blocked.kind === "quota" ? "超额时段，暂停新签：" : "暂不能签发："}</strong>${esc(blocked.reason)}</p>` : ""}
    ${order.state === "published" && signer ? `<button data-cancel="${esc(order.code)}">撤销并退回余量</button>` : ""}
    ${draft ? "" : `<a data-card="${esc(order.code)}" href="/#opening">查看班前卡</a>`}
  </article>`;
}

export function toRequest(values) {
  return {...values, starts: asStationTime(values.starts)};
}
