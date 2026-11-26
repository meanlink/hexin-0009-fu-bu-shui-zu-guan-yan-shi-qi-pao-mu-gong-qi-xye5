import { circuits } from "./aeration/circuits.js";
import { history } from "./aeration/history.js";
import { dispatch } from "./aeration/dispatch.js";
import { opening } from "./aeration/opening.js";

export default {
  title: "复埠 · 气泡幕供气",
  subtitle: "潮窗水族科普站",
  pages: [
    {id: "circuits", title: "供气回路", render: circuits},
    {id: "history", title: "时序仪表", render: history},
    {id: "dispatch", title: "演示调度", render: dispatch},
    {id: "opening", title: "班前卡", render: opening},
  ],
};
