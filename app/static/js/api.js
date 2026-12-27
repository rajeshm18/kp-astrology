// Thin fetch wrapper for the local JSON API (same origin only).

export class ApiError extends Error {
  constructor(message, status, body) { super(message); this.status = status; this.body = body; }
}

function detailText(detail) {
  if (!detail) return "";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => {
      const field = Array.isArray(d.loc) ? d.loc.filter((x) => x !== "body" && x !== "query").join(".") : "";
      const msg = String(d.msg || "").replace(/^Value error, /, "");
      return field ? `${field.replace(/_/g, " ")}: ${msg}` : msg;
    }).join("; ");
  }
  return JSON.stringify(detail);
}

async function request(method, path, body) {
  const opts = { method, headers: { Accept: "application/json" } };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(path, opts);
  } catch (e) {
    throw new ApiError("Cannot reach the local server. Is it still running? (start.bat)", 0, null);
  }
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) throw new ApiError(detailText(data && data.detail) || `${res.status} ${res.statusText}`, res.status, data);
  return data;
}

const q = (params) => {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") u.set(k, v);
  const s = u.toString();
  return s ? `?${s}` : "";
};

export const api = {
  places: (text, limit = 15) => request("GET", `/api/places${q({ q: text, limit })}`),
  myPlaces: () => request("GET", "/api/places/mine"),
  saveMyPlace: (p) => request("POST", "/api/places/mine", p),
  deleteMyPlace: (id) => request("DELETE", `/api/places/mine/${encodeURIComponent(id)}`),
  clients: (text = "") => request("GET", `/api/clients${q({ q: text })}`),
  client: (id) => request("GET", `/api/clients/${encodeURIComponent(id)}`),
  createClient: (data) => request("POST", "/api/clients", data),
  updateClient: (id, data) => request("PUT", `/api/clients/${encodeURIComponent(id)}`, data),
  deleteClient: (id) => request("DELETE", `/api/clients/${encodeURIComponent(id)}`),
  clientChart: (id) => request("GET", `/api/clients/${encodeURIComponent(id)}/chart`),
  expandDasha: (period, tz) => request("POST", "/api/dasha/expand",
    { lords: period.lords, start_jd: period.start_jd, end_jd: period.end_jd, tz }),
  rulingPlanets: (place) => request("GET", `/api/ruling-planets${q(place || {})}`),
  settings: () => request("GET", "/api/settings"),
  saveSettings: (s) => request("PUT", "/api/settings", s),
  about: () => request("GET", "/api/about"),
  events: () => request("GET", "/api/events"),
  predict: (id, body) => request("POST", `/api/clients/${encodeURIComponent(id)}/predict`, body),
  reading: (id, body = {}) => request("POST", `/api/clients/${encodeURIComponent(id)}/reading`, body),
  horaryChart: (h) => request("POST", "/api/horary/chart", h),
  horaryPredict: (body) => request("POST", "/api/horary/predict", body),
  horaryReading: (body) => request("POST", "/api/horary/reading", body),
  horaryList: (id) => request("GET", `/api/clients/${encodeURIComponent(id)}/horary`),
  horarySave: (id, h) => request("POST", `/api/clients/${encodeURIComponent(id)}/horary`, h),
  horaryDelete: (id, hid) => request("DELETE", `/api/clients/${encodeURIComponent(id)}/horary/${encodeURIComponent(hid)}`),
  transits: (body) => request("POST", "/api/transits", body),
  llmStatus: () => request("GET", "/api/llm/status"),
  teasers: (id, body) => request("POST", `/api/clients/${encodeURIComponent(id)}/teasers`, body),
  explore: (id) => request("GET", `/api/clients/${encodeURIComponent(id)}/explore`),
  llmWarmup: () => request("POST", "/api/llm/warmup", {}),
  // batch 1: question journal, life timeline, family links
  journal: (id) => request("GET", `/api/clients/${encodeURIComponent(id)}/journal`),
  journalEntry: (id, jid) => request("GET", `/api/clients/${encodeURIComponent(id)}/journal/${encodeURIComponent(jid)}`),
  journalSave: (id, draft) => request("POST", `/api/clients/${encodeURIComponent(id)}/journal`, { draft }),
  journalDelete: (id, jid) => request("DELETE", `/api/clients/${encodeURIComponent(id)}/journal/${encodeURIComponent(jid)}`),
  journalOutcome: (id, jid, body) => request("PUT", `/api/clients/${encodeURIComponent(id)}/journal/${encodeURIComponent(jid)}/outcome`, body),
  journalAgain: (id, jid) => request("POST", `/api/clients/${encodeURIComponent(id)}/journal/${encodeURIComponent(jid)}/again`, {}),
  timeline: (id) => request("GET", `/api/clients/${encodeURIComponent(id)}/timeline`),
  family: (id) => request("GET", `/api/clients/${encodeURIComponent(id)}/family`),
  familyAdd: (id, body) => request("POST", `/api/clients/${encodeURIComponent(id)}/family`, body),
  familyUpdate: (id, lid, body) => request("PUT", `/api/clients/${encodeURIComponent(id)}/family/${encodeURIComponent(lid)}`, body),
  familyDelete: (id, lid) => request("DELETE", `/api/clients/${encodeURIComponent(id)}/family/${encodeURIComponent(lid)}`),
  // batch 2: Today for you, Muhurat finder, Yearly forecast booklet (long runs are background jobs)
  today: (id, body = {}) => request("POST", `/api/clients/${encodeURIComponent(id)}/today`, body),
  muhuratTypes: () => request("GET", "/api/muhurat/types"),
  muhurat: (id, body) => request("POST", `/api/clients/${encodeURIComponent(id)}/muhurat`, body),
  muhuratSave: (id, search, window) => request("POST", `/api/clients/${encodeURIComponent(id)}/muhurat/journal`, { search, window }),
  yearly: (id, body) => request("POST", `/api/clients/${encodeURIComponent(id)}/yearly`, body),
  job: (jid) => request("GET", `/api/jobs/${encodeURIComponent(jid)}`),
  // batch 3: marriage matching, birth-time helper
  matchingPartners: (id) => request("GET", `/api/clients/${encodeURIComponent(id)}/matching/partners`),
  matching: (id, body) => request("POST", `/api/clients/${encodeURIComponent(id)}/matching`, body),
  matchingSave: (id, body) => request("POST", `/api/clients/${encodeURIComponent(id)}/matching/journal`, body),
  birthTime: (id, body) => request("POST", `/api/clients/${encodeURIComponent(id)}/birthtime`, body),
  birthTimeCompare: (id, time) => request("POST", `/api/clients/${encodeURIComponent(id)}/birthtime/compare`, { time }),
  pollJob,
  askStream,
};

