import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  SIGNS, SIGN_ORDER, LANGS, SCENARIOS, SCAM_ORDER, ALL_ORDER, BELTS, BELT_COLORS,
} from './data.js';
import { uiText, signFor, scenarioFor, missing } from './i18n.js';
import { Pixel, BeltIcon } from './Pixel.jsx';
import {
  ApiError, api, health, scenarios as fetchScenarios, startCall, textTurn, audioTurn,
  trapChoice, getHint, endCall, debrief, getCall, pauseCall, resumeCall, stt,
  base64AudioUrl, deviceSpeak, stopSpeaking, visitorId, logEvent,
} from './api.js';

const EXTRA = {
  caller: ['Caller', 'कॉलर'],
  challenge_target: ['Beat {s} points', '{s} अंकों से आगे निकलिए'],
  change: ['CHANGE', 'बदलिए'],
  decline: ['DECLINE', 'कॉल काटिए'],
  debrief_title: ['QUICK DEBRIEF', 'तुरंत डीब्रीफ'],
  drill_hint: ['Press the mic and repeat it clearly.', 'माइक दबाइए और साफ़ दोहराइए।'],
  drill_say: ['SAY THE BETTER REPLY', 'बेहतर जवाब बोलिए'],
  drill_title: ['SAY IT BACK', 'दोहराइए'],
  elder_next: ['WHAT TO SAY NEXT TIME', 'अगली बार क्या कहें'],
  get_help: ['GET REAL HELP', 'असली मदद लीजिए'],
  help_mental: ['India’s free mental health line. You can talk to someone.', 'भारत की मुफ़्त मानसिक स्वास्थ्य हेल्पलाइन। किसी से बात कीजिए।'],
  help_sub: ['Official reporting routes. These work even if the game server is down.', 'सरकारी रिपोर्टिंग रास्ते। सर्वर बंद होने पर भी ये काम करते हैं।'],
  incoming_call: ['INCOMING CALL', 'इनकमिंग कॉल'],
  install_app: ['INSTALL APP', 'ऐप इंस्टॉल कीजिए'],
  mystery_genuine: ['NO, GENUINE', 'नहीं, असली'],
  mystery_q: ['WAS THAT A SCAM?', 'क्या वह स्कैम था?'],
  mystery_scam: ['YES, A SCAM', 'हाँ, स्कैम'],
  next_call: ['NEXT CALL', 'अगली कॉल'],
  part_hint: ['Hint penalty', 'हिंट का नुकसान'],
  passed: ['passed', 'पास'],
  practice_id: ['PRACTICE IDENTITY', 'प्रैक्टिस पहचान'],
  settings_about: ['About and privacy', 'ऐप और प्राइवेसी'],
  settings_captions: ['Captions on', 'कैप्शन चालू'],
  settings_delete: ['Delete my progress', 'मेरी प्रगति मिटाइए'],
  settings_elder: ['Elder mode', 'एल्डर मोड'],
  settings_lang: ['Language', 'भाषा'],
  settings_mode: ['Mode', 'मोड'],
  settings_motion: ['Reduce motion', 'एनिमेशन कम'],
  settings_sounds: ['Sounds', 'आवाज़ें'],
  settings_text: ['Large text', 'बड़ा टेक्स्ट'],
  settings_voice: ['Voice speed', 'आवाज़ की रफ़्तार'],
  settings_voice_d: ['Slower to faster', 'धीमी से तेज़'],
  share: ['SHARE', 'शेयर'],
  streak: ['Streak', 'स्ट्रीक'],
  retry: ['RETRY', 'फिर कोशिश'],
};

