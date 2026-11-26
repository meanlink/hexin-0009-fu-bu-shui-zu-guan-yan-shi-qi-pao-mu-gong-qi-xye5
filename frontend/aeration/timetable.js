import { esc } from "../ui.js";
import { day, hour } from "./clock.js";
import { budgetNames } from "./labels.js";

export function slots(points, active) {
  if (!points.length) return '<p class="empty">现版还没有时序结果。先到<a href="/#history">时序仪表</a>拟合，再尝试发布。</p>';
  return `<div class="meter-key"><span>时段（中国标准时间）</span><span>数字显示可分配 L/min</span></div>
    <div class="hour-grid">${points.map(point => {
      const ratio = point.headroom_lpm > 0 ? Math.min(100, 100 * point.booked_lpm / point.headroom_lpm) : 0;
      return `<button data-hour="${esc(point.hour)}" type="button" aria-pressed="${point.hour === active}"
        title="${day(point.hour)} ${hour(point.hour)} · ${budgetNames[point.budget]}" class="meter-hour">
          <span>${hour(point.hour)}</span><strong>${point.free_lpm}</strong>
          <i aria-hidden="true" style="--reserved:${ratio.toFixed(2)}%"></i>
        </button>`;
    }).join("")}</div>`;
}

export function focusSlot(point) {
  if (!point) return "";
  return `<div class="focus-slot"><h2>${day(point.hour)} ${hour(point.hour)} 总管预算</h2>
    <dl><div><dt>预测余量</dt><dd>${point.headroom_lpm} L/min</dd></div>
      <div><dt>已预留</dt><dd>${point.booked_lpm} L/min</dd></div>
      <div><dt>可用</dt><dd>${point.free_lpm} L/min</dd></div></dl>
    ${point.bookings.length ? `<p>${point.bookings.map(item =>
      esc(item.circuit_code) + " · " + item.reserved_lpm + " L/min").join(" ｜ ")}</p>` : "<p>本时段还没有已发布档期。</p>"}
  </div>`;
}
