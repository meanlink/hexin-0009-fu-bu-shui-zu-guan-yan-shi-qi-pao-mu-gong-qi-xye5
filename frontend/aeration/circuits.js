import { can } from "../ui.js";
import { airApi } from "./api.js";
import { attempt, formValues, head, note, notice, valve } from "./layout.js";

const circuitForm = `<form data-circuit-form class="air-form">
  <label>回路编号<input name="code" placeholder="B11" maxlength="20" required></label>
  <label>演示点位<input name="name" maxlength="100" required></label>
  <label>阀柜标识<input name="cabinet" maxlength="60" required></label>
  <label>标定流量（L/min）<input name="demand_lpm" type="number" min="10" max="350" required></label>
  <label>停阀复位（小时）<input name="rest_hours" type="number" min="0" max="2" value="1" required></label>
  <button>登记回路</button>
</form>`;

export async function circuits(root) {
  const catalogue = await airApi.circuits();
  root.classList.add("air-work");
  root.innerHTML = head("潮窗水族科普站", "供气回路", "每组气泡幕有独立阀柜和标定流量，共用平台气源。")
    + `<div class="air-split"><section>
      <h2>共用总管下游</h2><div class="circuit-manifold">${catalogue.map(valve).join("") ||
      '<p class="empty">登记第一个阀柜后，再安排现场演示。</p>'}</div>
      </section><aside class="air-pane">
      <h2>站点标定</h2><p>相同阀柜两次演示之间要留出停阀复位。开启时加上对应档期的班中保留量。</p>
      ${can("operator", "admin") ? circuitForm : ""}
      ${notice}</aside></div>`;
  const form = root.querySelector("[data-circuit-form]");
  if (form) form.onsubmit = attempt(root, form.querySelector("button"), async () => {
    const circuit = await airApi.addCircuit(formValues(form));
    await circuits(root);
    note(root, "已登记 " + circuit.code);
  });
}
