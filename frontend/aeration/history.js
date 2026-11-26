import { can, table } from "../ui.js";
import { airApi } from "./api.js";
import { asStationTime, day, hour } from "./clock.js";
import { sensorStrip } from "./history-chart.js";
import { attempt, formValues, head, note, notice } from "./layout.js";

const logForm = `<form class="air-form" data-read-form>
  <label>采样时间（中国标准时间）<input name="hour" type="datetime-local" step="3600" required></label>
  <label>总管表压（kPa）<input name="gauge_kpa" type="number" min="80" max="400" step=".01" required></label>
  <label>可用流量（L/min）<input name="headroom_lpm" type="number" min="0" max="700" step=".01" required></label>
  <button>记入历史</button>
</form>`;

export async function history(root) {
  const [series, forecast] = await Promise.all([airApi.readings(), airApi.forecast()]);
  const model = forecast.model;
  const canOperate = can("operator", "admin");
  root.classList.add("air-work");
  root.innerHTML = head("总管历史", "时序仪表", "连贯的整点流量决定下一天调度所用的余量曲线。")
    + `<div class="air-split"><section>
      <h2>总管余量纸带</h2>${sensorStrip(series.readings)}
      <h2>末尾采样</h2>
      ${table(["日期/时间", "表压 kPa", "流量 L/min"], series.readings.slice(-5).reverse().map(row =>
        [day(row.hour) + " " + hour(row.hour), row.gauge_kpa, row.headroom_lpm]))}
      </section><aside class="air-pane">
      <h2>交班预测</h2>
      <div class="budget-label" id="fit-state">${model ? `<strong>24 小时就绪 · R${series.revision}</strong>
        <span>输入至 ${day(model.observed_through)} ${hour(model.observed_through)}</span>
        <span>暖机后一步误差 RMSE：${model.holdover_rmse ?? "待积累"} L/min</span>`
        : `<strong>R${series.revision} 等待计算</strong><span>补录读数会使前次预测退为历史。</span>`}</div>
      ${canOperate ? '<button id="run-forecast">预测下一天</button><h2 class="air-second">补录表压与余量</h2>' + logForm : ""}
      ${notice}</aside></div>`;
  const compute = root.querySelector("#run-forecast");
  if (compute) compute.onclick = attempt(root, compute, async () => {
    note(root, "正在拟合时序……");
    const result = await airApi.runForecast();
    await history(root);
    note(root, result.stale ? "采样版已经变化，请重新拟合。" : `R${result.revision} 已生成 ${result.hours} 个预测时段。`);
  });
  const form = root.querySelector("[data-read-form]");
  if (form) form.onsubmit = attempt(root, form.querySelector("button"), async () => {
    const data = formValues(form);
    const result = await airApi.record({...data, hour: asStationTime(data.hour)});
    await history(root);
    note(root, "读数已记录，历史更新为 R" + result.revision + "。");
  });
}