/** Poll a background job until it is done (or failed); onProgress(fraction, message) after each poll. */
async function pollJob(jid, onProgress, { interval = 400, signal } = {}) {
  for (;;) {
    if (signal && signal.aborted) throw new ApiError("cancelled", 0, null);
    const j = await request("GET", `/api/jobs/${encodeURIComponent(jid)}`);
    if (onProgress) onProgress(j.progress || 0, j.message || "");
    if (j.status === "done") return j.result;
    if (j.status === "error") throw new ApiError(j.error || "the job failed", 500, j);
    await new Promise((r) => setTimeout(r, interval));
  }
}

/** POST /api/clients/{id}/ask with stream:true. Calls onEvent(ev) for each server-sent event.
 *  If the server answers with JSON instead (local AI unavailable), that object is passed once. */
async function askStream(id, body, onEvent, signal) {
  let res;
  const url = id == null ? "/api/horary/ask" : `/api/clients/${encodeURIComponent(id)}/ask`;
  try {
    res = await fetch(url, {
      method: "POST", signal,
      headers: { "Content-Type": "application/json", Accept: "text/event-stream, application/json" },
      body: JSON.stringify({ ...body, stream: true }),
    });
  } catch (e) {
    if (e.name === "AbortError") throw e;
    throw new ApiError("Cannot reach the local server. Is it still running? (start.bat)", 0, null);
  }
  const type = res.headers.get("content-type") || "";
  if (!res.ok || !type.startsWith("text/event-stream")) {
    let data = null;
    try { data = await res.json(); } catch { /* empty */ }
    if (!res.ok) throw new ApiError(detailText(data && data.detail) || `${res.status} ${res.statusText}`, res.status, data);
    onEvent({ type: "json", ...data });
    return;
  }
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const block = buf.slice(0, i);
      buf = buf.slice(i + 2);
      const line = block.split("\n").find((l) => l.startsWith("data: "));
      if (line) onEvent(JSON.parse(line.slice(6)));
    }
  }
}
