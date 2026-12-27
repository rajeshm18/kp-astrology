// Analyses produced in this browser session (memory only, never saved), so the PDF report can
// include the ones the astrologer ticks. Keyed by client id ("quick" for standalone horary).
const store = new Map();
let seq = 0;

export function recordAnalysis(clientId, item) {
  const key = clientId == null ? "quick" : String(clientId);
  if (!store.has(key)) store.set(key, []);
  const list = store.get(key);
  const entry = { id: ++seq, at: new Date().toISOString(), ...item };
  list.push(entry);
  if (list.length > 30) list.shift();
  return entry;
}

/** Attach the model's worded answer to an analysis recorded earlier. */
export function attachAnswer(entry, answer) { if (entry) entry.answer = answer; }

export function sessionAnalyses(clientId) {
  return (store.get(clientId == null ? "quick" : String(clientId)) || []).slice();
}
