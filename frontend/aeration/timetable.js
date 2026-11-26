import { esc } from "../ui.js";
import { day, hour } from "./clock.js";
import { budgetNames } from "./labels.js";

export function slots(points, active) {
  if (!points.length) return '<p class="empty">现版还没有时序结果。先到<a href="/#history">时序仪表</a>拟合，再尝试发布。</p>';
  return `<div class="meter-key"><span>时段（中国标准时间）</span><span>数字显示可分配 L/min</span></div>
    <div class="hour-grid">${points.map(point => {
      const ratio = point.headroom_lpm > 0
        ? Math.min(100, 100 * point.booked_lpm / point.headroom_lpm)
        : (point.booked_lpm > 0 ? 100 : 0);
      const paused = point.paused === true || point.free_lpm <= 0;
      return `<button data-hour="${esc(point.hour)}" type="button" aria-pressed="${point.hour === active}"
        data-paused="${paused ? "true" : "false"}"
        title="${day(point.hour)} ${hour(point.hour)} · ${budgetNames[point.budget]}${paused ? " · 暂停新签" : ""}"
        class="meter-hour${paused ? " meter-hour--paused" : ""}">
          <span>${hour(point.hour)}</span><strong>${point.free_lpm}</strong>
          <i aria-hidden="true" style="--reserved:${ratio.toFixed(2)}%"></i>
        </button>`;
    }).join("")}</div>`;
}

export function focusSlot(point) {
  if (!point) return "";
  const overbooked = Number(point.overbooked_lpm) > 0;
  const paused = point.paused === true || point.free_lpm <= 0;
  return `<div class="focus-slot${overbooked ? " focus-slot--over" : paused ? " focus-slot--full" : ""}">
    <h2>${day(point.hour)} ${hour(point.hour)} 总管预算</h2>
    <dl><div><dt>预测余量</dt><dd>${point.headroom_lpm} L/min</dd></div>
      <div><dt>按小时已签预留</dt><dd>${point.booked_lpm} L/min</dd></div>
      <div><dt>扣除后可用</dt><dd>${point.free_lpm} L/min</dd></div></dl>
    ${overbooked ? `<p class="budget-warning"><strong>该小时已超额 ${point.overbooked_lpm} L/min，暂停一切新签。</strong>已签档期和原班前卡仍按原预留执行。</p>`
      : paused ? '<p class="budget-warning"><strong>该小时余量已订满，暂停新签。</strong>已签档期和原班前卡不受影响。</p>' : ""}
    ${point.bookings.length ? `<p>${point.bookings.map(item =>
      esc(item.circuit_code) + " · " + item.reserved_lpm + " L/min").join(" ｜ ")}</p>` : "<p>本时段还没有已发布档期。</p>"}
  </div>`;
}
