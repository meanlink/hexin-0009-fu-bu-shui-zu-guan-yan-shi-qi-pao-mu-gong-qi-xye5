import { esc } from "../ui.js";
import { day, hour } from "./clock.js";

export function sensorStrip(readings) {
  const last = readings.slice(-48);
  if (!last.length) return '<p class="empty">请补齐两天整点读数以拟合首个时序模型。</p>';
  const max = Math.max(1, ...last.map(row => row.headroom_lpm));
  return `<figure class="sensor-strip">
    <figcaption>最近 ${last.length} 小时 ｜ ${day(last[0].hour)} 至 ${day(last.at(-1).hour)}</figcaption>
    <div class="sensor-columns">${last.map(row => `<div title="${esc(day(row.hour))} ${hour(row.hour)} ·
         ${row.headroom_lpm} L/min · ${row.gauge_kpa} kPa"><i style="--level:${(100 * row.headroom_lpm / max).toFixed(2)}%"></i></div>`).join("")}</div>
    <small>柱高使用近 48 小时内的最大余量作比例。压力和流量是分别记录的整点读数。</small>
  </figure>`;
}