const STORE = 'scamdojo.proto.v1';
const DEFAULT_P = {
  consent: false, lang: 'en-IN', difficulty: 'easy', seen: false, belt: 'white',
  best: {}, passed: {}, streak: 0, lastPlayed: null, history: [],
  settings: { voice: 1, captions: true, sounds: true, textSize: 'normal', reduceMotion: false, elderMode: false },
};
function clone(o) { return JSON.parse(JSON.stringify(o)); }
function loadP() {
  try {
    const raw = localStorage.getItem(STORE);
    if (!raw) return clone(DEFAULT_P);
    const p = JSON.parse(raw);
    const out = { ...clone(DEFAULT_P), ...p };
    out.settings = { ...clone(DEFAULT_P.settings), ...(p.settings || {}) };
    out.best = p.best || {}; out.passed = p.passed || {}; out.history = p.history || [];
    return out;
  } catch (e) { return clone(DEFAULT_P); }
}
function saveP(p) { try { localStorage.setItem(STORE, JSON.stringify(p)); } catch (e) {} }
function S(k, lang) { return uiText(lang, k); }
function tr(v, lang) { return Array.isArray(v) ? (lang === 'hi-IN' ? (v[1] ?? v[0]) : v[0]) : v; }
function fmtTime(sec) { sec = Math.max(0, Math.floor(sec)); return String(Math.floor(sec / 60)).padStart(2, '0') + ':' + String(sec % 60).padStart(2, '0'); }
function passedAny(P, sid) { return Object.values(P.passed[sid] || {}).some(Boolean); }
function passedHard(P, sid) { return !!(P.passed[sid] && P.passed[sid].hard); }
function computeBelt(P) {
  const any = SCAM_ORDER.filter((sid) => passedAny(P, sid)).length;
  const hard = SCAM_ORDER.filter((sid) => passedHard(P, sid)).length;
  let i = 0;
  if (any >= 1) i = 1; if (any >= 3) i = 2; if (any >= 5) i = 3;
  if (hard >= 3) i = 4; if (hard >= 5 && passedAny(P, 'genuine_delivery')) i = 5;
  return BELTS[i];
}
function bestOf(P, sid) { const b = P.best[sid] || {}; const vals = Object.values(b); return vals.length ? Math.max(...vals) : 0; }
function parseChallenge() {
  try {
    let raw = (location.hash || '').replace(/^#/, '');
    if (!raw) raw = (location.search || '').replace(/^\?/, '');
    if (!raw) return null;
    const p = new URLSearchParams(raw);
    const c = p.get('c'); const d = p.get('d'); const s = parseInt(p.get('s'), 10);
    if (c && SCENARIOS[c] && ['easy', 'medium', 'hard'].includes(d) && !isNaN(s) && s >= 0 && s <= 100) return { sid: c, diff: d, score: s };
  } catch (e) {}
  return null;
}
function errorText(err, lang = 'en-IN') {
  if (err instanceof ApiError) {
    if (err.status === 402) return S('err_402', lang) || 'Live practice is paused because the service credits are used up.';
    if (err.status === 429) return S('err_429', lang) || 'The dojo is busy. Please wait a moment and try again.';
    if (err.status === 503) return S('err_503', lang) || 'Live practice is temporarily unavailable. Try again or use the backup call.';
    if (err.detail === 'weak_line' || err.status === 0) return S('line_weak', lang) || 'The line is weak…';
    return err.message || S('unknown', lang) || 'Something went wrong.';
  }
  return err?.message || S('unknown', lang) || 'Something went wrong.';
}

/* ------------------------------------------------------------------ */
/* shared components                                                   */
/* ------------------------------------------------------------------ */
function ModeBadge({ mode, lang }) {
  return <span className={'chip ' + (mode === 'live' ? 'g' : 'ghost') + ' mode-chip'}>{S(mode === 'live' ? 'mode_live' : 'mode_offline', lang)}</span>;
}
function TopBar({ title, onBack, right }) {
  return <div className="topbar"><button className="back" onClick={onBack} aria-label="back">←</button><div className="ttl">{title}</div>{right}</div>;
}
function BottomNav({ active, onGo, onHelp, lang }) {
  const items = [['home', 'home', 'home'], ['learn', 'learn', 'book'], ['help', 'help', 'help'], ['settings', 'settings', 'gear']];
  return <nav className="bottom-nav">{items.map(([id, key, ic]) => (
    <button key={id} className={active === id ? 'active' : ''} onClick={() => id === 'help' ? onHelp() : onGo(id)} aria-label={S(key, lang)}>
      <Pixel name={ic} size={3} pal={{ X: active === id ? '#ffe600' : '#6f6f95' }} /><span>{S(key, lang)}</span>
    </button>
  ))}</nav>;
}
function IdentityRows({ sc, lang }) {
  const id = sc.identity || {}; const rows = [];
  rows.push([S('f_name', lang), tr(id.name, lang)]);
  if (id.bank) rows.push([S('f_bank', lang), tr(id.bank, lang)]);
  if (id.otp) rows.push([S('f_otp', lang), id.otp]);
  if (id.account) rows.push([S('f_account', lang), id.account]);
  if (id.parcel) rows.push([S('f_parcel', lang), id.parcel]);
  if (id.winner) rows.push([S('f_winner', lang), id.winner]);
  if (id.bill) rows.push([S('f_bill', lang), id.bill]);
  if (id.inv) rows.push([S('f_inv', lang), id.inv]);
  return rows.map(([a, b]) => <div className="id-row" key={a}><b>{a}</b><span>{b}</span></div>);
}
function ScenarioCard({ id, first, P, lang, onBrief, serverTitle }) {
  const sc = scenarioFor(lang, id); if (!sc) return null;
  const best = bestOf(P, id); const passed = passedAny(P, id);
  return <button className={'scenario-card' + (first ? ' highlight' : '')} style={{ '--accent': sc.color }} onClick={() => onBrief(id)} aria-label={sc.title}>
    <span className="sc-icon"><Pixel name={sc.icon} size={4} /></span>
    <span className="sc-main"><span className="sc-level">LEVEL {sc.level} · {sc.priority}</span><span className="sc-title">{serverTitle || sc.title}</span><span className="sc-caller">{sc.caller.name} · {sc.caller.org}</span></span>
    <span className="sc-side">{best ? <span className={'sc-best ' + (passed ? 'ok' : '')}>{S('best', lang)} {best}</span> : <span className="sc-best none">{S('not_played', lang)}</span>}<span className="sc-go">»</span></span>
  </button>;
}
function TrapCard({ trap, sc, lang, onChoice, onHangUp, onStop }) {
  if (!trap) return null;
  const icon = trap.type === 'otp' ? 'key' : (trap.type === 'app' ? 'phone' : 'coin');
  const give = trap.type === 'otp' ? S('give_it', lang) : (trap.type === 'app' ? S('install_it', lang) : S('pay_it', lang));
  return <div className="trap-wrap" role="dialog" aria-modal="true" aria-label={S('trap', lang)}>
    <div className="trap-card">
      <div className="trap-ribbon">{S('trap', lang)}</div>
      <div className="trap-ico"><Pixel name={icon} size={5} pal={{ X: '#ff2d95' }} /></div>
      <h3>{trap.title}</h3><p className="trap-quote">“{trap.quote}”</p>
      <button className="pxbtn pink" onClick={() => onChoice('give')}>{give}</button>
      <button className="pxbtn green" onClick={() => onChoice('refuse')}>{S('refuse', lang)}</button>
      <button className="pxbtn dark" onClick={() => onChoice('talk')}>{S('keep_talking', lang)}</button>
      <div className="divider" style={{ margin: '2px 0' }} />
      <button className="pxbtn red small" onClick={onHangUp}>{S('hang_up', lang)}</button>
      <button className="stop-link" onClick={onStop}>{S('stop_practice', lang)}</button>
      <p className="trap-warn">{S('trap_warn', lang)}</p>
    </div>
  </div>;
}
function PracticeBox({ lang, onContinue, onStop }) {
  return <div className="trap-wrap practice-wrap" role="dialog" aria-modal="true" aria-label={S('practice_only_title', lang)}>
    <div className="trap-card practice-card">
      <div className="trap-ribbon" style={{ background: 'var(--cyan)', color: '#000' }}>{S('practice_only_title', lang)}</div>
      <div className="trap-ico"><Pixel name="check" size={5} pal={{ X: '#2de2e6' }} /></div>
      <h3 style={{ color: 'var(--cyan)' }}>{S('practice_only_title', lang)}</h3>
      <p className="trap-quote">{S('practice_only_body', lang)}</p>
      <button className="pxbtn cyan" onClick={onContinue}>{S('practice_continue', lang)}</button>
      <button className="pxbtn red" onClick={onStop}>{S('practice_stop', lang)}</button>
    </div>
  </div>;
}
function ErrorOverlay({ error, lang, onRetry, onStop, onHelp }) {
  const [backup, setBackup] = useState(false);
  const [backupText, setBackupText] = useState('');
  if (!error) return null;
  const canRetry = !error.status || error.status === 429 || error.status === 503;
  const canBackup = error.status === 402 || error.status === 503;
  const playBackup = () => {
    setBackup(true);
    if (!backupText) fetch(`/demo-backup-${lang}.txt`).then((r) => r.text()).then(setBackupText).catch(() => {});
  };
  return <div className="trap-wrap" role="alertdialog" aria-modal="true" aria-live="assertive" aria-label={S('unknown', lang)}>
    <div className="trap-card" style={{ borderColor: 'var(--red)' }}>
      <div className="trap-ribbon" style={{ background: 'var(--red)' }}>LINE PROBLEM</div>
      <div className="trap-ico"><Pixel name="warn" size={5} pal={{ X: '#ff3355' }} /></div>
      <h3>{error.message}</h3>
      {canBackup && <button className="pxbtn cyan" onClick={playBackup}>{S('mode_offline_short', lang)}</button>}
      {backup && <div className="card cyan" aria-live="polite">
        <div className="label c">{S('mode_offline_short', lang)}</div>
        <p style={{ margin: '6px 0' }}>Demo backup call — scripted practice, not a live AI call.</p>
        <audio controls autoPlay preload="metadata" src={`/demo-backup-${lang}.wav`} style={{ width: '100%' }}>
          <track kind="captions" src={`/demo-backup-${lang}.vtt`} default />
        </audio>
        {backupText && <pre style={{ whiteSpace: 'pre-wrap', fontSize: 14, margin: '8px 0 0' }}>{backupText}</pre>}
      </div>}
      {canRetry && <button className="pxbtn cyan" onClick={onRetry}>{S('retry', lang) || 'RETRY'}</button>}
      <button className="pxbtn red" onClick={onStop}>{S('stop_practice', lang)}</button>
      <button className="pxbtn dark" onClick={onHelp}>{S('help_title', lang)}</button>
    </div>
  </div>;
}

/* ------------------------------------------------------------------ */
/* audio helpers                                                       */
/* ------------------------------------------------------------------ */
function useRingtone(active, enabled = true) {
  useEffect(() => {
    if (!active || !enabled) return undefined;
    let ctx; let timer;
    try {
      try { (window.__scamDojoSoundLog = window.__scamDojoSoundLog || []).push('ringtone'); } catch (e) {}
      const AC = window.AudioContext || window.webkitAudioContext;
      ctx = new AC();
      const beep = () => {
        try {
          const o = ctx.createOscillator(); const g = ctx.createGain();
          o.type = 'square'; o.frequency.value = 880; g.gain.value = 0.035;
          o.connect(g); g.connect(ctx.destination); o.start(); o.stop(ctx.currentTime + 0.18);
          setTimeout(() => { try { const o2 = ctx.createOscillator(); const g2 = ctx.createGain(); o2.type = 'square'; o2.frequency.value = 660; g2.gain.value = 0.035; o2.connect(g2); g2.connect(ctx.destination); o2.start(); o2.stop(ctx.currentTime + 0.18); } catch (e) {} }, 240);
        } catch (e) {}
      };
      beep(); timer = setInterval(beep, 1800);
    } catch (e) {}
    return () => { if (timer) clearInterval(timer); try { ctx && ctx.close(); } catch (e) {} };
  }, [active, enabled]);
}

function playCue(kind, enabled) {
  if (!enabled) return;
  try {
    try { (window.__scamDojoSoundLog = window.__scamDojoSoundLog || []).push(kind); } catch (e) {}
    const AC = window.AudioContext || window.webkitAudioContext;
    const ctx = new AC();
    const t0 = ctx.currentTime;
    const notes = kind === 'connect' ? [[660, 0], [880, 0.12]] : kind === 'end' ? [[660, 0], [440, 0.14]] : [[523, 0], [659, 0.12], [784, 0.24]];
    notes.forEach(([freq, at]) => {
      const o = ctx.createOscillator(); const g = ctx.createGain();
      o.type = 'square'; o.frequency.value = freq; g.gain.value = 0.035;
      o.connect(g); g.connect(ctx.destination); o.start(t0 + at); o.stop(t0 + at + 0.11);
    });
    setTimeout(() => { try { ctx.close(); } catch (e) {} }, 900);
  } catch (e) {}
}

function useRecorder({ onBlob, maxSeconds = 30 }) {
  const [recording, setRecording] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(maxSeconds);
  const [error, setError] = useState(null);
  const recRef = useRef(null); const streamRef = useRef(null); const chunksRef = useRef([]);
  const timerRef = useRef(null); const tickRef = useRef(null); const vadRef = useRef(null); const audioCtxRef = useRef(null);
  const stop = useCallback(() => {
    if (timerRef.current) { clearTimeout(timerRef.current); timerRef.current = null; }
    if (tickRef.current) { clearInterval(tickRef.current); tickRef.current = null; }
    if (vadRef.current) { clearInterval(vadRef.current); vadRef.current = null; }
    try { audioCtxRef.current && audioCtxRef.current.close(); } catch (e) {}
    audioCtxRef.current = null;
    setRecording(false);
    try { if (recRef.current && recRef.current.state === 'recording') recRef.current.stop(); } catch (e) {}
    try { streamRef.current && streamRef.current.getTracks().forEach((t) => t.stop()); } catch (e) {}
  }, []);
  const start = useCallback(async () => {
    setError(null);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('Voice input is not available in this browser. Type instead.'); return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream; chunksRef.current = [];
      const rec = new MediaRecorder(stream); recRef.current = rec;
      rec.ondataavailable = (e) => { if (e.data && e.data.size) chunksRef.current.push(e.data); };
      rec.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: rec.mimeType || 'audio/webm' });
        chunksRef.current = [];
        if (blob.size && onBlob) onBlob(blob);
      };
      rec.start(); setRecording(true); setSecondsLeft(maxSeconds);
      tickRef.current = setInterval(() => setSecondsLeft((s) => Math.max(0, s - 1)), 1000);
      timerRef.current = setTimeout(() => stop(), maxSeconds * 1000);
      // Hands-free VAD: finish recording after speech stops. Push-to-talk still works because stop() is idempotent.
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        const ctx = new AC(); audioCtxRef.current = ctx;
        const src = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser(); analyser.fftSize = 512; src.connect(analyser);
        const data = new Uint8Array(analyser.fftSize);
        let heardSpeech = false; let lastVoice = 0;
        vadRef.current = setInterval(() => {
          try {
            analyser.getByteTimeDomainData(data);
            let sum = 0;
            for (let i = 0; i < data.length; i++) { const v = (data[i] - 128) / 128; sum += v * v; }
            const rms = Math.sqrt(sum / data.length);
            const now = Date.now();
            if (rms > 0.02) { heardSpeech = true; lastVoice = now; }
            if (heardSpeech && now - lastVoice > 900) stop();
          } catch (e) {}
        }, 100);
      } catch (e) { /* Web Audio unavailable: push-to-talk and 30s cap still work */ }
    } catch (e) {
      setError('Microphone is blocked. Type your reply instead.');
      setRecording(false);
    }
  }, [maxSeconds, onBlob, stop]);
  useEffect(() => () => stop(), [stop]);
  return { recording, secondsLeft, error, start, stop };
}

