export class ApiError extends Error {
  constructor(message, status, detail, headers) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail || message;
    this.headers = headers || {};
  }
}

const VISITOR_KEY = 'scamdojo.visitor';
export function visitorId() {
  try {
    let id = localStorage.getItem(VISITOR_KEY);
    if (!id) {
      id = (crypto && crypto.randomUUID) ? crypto.randomUUID() : 'v-' + Math.random().toString(36).slice(2) + Date.now().toString(36);
      localStorage.setItem(VISITOR_KEY, id);
    }
    return id;
  } catch (e) {
    return 'v-' + Math.random().toString(36).slice(2) + Date.now().toString(36);
  }
}

export async function api(path, { method = 'GET', body, form, timeout = 20000 } = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeout);
  try {
    const opts = { method, signal: ctrl.signal, headers: {} };
    if (form) opts.body = form;
    else if (body !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    const text = await res.text();
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
    if (!res.ok) {
      const detail = (data && (data.detail || data.error)) || ('HTTP ' + res.status);
      const msg = typeof detail === 'string' ? detail : (detail.message || JSON.stringify(detail));
      throw new ApiError(msg, res.status, detail, Object.fromEntries(res.headers.entries()));
    }
    return data;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err.name === 'AbortError') throw new ApiError('The line is weak…', 0, 'weak_line', {});
    throw new ApiError('The game server is not reachable.', 0, err.message || 'network', {});
  } finally {
    clearTimeout(timer);
  }
}

export const health = () => api('/api/health');
export const scenarios = (lang) => api('/api/scenarios?lang=' + encodeURIComponent(lang));
export const startCall = (body) => api('/api/calls', { method: 'POST', body });
export const textTurn = (id, text) => api(`/api/calls/${id}/turns`, { method: 'POST', body: { text }, timeout: 6000 });
export const audioTurn = (id, blob, language) => {
  const f = new FormData();
  f.append('audio', blob, 'reply.webm');
  f.append('language_code', language);
  return api(`/api/calls/${id}/turns`, { method: 'POST', form: f, timeout: 6000 });
};
export const trapChoice = (id, choice) => api(`/api/calls/${id}/trap`, { method: 'POST', body: { choice } });
export const getHint = (id) => api(`/api/calls/${id}/hint`, { method: 'POST' });
export const endCall = (id, reason) => api(`/api/calls/${id}/end`, { method: 'POST', body: { reason } });
export const debrief = (id, body) => api(`/api/calls/${id}/debrief`, { method: 'POST', body, timeout: 45000 });
export const getCall = (id) => api(`/api/calls/${id}`);
export const pauseCall = (id) => api(`/api/calls/${id}/pause`, { method: 'POST' });
export const resumeCall = (id) => api(`/api/calls/${id}/resume`, { method: 'POST' });
export const deleteCall = (id) => api(`/api/calls/${id}`, { method: 'DELETE' });
export const logEvent = (event, call_id = '', scenario_id = '') => api('/api/events', { method: 'POST', body: { event, call_id, scenario_id } });
export const stt = (blob, language) => {
  const f = new FormData();
  f.append('audio', blob, 'ready.webm');
  f.append('language_code', language);
  return api('/api/stt', { method: 'POST', form: f, timeout: 45000 });
};

export function base64AudioUrl(b64) {
  if (!b64) return null;
  return 'data:audio/mp3;base64,' + b64;
}

export function deviceSpeak(text, lang, rate = 1) {
  try {
    if (!window.speechSynthesis || !text) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang || 'en-IN';
    u.rate = rate;
    window.speechSynthesis.speak(u);
  } catch (e) { /* caption remains */ }
}

export function stopSpeaking() {
  try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (e) {}
}
