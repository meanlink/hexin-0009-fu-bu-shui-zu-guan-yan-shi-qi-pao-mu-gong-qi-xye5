import { can } from "../ui.js";
import { airApi } from "./api.js";
import { day, hour } from "./clock.js";
import { attempt, formValues, head, note, notice } from "./layout.js";
import { newOrder, orderCard, toRequest } from "./orders.js";
import { preference, select } from "./state.js";
import { focusSlot, slots } from "./timetable.js";

export function signingBlock(order, pointsByTime) {
  if (order.state !== "draft") return null;
  const start = Date.parse(order.starts);
  if (!Number.isFinite(start)) return null;
  for (let offset = 0; offset < order.duration_hours; offset += 1) {
    const stamp = start + offset * 3_600_000;
    const point = pointsByTime.get(stamp);
    if (!point) {
      return {
        kind: "missing",
        reason: `${day(stamp)} ${hour(stamp)} 没有可用预测覆盖，暂不能签发。`,
      };
    }
    if (point.paused === true || Number(point.free_lpm) <= 0) {
      const over = Number(point.overbooked_lpm) > 0 ? "已超过预测余量" : "预测余量已订满";
      return {
        kind: "quota",
        reason: `${day(point.hour)} ${hour(point.hour)} ${over}：已签 ${point.booked_lpm}/${point.headroom_lpm} L/min，该小时暂停新签。`,
      };
    }
  }
  return null;
}

export async function dispatch(root) {
  const [forecast, board, circuits] = await Promise.all([airApi.forecast(), airApi.dispatch(), airApi.circuits()]);
  const points = forecast.points;
  const pointsByTime = new Map(points.map(point => [Date.parse(point.hour), point]));
  const defaultSlot = points.find(point => hour(point.hour) === "16:00");
  const selected = preference("hour", points.map(point => point.hour), defaultSlot?.hour);
  const current = points.find(point => point.hour === selected);
  const mutable = can("operator", "admin");
  const signer = can("admin");
  root.classList.add("air-work");
  root.innerHTML = head("开阀排程", "演示调度", "班前先选整点预算。发布会逐小时检查共享气量与回路复位。")
    + `<section class="timeboard"><h2>下一周期 · R${forecast.revision}</h2>${slots(points, selected)}</section>
      <div class="air-split schedule-detail"><section>
      ${focusSlot(current)}
      <h2>班次草稿及发布记录</h2>
      ${board.map(order => orderCard(
        order, mutable, signer, signingBlock(order, pointsByTime),
      )).join("") || '<p class="empty">暂无档期，可从右侧登记一场演示。</p>'}
      </section><aside class="air-pane"><h2>添加演示档期</h2>
      ${mutable && circuits.length ? newOrder(circuits, selected) : "<p>当前可查阅档期和预算。</p>"}
      ${notice}</aside></div>`;
  for (const button of root.querySelectorAll("[data-hour]")) {
    button.onclick = async () => {
      select("hour", button.dataset.hour);
      try {
        await dispatch(root);
        root.querySelector('[data-hour][aria-pressed="true"]').focus();
      } catch (error) { note(root, error.message); }
    };
  }
  const redraw = (control, operation, message) => attempt(root, control, async () => {
    await operation();
    await dispatch(root);
    note(root, message);
  });
  const form = root.querySelector("[data-draft]");
  if (form) form.onsubmit = redraw(form.querySelector("button"),
    () => airApi.addDispatch(toRequest(formValues(form))), "档期已保存，待负责人发布。");
  for (const adjust of root.querySelectorAll("[data-adjust]")) {
    adjust.onsubmit = redraw(adjust.querySelector("button"), () =>
      airApi.adjust(adjust.dataset.adjust, toRequest(formValues(adjust))), "档期调整已保存。");
  }
  for (const control of root.querySelectorAll("[data-publish]")) {
    control.onclick = redraw(control, () => airApi.publish(control.dataset.publish), "开阀令已发布，已扣除对应时段的总管预算。");
  }
  for (const control of root.querySelectorAll("[data-cancel]")) {
    control.onclick = redraw(control, () => airApi.cancel(control.dataset.cancel), "开阀令已撤销，共用预算已释放。");
  }
  for (const link of root.querySelectorAll("[data-card]")) link.onclick = () => select("card", link.dataset.card);
}
