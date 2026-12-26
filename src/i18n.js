import en from '../../content/en-IN.json';
import hi from '../../content/hi-IN.json';
import bn from '../../content/bn-IN.json';
import ta from '../../content/ta-IN.json';
import te from '../../content/te-IN.json';
import gu from '../../content/gu-IN.json';
import kn from '../../content/kn-IN.json';
import ml from '../../content/ml-IN.json';
import mr from '../../content/mr-IN.json';
import pa from '../../content/pa-IN.json';
import od from '../../content/od-IN.json';
import { SIGNS, SCENARIOS } from './data.js';

export const CONTENT = {
  'en-IN': en, 'hi-IN': hi, 'bn-IN': bn, 'ta-IN': ta, 'te-IN': te, 'gu-IN': gu,
  'kn-IN': kn, 'ml-IN': ml, 'mr-IN': mr, 'pa-IN': pa, 'od-IN': od,
};
export const LANG_CODES = Object.keys(CONTENT);
export const missing = new Set();

export function uiText(lang, key) {
  const c = CONTENT[lang];
  if (!c) { missing.add(lang + ':content'); return 'MISSING:' + lang + ':' + key; }
  const v = c.ui && c.ui[key];
  if (typeof v !== 'string' || !v.trim()) { missing.add(lang + ':ui.' + key); return 'MISSING:' + key; }
  return v;
}

export function signFor(lang, code) {
  const base = SIGNS[code] || {};
  const c = CONTENT[lang] && CONTENT[lang].signs && CONTENT[lang].signs[code];
  if (!c) { missing.add(lang + ':signs.' + code); return { ...base, name: 'MISSING:' + code, short: '', what: '', safe: '', ex: '' }; }
  return { ...base, ...c };
}

export function scenarioFor(lang, sid) {
  const base = SCENARIOS[sid];
  if (!base) return null;
  const c = CONTENT[lang] && CONTENT[lang].scenarios && CONTENT[lang].scenarios[sid];
  if (!c) { missing.add(lang + ':scenarios.' + sid); return base; }
  return {
    ...base,
    title: c.title, goal: c.goal,
    caller: { ...base.caller, name: c.caller.name, org: c.caller.org },
    identity: { ...base.identity, name: c.identity.name, ...(c.identity.bank != null ? { bank: c.identity.bank } : {}) },
    stages: base.stages.map((st, i) => ({ ...st, ...(c.stages[i] || {}) })),
    hold: c.hold || base.hold, steer: c.steer || base.steer,
    trap: base.trap && c.trap ? { ...base.trap, ...c.trap } : base.trap,
    alts: c.alts || base.alts,
    better: c.better, tip: c.tip, fallback: c.fallback,
  };
}