/* ------------------------------------------------------------------ */
/* App                                                                 */
/* ------------------------------------------------------------------ */
export default function App() {
  const [P, setP] = useState(loadP);
  const [screen, setScreen] = useState('splash');
  const [lang, setLang] = useState(P.lang || 'en-IN');
  const [pendingLang, setPendingLang] = useState(P.lang || 'en-IN');
  const [langReturn, setLangReturn] = useState('mic');
  const [mode, setMode] = useState('offline');
  const [liveVerified, setLiveVerified] = useState(false);
  const [serverDown, setServerDown] = useState(false);
  const [loading, setLoading] = useState(true);
  const [reconnecting, setReconnecting] = useState(false);
  const [error, setError] = useState(null);
  const [toast, setToast] = useState('');
  const [scenarioList, setScenarioList] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [mystery, setMystery] = useState(false);
  const [challenge, setChallenge] = useState(parseChallenge);
  const [declined, setDeclined] = useState(false);
  const [call, setCall] = useState(null);
  const [report, setReport] = useState(null);
  const [debriefState, setDebriefState] = useState({ ticks: [], next: null, verdict: null, phase: 'ask' });
  const [elapsed, setElapsed] = useState(0);
  const [speaking, setSpeaking] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [paused, setPaused] = useState(false);
  const [typing, setTyping] = useState(false);
  const [typed, setTyped] = useState('');
  const [hint, setHint] = useState(null);
  const [idOpen, setIdOpen] = useState(false);
  const [practiceBox, setPracticeBox] = useState(false);
  const [micText, setMicText] = useState('');
  const [micTyping, setMicTyping] = useState(false);
  const [micError, setMicError] = useState(null);
  const [drillState, setDrillState] = useState({ heard: '', ok: null, error: null });
  const [drillTyping, setDrillTyping] = useState('');
  const [installPrompt, setInstallPrompt] = useState(null);
  const [stopReason, setStopReason] = useState(null);
  const [helloCount, setHelloCount] = useState(0);

  const callRef = useRef(null); const timerRef = useRef(null); const silenceRef = useRef(null);
  const audioRef = useRef(null); const helloRef = useRef(0); const pausedRef = useRef(false); const weakRetryRef = useRef(false);
  useEffect(() => { callRef.current = call; }, [call]);
  useEffect(() => { pausedRef.current = paused; }, [paused]);
  useEffect(() => { saveP(P); }, [P]);

  const t = useCallback((k) => S(k, lang), [lang]);
  const trr = useCallback((v) => tr(v, lang), [lang]);

  const toastMsg = useCallback((msg) => { setToast(msg); setTimeout(() => setToast(''), 2800); }, []);
  const soundOn = !!(P.settings.sounds && !P.settings.reduceMotion);
  useRingtone(screen === 'incoming' && soundOn, soundOn);
  const prevBeltRef = useRef(P.belt);
  const reportSpokenRef = useRef('');
  useEffect(() => {
    if (prevBeltRef.current !== P.belt) {
      playCue('belt', soundOn);
      prevBeltRef.current = P.belt;
    }
  }, [P.belt, soundOn]);

  useEffect(() => {
    if (screen === 'report' && report) {
      const key = callRef.current?.id || 'report';
      if (reportSpokenRef.current !== key) {
        reportSpokenRef.current = key;
        if (!P.settings.reduceMotion) deviceSpeak(`${report.headline}. ${report.tip}`, lang, P.settings.voice || 1);
      }
    }
  }, [screen, report, lang, P.settings.reduceMotion, P.settings.voice]);

  /* body classes: theme, elder, text size, reduce motion */
  useEffect(() => {
    const b = document.body;
    b.classList.toggle('lang-hi', lang === 'hi-IN');
    b.classList.toggle('text-large', P.settings.textSize === 'large');
    b.classList.toggle('reduce-motion', !!P.settings.reduceMotion);
    b.classList.toggle('elder', !!P.settings.elderMode);
  }, [lang, P.settings]);

  /* PWA install prompt + service worker */
  useEffect(() => {
    const onPrompt = (e) => { e.preventDefault(); setInstallPrompt(e); };
    window.addEventListener('beforeinstallprompt', onPrompt);
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
    return () => window.removeEventListener('beforeinstallprompt', onPrompt);
  }, []);

  /* initial health + scenarios */
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const h = await health(); if (!alive) return;
        setMode(h.mode === 'live' ? 'live' : 'offline'); setLiveVerified(!!h.live_verified); setServerDown(false);
      } catch (e) { if (!alive) return; setMode('offline'); setServerDown(true); }
      try {
        const s = await fetchScenarios(lang); if (!alive) return; setScenarioList(s.scenarios || []);
      } catch (e) { if (!alive) return; }
      if (alive) setLoading(false);
    })();
    return () => { alive = false; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (loading) return;
    fetchScenarios(lang).then((s) => setScenarioList(s.scenarios || [])).catch(() => {});
  }, [lang, loading]);

  const scenarioTitles = useMemo(() => Object.fromEntries(scenarioList.map((s) => [s.id, s.title])), [scenarioList]);
  const currentSc = call ? scenarioFor(lang, call.scenarioId) : (selectedId && selectedId !== 'mystery' ? scenarioFor(lang, selectedId) : null);

  /* call timer */
  useEffect(() => {
    if (screen !== 'call' || !call || call.status !== 'active') return undefined;
    timerRef.current = setInterval(() => setElapsed((e) => e + 1), 1000);
    return () => { if (timerRef.current) clearInterval(timerRef.current); };
  }, [screen, call?.status]); // eslint-disable-line react-hooks/exhaustive-deps

  /* pause when the tab goes to the background; resume on return */
  useEffect(() => {
    const onVis = () => {
      const c = callRef.current;
      if (!c || c.status !== 'active') return;
      if (document.hidden) {
        setPaused(true); pauseCall(c.id).catch(() => {});
      } else if (pausedRef.current) {
        resumeCall(c.id).then(() => setPaused(false)).catch(() => {});
      }
    };
    document.addEventListener('visibilitychange', onVis);
    const onOffline = () => { if (callRef.current?.status === 'active') setReconnecting(true); };
    const onOnline = () => { if (callRef.current?.status === 'active') retryResume(); };
    window.addEventListener('offline', onOffline); window.addEventListener('online', onOnline);
    return () => { document.removeEventListener('visibilitychange', onVis); window.removeEventListener('offline', onOffline); window.removeEventListener('online', onOnline); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const stopAudio = useCallback(() => { try { if (audioRef.current) { audioRef.current.pause(); audioRef.current = null; } } catch (e) {} stopSpeaking(); setSpeaking(false); }, []);
  const clearSilence = useCallback(() => { if (silenceRef.current) { clearTimeout(silenceRef.current); silenceRef.current = null; } }, []);

  const finishToDebrief = useCallback((c) => {
    clearSilence(); stopAudio(); playCue('end', soundOn);
    setCall(c); setScreen('debrief'); setDebriefState({ ticks: [], next: null, verdict: null, phase: c.mystery ? 'ask' : 'rest' });
  }, [clearSilence, stopAudio, soundOn]);

  const finishToStop = useCallback((c, reason) => {
    clearSilence(); stopAudio(); playCue('end', soundOn); setCall(c); setStopReason(reason || c?.stopReason || 'player_stop'); setScreen('stop');
  }, [clearSilence, stopAudio, soundOn]);

  const scheduleSilence = useCallback(() => {
    clearSilence();
    const c = callRef.current;
    if (!c || c.status !== 'active' || c.trapCard || practiceBox) return;
    silenceRef.current = setTimeout(async () => {
      const cur = callRef.current; if (!cur || cur.status !== 'active') return;
      if (helloRef.current === 0) {
        helloRef.current = 1; setHelloCount(1);
        const hello = 'Hello?';
        setCall((prev) => ({ ...prev, turns: [...prev.turns, { who: 'caller', text: hello }] }));
        deviceSpeak(hello, cur.language, 1); scheduleSilence();
      } else {
        try { const res = await endCall(cur.id, 'turn_limit'); const ended = { ...cur, status: 'ended', endReason: res.end_reason || 'turn_limit' }; finishToDebrief(ended); } catch (e) { handleError(e); }
      }
    }, 8000);
  }, [clearSilence, finishToDebrief]); // eslint-disable-line react-hooks/exhaustive-deps

  const playCaller = useCallback((text, audioB64, captionOnly) => {
    stopAudio();
    if (!text) return;
    setSpeaking(true);
    if (audioB64) {
      try {
        const a = new Audio(base64AudioUrl(audioB64)); audioRef.current = a;
        a.onended = () => { setSpeaking(false); scheduleSilence(); };
        a.onerror = () => { setSpeaking(false); deviceSpeak(text, callRef.current?.language || lang, P.settings.voice || 1); scheduleSilence(); };
        a.play().catch(() => { setSpeaking(false); deviceSpeak(text, callRef.current?.language || lang, P.settings.voice || 1); scheduleSilence(); });
        return;
      } catch (e) {}
    }
    deviceSpeak(text, callRef.current?.language || lang, P.settings.voice || 1);
    setSpeaking(false);
    scheduleSilence();
  }, [P.settings.voice, lang, scheduleSilence, stopAudio]);

  const handleError = useCallback((err) => {
    const status = err?.status || 0;
    if (status === 0) { setReconnecting(true); setError({ message: errorText(err, lang), status: 0, network: true }); }
    else setError({ message: errorText(err, lang), status, code: err.headers?.['x-scam-dojo-error'] });
  }, [lang]);

  const retryResume = useCallback(async () => {
    const c = callRef.current; if (!c?.id) return;
    try {
      const data = await getCall(c.id);
      setCall((prev) => ({ ...prev, ...data, scenarioId: data.scenario_id || prev.scenarioId, turns: data.turns || prev.turns, trapCard: data.trap_card || null }));
      setReconnecting(false); setError(null); setPaused(!!data.paused);
      toastMsg('Reconnected');
    } catch (e) {
      if (e.status === 404) { setReconnecting(false); setError({ message: S('unknown', lang), status: 404 }); }
      else setError({ message: errorText(e, lang), status: e.status || 0 });
    }
  }, [toastMsg]);

  const applyTurnResponse = useCallback((res, playerText) => {
    setThinking(false);
    const prev = callRef.current; if (!prev) return;
    const playerTurn = res.transcript || playerText || '';
    const nextTurns = [...prev.turns, { who: 'player', text: playerTurn }];
    if (res.caller?.text) nextTurns.push({ who: 'caller', text: res.caller.text });
    const next = {
      ...prev, turns: nextTurns, stage: res.stage ?? prev.stage, pressure: res.pressure ?? prev.pressure,
      turnCount: res.turn_count ?? prev.turnCount, hintsUsed: res.hints_used ?? prev.hintsUsed,
      signsHeard: res.signs_heard || prev.signsHeard, trapCard: res.trap_card || null,
      status: res.end_reason ? 'ended' : (res.status || prev.status), endReason: res.end_reason || null,
      stopReason: res.stop_reason || prev.stopReason, scored: res.scored ?? prev.scored,
      language: res.language || prev.language, hinglish: res.hinglish ?? prev.hinglish,
      callerIdentity: res.caller_identity || prev.callerIdentity,
    };
    if (res.masked) toastMsg(t('masked'));
    if (res.action === 'practice') { setCall(next); setPracticeBox(true); return; }
    if (res.action === 'trap_required') { setCall(next); return; }
    if (res.end_reason) {
      if (res.end_reason === 'stopped' || res.end_reason === 'technical') { finishToStop(next, res.stop_reason || res.end_reason); }
      else finishToDebrief(next);
      return;
    }
    setCall(next);
    if (res.caller?.text) playCaller(res.caller.text, res.caller.audio, res.caller.caption_only);
    else scheduleSilence();
  }, [finishToDebrief, finishToStop, playCaller, scheduleSilence]);

  const sendText = useCallback(async (raw) => {
    const text = String(raw || '').trim(); const c = callRef.current;
    if (!c || c.status !== 'active' || thinking) return;
    if (!text) { toastMsg(t('didnt_catch')); return; }
    clearSilence(); setThinking(true); setTyping(false); setTyped(''); setError(null);
    try { const res = await textTurn(c.id, text); weakRetryRef.current = false; applyTurnResponse(res, text); }
    catch (e) {
      if (e?.detail === 'weak_line' && !weakRetryRef.current) {
        weakRetryRef.current = true;
        try { const res = await textTurn(c.id, text); weakRetryRef.current = false; applyTurnResponse(res, text); return; }
        catch (e2) { e = e2; }
      }
      setThinking(false); handleError(e);
    }
  }, [applyTurnResponse, clearSilence, handleError, thinking, t, toastMsg]);

  const sendAudio = useCallback(async (blob) => {
    const c = callRef.current; if (!c || c.status !== 'active' || thinking) return;
    clearSilence(); setThinking(true); setError(null);
    try { const res = await audioTurn(c.id, blob, c.language || lang); weakRetryRef.current = false; applyTurnResponse(res, ''); }
    catch (e) {
      if (e?.detail === 'weak_line' && !weakRetryRef.current) {
        weakRetryRef.current = true;
        try { const res = await audioTurn(c.id, blob, c.language || lang); weakRetryRef.current = false; applyTurnResponse(res, ''); return; }
        catch (e2) { e = e2; }
      }
      setThinking(false); handleError(e);
    }
  }, [applyTurnResponse, clearSilence, handleError, lang, thinking]);

  const callRec = useRecorder({ onBlob: sendAudio, maxSeconds: 30 });
  const micRec = useRecorder({ onBlob: async (blob) => {
    try { const res = await stt(blob, pendingLang); setMicText(res.transcript || ''); setMicError(null); }
    catch (e) { setMicError(errorText(e)); setMicTyping(true); }
  }, maxSeconds: 15 });
  const checkRefusal = (text) => {
    const t = String(text || '').toLowerCase();
    const no = /(?:\bno\b|\bnever\b|won'?t|will not|not share|not pay|don'?t|do not|नहीं|मत|कभी नहीं)/.test(t);
    const act = /(otp|pin|cvv|password|pay|transfer|install|download|share|bank|account|card|ओटीपी|पासवर्ड|पैसे|भेज|बता|इंस्टॉल|शेयर)/.test(t);
    return no && act;
  };
  const drillRec = useRecorder({ onBlob: async (blob) => {
    try { const res = await stt(blob, lang); setDrillState({ heard: res.transcript || '', ok: checkRefusal(res.transcript), error: null }); }
    catch (e) { setDrillState({ heard: '', ok: false, error: errorText(e, lang) }); }
  }, maxSeconds: 30 });

  const startNewCall = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const data = await startCall({ scenario_id: selectedId, language: lang, difficulty: P.difficulty, mystery, visitor_id: visitorId() });
      const initial = {
        id: data.call_id, scenarioId: data.scenario?.id || selectedId, language: data.language, difficulty: data.difficulty,
        mystery: data.mystery, stage: 0, pressure: 1, turnCount: 0, hintsUsed: 0, signsHeard: [],
        turns: [{ who: 'caller', text: data.opening.text }], trapCard: data.trap_card || null,
        status: 'active', endReason: null, stopReason: null, scored: true,
        callerIdentity: data.caller_identity || null,
      };
      helloRef.current = 0; setHelloCount(0); setElapsed(0); setHint(null); setPracticeBox(false); setPaused(false); setReconnecting(false);
      setCall(initial); setScreen('call'); playCue('connect', soundOn);
      playCaller(data.opening.text, data.opening.audio, data.opening.caption_only);
    } catch (e) { handleError(e); }
    finally { setLoading(false); }
  }, [P.difficulty, handleError, lang, mystery, playCaller, selectedId, soundOn]);

  const hangUp = useCallback(async () => {
    const c = callRef.current; if (!c) return;
    clearSilence(); stopAudio();
    try {
      const res = await endCall(c.id, 'hang_up');
      const next = { ...c, status: 'ended', endReason: res.end_reason || 'hung_up' };
      finishToDebrief(next);
    } catch (e) { handleError(e); }
  }, [clearSilence, finishToDebrief, handleError, stopAudio]);

  const stopPractice = useCallback(async () => {
    const c = callRef.current; if (!c) { setScreen('stop'); return; }
    clearSilence(); stopAudio();
    try { const res = await endCall(c.id, 'stop'); finishToStop({ ...c, status: 'ended', endReason: res.end_reason || 'stopped' }, 'player_stop'); }
    catch (e) { handleError(e); }
  }, [clearSilence, finishToStop, handleError, stopAudio]);

  const onTrap = useCallback(async (choice) => {
    const c = callRef.current; if (!c) return;
    clearSilence(); setThinking(true); setError(null);
    try {
      const res = await trapChoice(c.id, choice);
      setThinking(false);
      const prev = c;
      const trap = currentSc?.trap;
      const line = choice === 'give' ? tr(trap?.giveLine, prev.language) : (choice === 'refuse' ? tr(trap?.refuseLine, prev.language) : null);
      const turns = line ? [...prev.turns, { who: 'player', text: line }] : prev.turns;
      if (res.action === 'ended' || res.end_reason) {
        const next = { ...prev, turns, trapCard: null, status: 'ended', endReason: res.end_reason || 'gave_in' };
        if (res.end_reason === 'stopped' || res.end_reason === 'technical') finishToStop(next, res.stop_reason || res.end_reason);
        else finishToDebrief(next);
        return;
      }
      if (res.action === 'talk') { setCall({ ...prev, trapCard: null }); scheduleSilence(); return; }
      const nextTurns = [...turns, ...(res.caller?.text ? [{ who: 'caller', text: res.caller.text }] : [])];
      const next = { ...prev, turns: nextTurns, trapCard: res.trap_card || null, stage: res.stage ?? prev.stage, pressure: res.pressure ?? prev.pressure, turnCount: res.turn_count ?? prev.turnCount, hintsUsed: res.hints_used ?? prev.hintsUsed, signsHeard: res.signs_heard || prev.signsHeard, status: res.end_reason ? 'ended' : 'active', endReason: res.end_reason || null };
      setCall(next);
      if (res.end_reason) { if (res.end_reason === 'turn_limit') finishToDebrief(next); else finishToDebrief(next); }
      else if (res.caller?.text) playCaller(res.caller.text, res.caller.audio, res.caller.caption_only);
      else scheduleSilence();
    } catch (e) { setThinking(false); handleError(e); }
  }, [clearSilence, currentSc, finishToDebrief, finishToStop, handleError, playCaller, scheduleSilence]);

  const askHint = useCallback(async () => {
    const c = callRef.current; if (!c) return;
    try { const res = await getHint(c.id); setHint(res); }
    catch (e) { if (e.status === 409) toastMsg(t('no_hints')); else handleError(e); }
  }, [handleError, t, toastMsg]);

  const submitDebrief = useCallback(async () => {
    const c = callRef.current; if (!c) return;
    const verdict = c.mystery ? debriefState.verdict : null;
    if (c.mystery && !verdict) return;
    setThinking(true); setError(null);
    try {
      const r = await debrief(c.id, { ticks: debriefState.ticks, next: debriefState.next, verdict });
      setReport(r); setThinking(false);
      setP((prev) => {
        const next = clone(prev); next.seen = true;
        if (r.qualified) {
          next.passed[r.scenario_id] = { ...(next.passed[r.scenario_id] || {}), [r.difficulty]: true };
          next.belt = computeBelt(next);
        }
        next.best[r.scenario_id] = { ...(next.best[r.scenario_id] || {}), [r.difficulty]: Math.max(next.best[r.scenario_id]?.[r.difficulty] || 0, r.score || 0) };
        next.history = [...(next.history || []), { sid: r.scenario_id, score: r.score, date: new Date().toISOString() }].slice(-20);
        return next;
      });
      setScreen('report');
    } catch (e) { setThinking(false); handleError(e); }
  }, [debriefState, handleError]);

  const replay = useCallback(() => {
    const c = callRef.current; if (!c) return;
    logEvent('replay', c.id, c.scenarioId).catch(() => {});
    setSelectedId(c.scenarioId); setMystery(!!c.mystery); setScreen('briefing');
  }, []);
  const nextCall = useCallback(() => { setScreen('home'); setCall(null); setReport(null); }, []);
  const goHelp = useCallback(() => { clearSilence(); stopAudio(); const c = callRef.current; logEvent('help_opened', c?.id || '', c?.scenarioId || '').catch(() => {}); setScreen('help'); }, [clearSilence, stopAudio]);
  const challengeLink = useCallback(() => {
    const r = report; if (!r) return;
    const url = `${location.origin}/#c=${encodeURIComponent(r.scenario_id)}&d=${encodeURIComponent(r.difficulty)}&s=${encodeURIComponent(r.score)}`;
    try { navigator.clipboard?.writeText(url); } catch (e) {}
    setChallenge({ sid: r.scenario_id, diff: r.difficulty, score: r.score }); toastMsg('Challenge link copied');
  }, [report, toastMsg]);
  const shareCard = useCallback(() => {
    try {
      const r = report; const c = document.createElement('canvas'); c.width = 1080; c.height = 1080;
      const x = c.getContext('2d'); x.fillStyle = '#06060c'; x.fillRect(0, 0, 1080, 1080);
      x.strokeStyle = '#ffe600'; x.lineWidth = 18; x.strokeRect(42, 42, 996, 996);
      x.fillStyle = '#ffe600'; x.font = 'bold 92px monospace'; x.textAlign = 'center'; x.fillText('SCAM DOJO', 540, 210);
      x.fillStyle = '#f5f5ff'; x.font = 'bold 58px sans-serif'; x.fillText(scenarioFor(lang, r.scenario_id)?.title, 540, 340);
      x.fillStyle = '#ff2d95'; x.font = 'bold 190px monospace'; x.fillText(String(r.score), 540, 600);
      x.fillStyle = '#2de2e6'; x.font = 'bold 46px monospace'; x.fillText('BELT: ' + (P.belt || 'white').toUpperCase(), 540, 760);
      x.fillStyle = '#f5f5ff'; x.font = 'bold 50px sans-serif'; x.fillText('Can you beat it?', 540, 900);
      const a = document.createElement('a'); a.href = c.toDataURL('image/png'); a.download = 'scam-dojo-card.png'; a.click();
    } catch (e) { toastMsg('Could not create the card'); }
  }, [P.belt, lang, report, toastMsg]);

  const installApp = useCallback(async () => {
    if (!installPrompt) { toastMsg('Use your browser menu to install this app.'); return; }
    try { installPrompt.prompt(); await installPrompt.userChoice; } catch (e) {}
    setInstallPrompt(null);
  }, [installPrompt, toastMsg]);

  const greetAudioRef = useRef(null);
  const selectLang = useCallback((code) => {
    setPendingLang(code);
    const l = LANGS.find((x) => x.code === code);
    try {
      if (greetAudioRef.current) { greetAudioRef.current.pause(); greetAudioRef.current = null; }
      const a = new Audio(`/audio/greet/${code}.mp3`);
      greetAudioRef.current = a;
      a.play().catch(() => { if (l) deviceSpeak(l.greet, code, 1); });
    } catch (e) { if (l) deviceSpeak(l.greet, code, 1); }
  }, []);
  const confirmLang = useCallback(() => {
    try { if (greetAudioRef.current) greetAudioRef.current.pause(); } catch (e) {}
    setLang(pendingLang); setP((prev) => ({ ...prev, lang: pendingLang }));
    if (langReturn === 'settings') setScreen('settings'); else setScreen('mic');
  }, [langReturn, pendingLang]);

  const onSplash = useCallback(() => {
    if (P.consent) setScreen('home'); else setScreen('consent');
  }, [P.consent]);
  const consentContinue = useCallback(() => {
    setP((prev) => ({ ...prev, consent: true })); setScreen('language');
  }, []);
  const micContinue = useCallback(() => { setP((prev) => ({ ...prev, seen: true })); setScreen('home'); }, []);
  const openBrief = useCallback((id) => {
    setSelectedId(id); setMystery(id === 'mystery'); setDeclined(false);
    if (id === 'mystery') setChallenge(null);
    setScreen('briefing');
  }, []);
  const beginIncoming = useCallback(() => { setScreen('incoming'); }, []);
  const acceptIncoming = useCallback(() => { startNewCall(); }, [startNewCall]);
  const declineIncoming = useCallback(() => { setDeclined(true); setScreen('home'); }, []);
  const resetProgress = useCallback(() => {
    if (!window.confirm('Delete all Scam Dojo progress on this device?')) return;
    const fresh = clone(DEFAULT_P); setP(fresh); setLang('en-IN'); setScreen('splash'); toastMsg('Progress deleted');
  }, [toastMsg]);

  /* ---------------- render ---------------- */
  if (loading && screen === 'splash') {
    return <section className="screen splash"><div className="splash-mid"><div className="mask-logo"><Pixel name="mask" size={7} /></div><h1 className="logo-big">SCAM<br /><span>DOJO</span></h1><p className="tagline">LOADING…</p></div></section>;
  }

  const selectedSc = selectedId && selectedId !== 'mystery' ? scenarioFor(lang, selectedId) : null;
  const scForCall = call ? scenarioFor(lang, call.scenarioId) : null;

  const renderSplash = () => <section className="screen splash" onClick={onSplash}>
    <div className="splash-bg" aria-hidden="true">{Array.from({ length: 12 }).map((_, i) => <i key={i} style={{ '--x': (4 + ((i * 37) % 90)) + '%', '--c': ['var(--pink)', 'var(--cyan)', 'var(--yellow)', 'var(--lime)'][i % 4], '--d': ((i * 0.7) % 7) + 's', '--t': (6 + (i % 4) * 1.6) + 's', '--s': (8 + (i % 3) * 5) + 'px' }} />)}</div>
    <div className="splash-mid"><div className="mask-logo"><Pixel name="mask" size={7} /></div><h1 className="logo-big">SCAM<br /><span>DOJO</span></h1><p className="tagline">{t('tagline')}</p><p className="splash-note">{t('proto_note')}</p></div>
    <div className="splash-foot"><button className="pxbtn blink" onClick={(e) => { e.stopPropagation(); onSplash(); }}>{t('tap_start')}</button><div className="chip y">{t('splash_foot')}</div><div><ModeBadge mode={mode} lang={lang} /></div><div className="build-stamp">v0.3 · PHASE 3 · 25 DEC 2026</div></div>
  </section>;

  const renderConsent = () => {
    const ok = P.consentAge && P.consentOk;
    return <section className="screen">
      <TopBar title={t('consent_title')} onBack={() => setScreen('splash')} />
      <div className="consent-hero"><div className="consent-badge">{t('consent_badge')}</div><h1 className="h1 y">{t('consent_head')}</h1><div><ModeBadge mode={mode} lang={lang} /></div></div>
      <div className="card stack">
        <div className="row" style={{ alignItems: 'flex-start' }}><span className="chip c">01</span><span>{t(mode === 'live' ? 'consent_b1_live' : 'consent_b1_offline')}</span></div>
        <div className="row" style={{ alignItems: 'flex-start' }}><span className="chip c">02</span><span>{t(mode === 'live' ? 'consent_b2_live' : 'consent_b2_offline')}</span></div>
        <div className="row" style={{ alignItems: 'flex-start' }}><span className="chip c">03</span><span>{t('consent_b3')}</span></div>
      </div>
      <label className="check"><input type="checkbox" checked={!!P.consentAge} onChange={(e) => setP({ ...P, consentAge: e.target.checked })} /><span>{t('consent_age')}</span></label>
      <label className="check"><input type="checkbox" checked={!!P.consentOk} onChange={(e) => setP({ ...P, consentOk: e.target.checked })} /><span>{t('consent_ok')}</span></label>
      <div className="grow" /><button className="pxbtn" disabled={!ok} onClick={consentContinue}>{t('continue')}</button>
    </section>;
  };

  const renderLanguage = () => {
    const sel = pendingLang;
    return <section className="screen">
      <TopBar title={t('lang_title')} onBack={() => setScreen(langReturn === 'settings' ? 'settings' : 'consent')} />
      <p className="muted small" style={{ margin: 0 }}>{t('lang_sub')}</p>
      <div className="lang-grid">{LANGS.map((l) => <button key={l.code} className={'lang-tile ' + (sel === l.code ? 'sel' : '')} onClick={() => selectLang(l.code)} aria-pressed={sel === l.code}><span className="native">{l.native}</span><span className="en">{l.en}</span><span className="tag">{mode === 'live' && liveVerified ? t('mode_live') : t('mode_offline_short')}</span></button>)}</div>
      <p className="dim small" style={{ margin: 0 }}>{t(mode === 'live' ? 'lang_note_live' : 'lang_note_offline')}</p>
      <div className="grow" /><button className="pxbtn" onClick={confirmLang}>{t('lang_confirm')}</button>
    </section>;
  };

  const renderMic = () => {
    const heard = String(micText || '').trim(); const ok = heard.length > 0;
    return <section className="screen">
      <TopBar title={t('mic_title')} onBack={() => setScreen('language')} right={<span className="chip ghost">04 / 05</span>} />
      <div className="mic-wrap"><h1 className="h1 center">{t('mic_say')}</h1>
        <button className={'mic-orb ' + (micRec.recording ? 'on' : '')} onPointerDown={(e) => { e.preventDefault(); micRec.start(); }} onPointerUp={(e) => { e.preventDefault(); micRec.stop(); }} onPointerCancel={() => micRec.stop()} aria-label={t('mic_hold')}>
          <Pixel name="mic" size={6} /><div className="px">{micRec.recording ? t('listening') : t('mic_hold')}</div>
        </button>
        <div className="mic-label">{micRec.recording ? t('listening') : (ok ? t('mic_good') : '')}</div>
        <div className="mic-said"><span className="label">{t('mic_heard')}</span><span>{heard || '—'}</span></div>
      </div>
      <div className="row" style={{ justifyContent: 'center', gap: 4 }}><button className="textbtn" onClick={() => { setMicText(''); setMicError(null); }}>{t('mic_retry')}</button><button className="textbtn" onClick={() => setMicTyping(true)}>{t('mic_type')}</button></div>
      {(micError || micRec.error) && <p className="dim small center">{micError || micRec.error}</p>}
      {micTyping && <div className="type-row"><input value={micText} placeholder={t('mic_placeholder')} autoComplete="off" onChange={(e) => setMicText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { setMicTyping(false); micContinue(); } }} /><button className="pxbtn cyan" onClick={() => { setMicTyping(false); micContinue(); }}>{t('continue')}</button></div>}
      <div className="grow" /><button className="pxbtn" disabled={!ok} onClick={micContinue}>{t('mic_ready')}</button><button className="textbtn" onClick={micContinue}>{t('mic_skip')}</button>
    </section>;
  };

  const renderHome = () => {
    const curIdx = BELTS.indexOf(P.belt); const passedCount = SCAM_ORDER.filter((id) => passedAny(P, id)).length;
    const nextBelt = BELTS[Math.min(BELTS.length - 1, curIdx + 1)];
    const cards = SCAM_ORDER.map((id, i) => <ScenarioCard key={id} id={id} first={!P.seen && i === 0} P={P} lang={lang} onBrief={openBrief} serverTitle={scenarioTitles[id]} />);
    return <section className="screen home">
      <div className="home-top"><div><div className="logo">SCAM<span>DOJO</span></div><div className="mode-line"><ModeBadge mode={mode} lang={lang} /></div></div><div className="home-top-right"><div className="streak" title={t('streak')}><Pixel name="flame" size={2} pal={{ X: '#ff8a00' }} /><span>{P.streak || 0}d</span></div><button className="iconbtn" onClick={() => setScreen('settings')} aria-label={t('settings')}><Pixel name="gear" size={3} /></button></div></div>
      <div className="home-scroll">
        {serverDown && <div className="card pink"><div className="label p">SERVER OFFLINE</div><div className="h3">The game server is not reachable. The app shell is still available. Check your connection and retry.</div><button className="pxbtn cyan small" onClick={() => location.reload()}>RETRY</button></div>}
        <div className="belt-card"><div><BeltIcon belt={P.belt} width={62} /></div><div><div className="label">{t('belt')}</div><div className="belt-name">{t('belt_' + P.belt)}</div><div className="belt-next">{t('next_belt')}: {curIdx >= BELTS.length - 1 ? t('belt_top') : t('belt_' + nextBelt + '_req')}</div></div><div className="belt-count">{passedCount}/5<small>{t('passed')}</small></div><div className="belt-track">{BELTS.map((b, i) => <div key={b} className={'belt-node ' + (i <= curIdx ? 'on ' : '') + (i === curIdx ? 'cur' : '')} style={{ '--c': BELT_COLORS[b] }}><i /><span>{t('belt_' + b).split(' ')[0]}</span></div>)}</div></div>
        <div className="section-head"><h2>{t('choose_call')}</h2><span className="label">{t('difficulty')}</span></div>
        <div className="seg" role="group" aria-label={t('difficulty')}>{['easy', 'medium', 'hard'].map((d) => <button key={d} className={P.difficulty === d ? 'on' : ''} onClick={() => setP({ ...P, difficulty: d })} aria-pressed={P.difficulty === d}>{t(d)}</button>)}</div>
        <div className="scenario-list">{cards}
          <button className="scenario-card mystery-card" onClick={() => openBrief('mystery')} aria-label={t('mystery')}><span className="sc-icon"><Pixel name="question" size={4} /></span><span className="sc-main"><span className="sc-level" style={{ color: 'var(--pink)' }}>??? · {t('mystery')}</span><span className="sc-title">{t('mystery')}</span><span className="sc-caller">{t('mystery_sub')}</span></span><span className="sc-side"><span className="sc-go" style={{ color: 'var(--pink)' }}>»</span></span></button>
        </div>
        {declined && <div className="card pink"><div className="label p">SAFE CHOICE</div><div className="h3">Safe choice. Want to practise anyway?</div><div className="row"><button className="pxbtn cyan small" onClick={() => { setDeclined(false); openBrief(selectedId || 'bank_kyc'); }}>PRACTISE</button><button className="pxbtn dark small" onClick={() => setDeclined(false)}>HOME</button></div></div>}
        <div className="build-stamp">v0.3 · PHASE 3 · 25 DEC 2026</div>
      </div>
      <BottomNav active="home" onGo={(id) => setScreen(id)} onHelp={goHelp} lang={lang} />
    </section>;
  };

  const renderBriefing = () => {
    const sc = selectedSc; const isMystery = selectedId === 'mystery';
    return <section className="screen">
      <TopBar title={t('briefing')} onBack={() => setScreen('home')} right={<span className="chip ghost">LEVEL {sc ? sc.level : '?'}</span>} />
      {challenge && challenge.sid === selectedId && <div className="card pink challenge-banner"><span className="label p">{t('challenge')}</span><div className="h3" style={{ marginTop: 4 }}>{t('challenge_target').replace('{s}', challenge.score)}</div></div>}
      <div className="card stack">{isMystery ? <div className="brief-caller"><div className="brief-avatar"><Pixel name="question" size={5} /></div><div><span className="label p">{t('mystery')}</span><div className="brief-caller-name p">{t('mystery_caller')}</div><div className="brief-caller-org">{t('mystery_brief')}</div></div></div> : sc && <><div className="brief-caller"><div className="brief-avatar" style={{ background: sc.color + '22' }}><Pixel name={sc.caller.avatar} size={5} pal={sc.caller.pal} /></div><div><span className="label">{t('calling_you')}</span><div className="brief-caller-name">{trr(sc.caller.name)}</div><div className="brief-caller-org">{trr(sc.caller.org)}</div><div className="chip ghost" style={{ marginTop: 6 }}>{t('invented')}</div></div></div><div className="divider" /><h2 className="h2 y">{trr(sc.title)}</h2></>}</div>
      {!isMystery && sc && <div className="id-card"><span className="stamp">{t('fake')}</span><div className="label" style={{ color: 'var(--cyan)' }}>{t('identity')}</div><IdentityRows sc={sc} lang={lang} /></div>}
      {!isMystery && sc && <p className="muted small">{trr(sc.goal)}</p>}
      {isMystery && <p className="muted small">{t('mystery_sub')}</p>}
      <div className="grow" /><button className="pxbtn" onClick={beginIncoming}>{t('start_call')}</button><button className="textbtn" onClick={() => setScreen('home')}>{t('back')}</button>
    </section>;
  };

  const renderIncoming = () => {
    const sc = selectedSc;
    return <section className="screen incoming">
      <div className="incoming-top"><div className="practice-banner"><span>{t('practice_call')}</span></div><div className="incoming-label">{t('incoming')}</div><div className="incoming-ava"><Pixel name={sc ? sc.caller.avatar : 'question'} size={9} pal={sc?.caller.pal} /></div><div className="incoming-name">{sc ? trr(sc.caller.name) : t('mystery_caller')}</div><div className="incoming-org">{sc ? trr(sc.caller.org) : t('mystery_brief')}</div><div className="incoming-sub">{t('invented')}</div></div>
      <div className="incoming-actions"><button className="pxbtn red big" onClick={declineIncoming}>{t('decline')}</button><button className="pxbtn green big" onClick={acceptIncoming}>{t('accept')}</button></div>
    </section>;
  };

  const renderCall = () => {
    if (!call || !scForCall) return renderHome();
    const sc = scForCall;
    const caller = call.callerIdentity || sc.caller;
    const colors = ['#1fe08b', '#ffe600', '#ff8a00', '#ff2d95', '#ff3355'];
    const caps = P.settings.captions ? <>{call.turns.map((m, i) => <div key={i} className={'bubble ' + m.who}><span className="who">{m.who === 'caller' ? trr(caller.name) : t('you')}</span>{m.text}</div>)}{thinking && <div className="typing-badge">{t('thinking')}</div>}</> : <div className="captions-off">{t('captions_off')}</div>;
    return <section className="screen call">
      <div className="practice-banner"><span>{t('practice_call')}</span></div>
      {reconnecting && <div className="card cyan"><div className="label c">RECONNECTING</div><div className="h3">Connection lost. Your call is saved for 30 minutes.</div><button className="pxbtn cyan small" onClick={retryResume}>RECONNECT</button></div>}
      {paused && <div className="card pink"><div className="label p">CALL PAUSED</div><div className="h3">The call is paused while the app is in the background.</div><button className="pxbtn cyan small" onClick={() => { resumeCall(call.id).then(() => setPaused(false)).catch(handleError); }}>RESUME</button></div>}
      <div className="call-head"><div className="ava"><Pixel name={caller.avatar || sc.caller.avatar} size={3} pal={caller.pal || sc.caller.pal} /></div><div className="who"><div className="nm">{trr(caller.name)}</div><div className="og">{trr(caller.org)}</div><div className="mode-line"><ModeBadge mode={mode} lang={lang} /></div></div><div className="call-mini"><div className="call-timer">{fmtTime(elapsed)}</div><button onClick={() => setIdOpen(true)}>{t('id_card')}</button></div></div>
      <div className="pressure"><span className="label">{t('pressure')}</span><div className="pressure-blocks">{[0, 1, 2, 3, 4].map((i) => <i key={i} className={i <= call.stage ? 'on' : ''} style={{ '--pc': colors[i] }} />)}</div><span className="pressure-num">{Math.min(5, call.stage + 1)}/5</span></div>
      <div className="captions" aria-live="polite">{caps}</div>
      {hint && <div className="hint-panel"><div className="label">{t('sensei_says')}</div><div className="say">“{hint.hint}”</div><div className="row"><button className="pxbtn cyan small" onClick={() => { setTyped(hint.hint); setTyping(true); setHint(null); }}>{t('use_reply')}</button><button className="pxbtn dark small" onClick={() => setHint(null)}>{t('close')}</button></div></div>}
      <div className="call-controls">
        {typing && <div className="type-row"><input autoFocus value={typed} placeholder={t('type_instead')} autoComplete="off" onChange={(e) => setTyped(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') sendText(typed); }} /><button className="pxbtn cyan" onClick={() => sendText(typed)}>{t('send')}</button></div>}
        <div className="control-row">
          <button className="side-btn hintbtn" onClick={askHint} disabled={call.difficulty === 'hard'} aria-label={t('hint')}><Pixel name="key" size={2} pal={{ X: '#ffe600' }} /><span>{t('hint')}</span></button>
          <button className={'mic-main ' + (callRec.recording ? 'on ' : '') + (speaking && !callRec.recording ? 'thinking' : '')} onPointerDown={(e) => { e.preventDefault(); callRec.start(); }} onPointerUp={(e) => { e.preventDefault(); callRec.stop(); }} onPointerCancel={() => callRec.stop()} onKeyDown={(e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); callRec.start(); } }} onKeyUp={(e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); callRec.stop(); } }} aria-label={t('hold_talk')}><Pixel name="mic" size={4} /><span className="mic-lbl">{callRec.recording ? t('listening') : (thinking ? t('thinking') : (speaking ? t('speaking') : t('hold_talk')))}</span></button>
          <button className={'side-btn ' + (typing ? 'on' : '')} onClick={() => setTyping((v) => !v)} aria-label={t('type_reply')}><Pixel name="keyboard" size={2} /><span>{t('type_reply')}</span></button>
        </div>
        <button className="pxbtn dark small tap-mic" onClick={() => callRec.recording ? callRec.stop() : callRec.start()} aria-label={callRec.recording ? t('tap_stop') : t('tap_start')}>{callRec.recording ? t('tap_stop') : t('tap_start')}</button>
        {callRec.recording && <div className="rec-meter" aria-hidden="true"><i style={{ width: Math.round(((30 - callRec.secondsLeft) / 30) * 100) + '%' }} /></div>}
        {callRec.recording && <div className="label center" aria-live="polite">{t('listening')} · {fmtTime(callRec.secondsLeft)}</div>}
        {(callRec.error || micError) && <div className="label center">{callRec.error || micError}</div>}
        <button className="pxbtn red hangup-btn" onClick={hangUp}><Pixel name="phone" size={2} pal={{ X: '#fff' }} cls="rot135" /><span>{t('hang_up')}</span></button>
        <button className="stop-link" onClick={stopPractice}>{t('stop_practice')}</button>
      </div>
      {idOpen && <div className="sheet-wrap" onClick={() => setIdOpen(false)}><div className="sheet" onClick={(e) => e.stopPropagation()}><div className="row between"><div className="label" style={{ color: 'var(--cyan)' }}>{t('identity')}</div><button className="back" onClick={() => setIdOpen(false)} aria-label={t('close')}>×</button></div><IdentityRows sc={sc} lang={lang} /></div></div>}
      {call.trapCard && <TrapCard trap={call.trapCard} sc={sc} lang={lang} onChoice={onTrap} onHangUp={hangUp} onStop={stopPractice} />}
      {practiceBox && <PracticeBox lang={lang} onContinue={() => { setPracticeBox(false); scheduleSilence(); }} onStop={stopPractice} />}
      {error && <ErrorOverlay error={error} lang={lang} onRetry={() => { setError(null); retryResume(); }} onStop={stopPractice} onHelp={goHelp} />}
    </section>;
  };

  const renderDebrief = () => {
    const sc = scForCall || selectedSc; if (!sc) return renderHome();
    const isMystery = !!call?.mystery;
    const signs = call?.signsHeard || [];
    const showRest = !isMystery || debriefState.phase === 'rest';
    const toggleTick = (s) => setDebriefState((d) => ({ ...d, ticks: d.ticks.includes(s) ? d.ticks.filter((x) => x !== s) : [...d.ticks, s] }));
    const options = [['verify', 'n_verify'], ['tell', 'n_tell'], ['report', 'n_report'], ...(call.scenarioId === 'investment' ? [['block', 'n_block']] : []), ['callback', 'n_callback'], ['wait', 'n_wait']];
    return <section className="screen">
      <TopBar title={t('debrief')} onBack={() => setScreen('home')} />
      {isMystery && <div className="card pink"><div className="label p">MYSTERY CALL</div><div className="h2 y" style={{ margin: '6px 0' }}>{t('was_scam')}</div><div className="row"><button className={'pxbtn ' + (debriefState.verdict === 'scam' ? 'pink' : 'dark')} onClick={() => setDebriefState((d) => ({ ...d, verdict: 'scam', phase: 'rest' }))}>{t('yes_scam')}</button><button className={'pxbtn ' + (debriefState.verdict === 'genuine' ? 'cyan' : 'dark')} onClick={() => setDebriefState((d) => ({ ...d, verdict: 'genuine', phase: 'rest' }))}>{t('no_genuine')}</button></div></div>}
      {showRest && <><div className="card stack"><div className="h3">{t('debrief_signs')}</div><div className="sign-grid">{signs.map((s) => <button key={s} className={'sign-chip ' + (debriefState.ticks.includes(s) ? 'on' : '')} onClick={() => toggleTick(s)}><b>{signFor(lang, s).name}</b><span>{signFor(lang, s).short}</span></button>)}</div></div>
        <div className="card stack"><div className="h3">{t('debrief_next')}</div>{options.map(([v, k]) => <button key={v} className={'option ' + (debriefState.next === v ? 'on' : '')} onClick={() => setDebriefState((d) => ({ ...d, next: v }))}>{t(k)}</button>)}</div>
        <button className="pxbtn" disabled={thinking} onClick={submitDebrief}>{thinking ? '…' : t('see_report')}</button>
        <button className="textbtn" onClick={submitDebrief}>{t('skip')}</button></>}
    </section>;
  };

  const renderReport = () => {
    if (!report) return renderHome();
    const r = report; const sc = scenarioFor(lang, r.scenario_id); const elder = P.settings.elderMode;
    return <section className="screen">
      <TopBar title={t('report_title')} onBack={() => setScreen('home')} right={<span className="chip ghost">{t(r.difficulty)}</span>} />
      {elder ? <div className="card stack"><div className="label y">{t('elder_next')}</div><div className="h2 y">{r.headline}</div><div className="say-box"><div className="txt">“{r.better_reply}”</div></div></div> : <><div className="report-head"><div className="h2 y">{r.headline}</div><div className="score-ring"><b>{r.score}</b><span>/100</span></div></div>
        <div className="card stack"><div className="part-row"><span>{t('part_protect')}</span><b>{r.parts?.protect ?? 0}</b></div><div className="part-row"><span>{t('part_out')}</span><b>{r.parts?.out ?? 0}</b></div><div className="part-row"><span>{t('part_signs')}</span><b>{r.parts?.signs ?? 0}</b></div><div className="part-row"><span>{t('part_next')}</span><b>{r.parts?.next ?? 0}</b></div>{r.parts?.hintPenalty ? <div className="part-row"><span>{t('part_hint')}</span><b>-{r.parts.hintPenalty}</b></div> : null}</div>
        <div className="card stack"><div className="label y">{t('signs_caught')}</div><div className="row wrap">{r.signs_caught?.length ? r.signs_caught.map((s) => <span key={s} className="chip g">{signFor(lang, s).name}</span>) : <span className="dim small">—</span>}</div><div className="label p">{t('signs_missed')}</div><div className="row wrap">{r.signs_missed?.length ? r.signs_missed.map((s) => <span key={s} className="chip ghost">{signFor(lang, s).name}</span>) : <span className="dim small">—</span>}</div></div>
        <div className="card stack"><div className="label y">{t('best_moment')}</div><div className="quote-box">{r.best_moment || '—'}</div><div className="label p">{t('risky_moment')}</div><div className="quote-box">{r.risky_moment || '—'}</div></div></>}
      <div className="stack"><div className="label y">{elder ? t('elder_next') : t('say_next')}</div><div className="say-box"><div className="txt">“{r.better_reply}”</div><button className="iconbtn" onClick={() => deviceSpeak(r.better_reply, lang, 1)} aria-label={t('hear_it')}><Pixel name="speaker" size={2} /></button></div></div>
      <div className="sensei"><div className="ava"><Pixel name="mask" size={4} /></div><div className="bubble-s"><div className="label y" style={{ marginBottom: 4 }}>{t('tip')}</div>{r.tip}</div></div>
      {challenge && challenge.sid === r.scenario_id && <div className={'card ' + (r.score > challenge.score ? 'cyan' : 'pink') + ' challenge-result'}><div className="label">{t('challenge')}</div><div className="h3" style={{ marginTop: 4 }}>{t(r.score > challenge.score ? 'challenge_won' : 'challenge_lost').replace('{s}', challenge.score)}</div></div>}
      <div className="action-grid"><button className="pxbtn" onClick={replay}>{t('replay')}</button><button className="pxbtn cyan" onClick={nextCall}>{t('next_call')}</button><button className="pxbtn dark" onClick={() => setScreen('transcript')}>{t('transcript')}</button><button className="pxbtn cyan" onClick={() => { setDrillState({ heard: '', ok: null, error: null }); setDrillTyping(''); setScreen('drill'); }}>{t('drill')}</button><button className="pxbtn pink" onClick={shareCard} aria-label={t('share')}>{t('share')}</button><button className="pxbtn cyan" onClick={challengeLink}>{t('challenge')}</button><button className="pxbtn dark" onClick={goHelp}>{t('help_title')}</button></div>
    </section>;
  };

  const renderTranscript = () => {
    if (!report) return renderHome();
    const turns = report.turns || [];
    return <section className="screen">
      <TopBar title={t('transcript_title')} onBack={() => setScreen('report')} />
      {turns.map((m, i) => {
        const s = m.sign ? signFor(lang, m.sign) : null;
        return <div key={i} className={'bubble ' + (m.speaker === 'caller' ? 'caller' : 'player') + (m.move === 'refused' || m.move === 'verified' ? ' good' : '')}><span className="who">{m.speaker === 'caller' ? t('caller') : t('you')}</span>{m.text}{s && <div className="why"><b>{tr(s.name, lang)}</b> — {tr(s.what, lang)} <button className="textbtn" onClick={() => deviceSpeak(tr(s.safe, lang), lang, 1)}>{t('hear_it')}</button></div>}</div>;
      })}
      <div className="grow" /><button className="pxbtn" onClick={() => setScreen('report')}>{t('back')}</button>
    </section>;
  };

  const renderLearn = () => <section className="screen">
    <TopBar title={t('learn')} onBack={() => setScreen('home')} />
    {SIGN_ORDER.map((code) => { const s = signFor(lang, code); return <div key={code} className="card stack"><div className="row"><span className="sc-icon"><Pixel name={s.icon} size={3} /></span><div><div className="h3" style={{ color: s.color }}>{tr(s.name, lang)}</div><div className="muted small">{tr(s.what, lang)}</div></div></div><div className="say-box"><div className="txt">“{tr(s.safe, lang)}”</div><button className="iconbtn" onClick={() => deviceSpeak(tr(s.safe, lang), lang, 1)} aria-label={t('hear_it')}><Pixel name="speaker" size={2} /></button></div><div className="dim small">{tr(s.ex, lang)}</div></div>; })}
    <BottomNav active="learn" onGo={(id) => setScreen(id)} onHelp={goHelp} lang={lang} />
  </section>;

  const renderHelp = () => <section className="screen">
    <TopBar title={t('help_title')} onBack={() => (call && call.status === 'active' ? setScreen('call') : setScreen('home'))} />
    <div className="card stack"><div className="h2 y">{t('help_title')}</div><p className="muted small">{t('help_offline')}</p><a className="pxbtn cyan" href="tel:1930">CALL 1930</a><a className="pxbtn dark" href="https://cybercrime.gov.in" target="_blank" rel="noreferrer">cybercrime.gov.in</a><a className="pxbtn dark" href="https://sancharsaathi.gov.in" target="_blank" rel="noreferrer">CHAKSHU · SANCHAR SAATHI</a></div>
    <div className="card stack"><div className="label y">{t('help_steps')}</div><ul className="muted small"><li>{t('help_s1')}</li><li>{t('help_s2')}</li><li>{t('help_s3')}</li></ul></div>
    <div className="card stack"><div className="label c">TELE-MANAS</div><div className="h3">14416</div><div className="muted small">{t('help_mental')}</div></div>
    <button className="pxbtn" onClick={() => setScreen(call && call.status === 'active' ? 'call' : 'home')}>{t('back')}</button>
    <BottomNav active="help" onGo={(id) => setScreen(id)} onHelp={goHelp} lang={lang} />
  </section>;

  const renderSettings = () => <section className="screen">
    <TopBar title={t('settings')} onBack={() => setScreen('home')} />
    <div className="card stack"><div className="set-row"><div><div className="sl">{t('set_language')}</div><div className="sd">{LANGS.find((l) => l.code === lang)?.native || lang}</div></div><button className="pxbtn cyan small" onClick={() => { setLangReturn('settings'); setPendingLang(lang); setScreen('language'); }}>{t('change')}</button></div>
      <div className="set-row"><div><div className="sl">{t('set_voice')}</div><div className="sd">{t('settings_voice_d')}</div></div><input type="range" min="0.7" max="1.3" step="0.1" value={P.settings.voice || 1} onChange={(e) => setP({ ...P, settings: { ...P.settings, voice: parseFloat(e.target.value) } })} /></div>
      <label className="check"><input type="checkbox" checked={!!P.settings.captions} onChange={(e) => setP({ ...P, settings: { ...P.settings, captions: e.target.checked } })} /><span>{t('set_captions')}</span></label>
      <label className="check"><input type="checkbox" checked={!!P.settings.sounds} onChange={(e) => setP({ ...P, settings: { ...P.settings, sounds: e.target.checked } })} /><span>{t('set_sounds')}</span></label>
      <label className="check"><input type="checkbox" checked={P.settings.textSize === 'large'} onChange={(e) => setP({ ...P, settings: { ...P.settings, textSize: e.target.checked ? 'large' : 'normal' } })} /><span>{t('set_text')}</span></label>
      <label className="check"><input type="checkbox" checked={!!P.settings.reduceMotion} onChange={(e) => setP({ ...P, settings: { ...P.settings, reduceMotion: e.target.checked } })} /><span>{t('set_motion')}</span></label>
      <label className="check"><input type="checkbox" checked={!!P.settings.elderMode} onChange={(e) => setP({ ...P, settings: { ...P.settings, elderMode: e.target.checked } })} /><span>{t('settings_elder')}</span></label>
    </div>
    <div className="set-row"><div><div className="sl">{t('settings_mode')}</div><div className="sd">{t(mode === 'live' ? 'settings_mode_d' : 'settings_mode_d_offline')}</div></div><ModeBadge mode={mode} lang={lang} /></div>
    <button className="pxbtn cyan" onClick={installApp}>{t('install_app') || 'INSTALL APP'}</button>
    <button className="pxbtn dark" onClick={() => setScreen('about')}>{t('set_about')}</button>
    <button className="pxbtn red" onClick={resetProgress}>{t('set_delete')}</button>
    <div className="build-stamp">v0.3 · PHASE 3 · 25 DEC 2026</div>
  </section>;

  const renderAbout = () => <section className="screen">
    <TopBar title={t('set_about')} onBack={() => setScreen('settings')} />
    <div className="card stack"><p>{t(mode === 'live' ? 'about_p_live' : 'about_p_offline')}</p><p>{t(mode === 'live' ? 'about_p2_live' : 'about_p2_offline')}</p></div>
    <button className="pxbtn" onClick={() => setScreen('settings')}>{t('back')}</button>
  </section>;

  const renderStop = () => <section className="screen stop">
    <div className="mask-logo"><Pixel name="check" size={7} pal={{ X: '#2de2e6' }} /></div>
    <h1 className="h1 y">{t('stop_title')}</h1><p className="muted">{t('stop_sub')}</p>
    <div className="card stack"><div className="label c">TELE-MANAS</div><div className="h3">14416</div><div className="muted small">{t('help_mental')}</div></div>
    <button className="pxbtn cyan" onClick={goHelp}>{t('help_title')}</button><button className="pxbtn dark" onClick={() => setScreen('home')}>{t('home')}</button>
  </section>;

  const renderDrill = () => <section className="screen">
    <TopBar title={t('drill_title')} onBack={() => setScreen(report ? 'report' : 'home')} />
    <div className="card stack"><div className="h2 y">{t('drill_say')}</div><div className="say-box"><div className="txt">“{report?.better_reply || ''}”</div><button className="iconbtn" onClick={() => deviceSpeak(report?.better_reply || '', lang, 1)} aria-label={t('hear_it')}><Pixel name="speaker" size={2} /></button></div><div className="muted small">{t('drill_placeholder')}</div></div>
    <div className="mic-wrap"><button className={'mic-orb ' + (drillRec.recording ? 'on' : '')} onPointerDown={(e) => { e.preventDefault(); drillRec.start(); }} onPointerUp={(e) => { e.preventDefault(); drillRec.stop(); }} onPointerCancel={() => drillRec.stop()} aria-label={t('drill_say')}><Pixel name="mic" size={6} /><div className="px">{drillRec.recording ? t('listening') : t('drill_say')}</div></button><div className="mic-label">{drillRec.recording ? t('listening') : ''}</div></div>
    {drillState.heard && <div className="card stack"><div className="label">{t('drill_heard')}</div><div className="h3">{drillState.heard}</div><div className={'chip ' + (drillState.ok ? 'g' : 'p')}>{t(drillState.ok ? 'drill_clear' : 'drill_not_clear')}</div></div>}
    {drillState.error && <p className="dim small center">{drillState.error}</p>}
    <div className="type-row"><input value={drillTyping} placeholder={t('drill_placeholder')} autoComplete="off" onChange={(e) => setDrillTyping(e.target.value)} /><button className="pxbtn cyan small" onClick={() => { if (drillTyping.trim()) setDrillState({ heard: drillTyping, ok: checkRefusal(drillTyping), error: null }); }}>{t('continue')}</button></div>
    <div className="grow" /><button className="pxbtn" onClick={() => setScreen(report ? 'report' : 'home')}>{t('drill_back')}</button>
  </section>;

  let content;
  switch (screen) {
    case 'consent': content = renderConsent(); break;
    case 'language': content = renderLanguage(); break;
    case 'mic': content = renderMic(); break;
    case 'home': content = renderHome(); break;
    case 'briefing': content = renderBriefing(); break;
    case 'incoming': content = renderIncoming(); break;
    case 'call': content = renderCall(); break;
    case 'debrief': content = renderDebrief(); break;
    case 'report': content = renderReport(); break;
    case 'transcript': content = renderTranscript(); break;
    case 'learn': content = renderLearn(); break;
    case 'help': content = renderHelp(); break;
    case 'settings': content = renderSettings(); break;
    case 'about': content = renderAbout(); break;
    case 'stop': content = renderStop(); break;
    case 'drill': content = renderDrill(); break;
    default: content = renderSplash();
  }

  return <>{content}{toast && <div id="toast" className="show" role="status">{toast}</div>}</>;
}
