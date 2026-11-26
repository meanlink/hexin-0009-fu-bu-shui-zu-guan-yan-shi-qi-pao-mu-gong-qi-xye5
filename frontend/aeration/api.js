import { api, pollJob } from "../ui.js";

const path = code => "/dispatch/" + encodeURIComponent(code);
const post = body => ({method: "POST", body});

export const airApi = {
  circuits: () => api("/circuits"),
  addCircuit: body => api("/circuits", post(body)),
  readings: () => api("/readings"),
  record: body => api("/readings", post(body)),
  forecast: () => api("/flow-estimate"),
  runForecast: async () => pollJob((await api("/flow-estimate", post())).job_id),
  dispatch: () => api("/dispatch"),
  addDispatch: body => api("/dispatch", post(body)),
  adjust: (code, body) => api(path(code), {method: "PATCH", body}),
  publish: code => api(path(code) + "/publish", post()),
  cancel: code => api(path(code) + "/cancel", post()),
  opening: code => api("/opening/" + encodeURIComponent(code)),
};
