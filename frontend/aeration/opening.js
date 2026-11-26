import { esc } from "../ui.js";
import { airApi } from "./api.js";
import { day, hour } from "./clock.js";
import { dispatchNames } from "./labels.js";
import { head, note, notice, valve } from "./layout.js";
import { preference, select } from "./state.js";

export async function opening(root) {
  const orders = (await airApi.dispatch()).filter(order => order.state !== "draft");
  const code = preference("card", orders.map(order => order.code));
  const banner = head("开阀交接", "班前卡", "保留发布时的预测版次、逐时预留和阀柜回路，用于班前确认。");
  root.classList.add("air-work", "print-card");
  if (!code) {
    root.innerHTML = banner + '<h2>待签发</h2><p>发布开阀令后，本页为当班员显示相应步骤。</p>';
    return;
  }
  const {dispatch, hours} = await airApi.opening(code);
  const canceled = dispatch.state === "canceled";
  root.innerHTML = banner + `<div class="air-split">
    <section class="opening-ticket">
      <header><span>${esc(dispatch.code)} ｜ ${dispatchNames[dispatch.state]}</span><h2>${esc(dispatch.title)}</h2>
      <p>${day(dispatch.starts)} ${hour(dispatch.starts)} ｜ ${dispatch.duration_hours} 小时</p></header>
      ${valve({...dispatch, code: dispatch.circuit_code, name: dispatch.circuit_name})}
      ${canceled ? '<p class="canceled-status">档期已撤销，按此卡开启的授权已失效。</p>' : `<ol class="opening-steps">
      <li>班前核对 ${esc(dispatch.cabinet)}，确认回路 ${esc(dispatch.circuit_code)} 与节目单一致。</li>
      <li>按以下整点档启阀，逐时保留规定的分流量。</li>
      <li>演示结束关闭回路，记录停阀复位时长 ${dispatch.rest_hours} 小时。</li></ol>`}
      <ul class="hour-signoffs">${hours.map(slot => `<li><strong>${day(slot.hour)} ${hour(slot.hour)}</strong>
        <span>R${slot.revision} ｜ 预留 ${slot.reserved_lpm} L/min ｜ 总管 ${slot.headroom_lpm} L/min</span></li>`).join("")}</ul>
    </section><aside class="air-pane no-print">
      <h2>签发登记</h2><label>班前卡<select data-card-select>${orders.map(item =>
        `<option value="${esc(item.code)}"${item.code === code ? " selected" : ""}>${esc(item.code)} · ${esc(item.title)}</option>`).join("")}</select></label>
      <p>签发员 ${esc(dispatch.published_by)}<br>签发时点 ${day(dispatch.published_at)} ${hour(dispatch.published_at)}</p>
      <button id="print-card">打印班前卡</button>${notice}
    </aside></div>`;
  root.querySelector("[data-card-select]").onchange = async event => {
    select("card", event.target.value);
    try { await opening(root); }
    catch (error) { note(root, error.message); }
  };
  root.querySelector("#print-card").onclick = () => window.print();
}
