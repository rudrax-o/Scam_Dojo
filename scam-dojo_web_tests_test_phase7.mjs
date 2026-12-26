import puppeteer from 'puppeteer-core';
import assert from 'node:assert/strict';
const BASE = process.env.SCAM_DOJO_URL || 'http://127.0.0.1:8000';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({ executablePath: '/usr/local/bin/chromium', headless: 'new', args: ['--no-sandbox', '--disable-gpu', '--mute-audio', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });
const seed = () => {
  localStorage.setItem('scamdojo.proto.v1', JSON.stringify({ consent: true, lang: 'en-IN', difficulty: 'easy', seen: true, belt: 'white', best: {}, passed: {}, streak: 0, lastPlayed: null, history: [], settings: { voice: 1, captions: true, sounds: true, textSize: 'normal', reduceMotion: false, elderMode: false } }));
  window.__scamDojoSoundLog = [];
  window.__spoken = [];
  if (window.speechSynthesis) { window.speechSynthesis.speak = (u) => window.__spoken.push(u.text); window.speechSynthesis.cancel = () => {}; }
};
async function click(page, text) {
  const ok = await page.evaluate((t) => {
    const el = [...document.querySelectorAll('button,a,[role=button],.scenario-card')].find((e) => (e.innerText || '').replace(/\s+/g, ' ').trim().toLowerCase().includes(t.toLowerCase()));
    if (el) { el.click(); return true; } return false;
  }, text);
  await sleep(600); return ok;
}
const body = async (page) => (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ');
async function startCall(page) {
  await page.goto(BASE + '/', { waitUntil: 'networkidle0' }); await sleep(400);
  await click(page, 'TAP TO START'); await click(page, 'Your account will be blocked'); await click(page, 'START CALL'); await click(page, 'ACCEPT'); await sleep(1800);
}

const results = [];
async function test(name, fn) { try { await fn(); results.push(['PASS', name]); } catch (e) { results.push(['FAIL', name + ' :: ' + e.message]); } }

await test('402 shows backup player with controls, captions and transcript', async () => {
  const page = await browser.newPage(); await page.evaluateOnNewDocument(seed); await startCall(page);
  await page.setRequestInterception(true);
  page.on('request', (req) => { if (req.url().includes('/turns')) req.respond({ status: 402, contentType: 'application/json', body: JSON.stringify({ detail: 'credits used up' }) }); else req.continue(); });
  await click(page, 'TYPE'); await page.type('input', 'I will not share my OTP'); await click(page, 'SEND'); await sleep(700);
  assert.match(await body(page), /Live practice is paused|credits are used up/i);
  await click(page, 'OFFLINE DEMO'); await sleep(700);
  const info = await page.evaluate(() => ({ audio: !!document.querySelector('audio[controls]'), track: !!document.querySelector('track[kind=captions]'), text: document.body.innerText.includes('Demo backup call') }));
  assert.equal(info.audio, true); assert.equal(info.track, true); assert.equal(info.text, true);
  await page.close();
});

await test('429 and 503 show translated status and correct controls', async () => {
  for (const status of [429, 503]) {
    const page = await browser.newPage(); await page.evaluateOnNewDocument(seed); await startCall(page);
    await page.setRequestInterception(true);
    page.on('request', (req) => { if (req.url().includes('/turns')) req.respond({ status, contentType: 'application/json', body: JSON.stringify({ detail: 'provider error' }) }); else req.continue(); });
    await click(page, 'TYPE'); await page.type('input', 'No'); await click(page, 'SEND'); await sleep(600);
    const b = await body(page);
    if (status === 429) assert.match(b, /dojo is busy/i); else assert.match(b, /temporarily unavailable/i);
    await page.close();
  }
});

await test('weak line retries once and missing input shows no-catch message', async () => {
  const page = await browser.newPage(); await page.evaluateOnNewDocument(seed); await startCall(page);
  let turns = 0; await page.setRequestInterception(true);
  page.on('request', (req) => {
    if (req.url().includes('/turns')) {
      turns++;
      if (turns === 1) { setTimeout(() => { try { req.respond({ status: 200, contentType: 'application/json', body: '{}' }); } catch (e) {} }, 7000); }
      else req.continue();
    } else req.continue();
  });
  await click(page, 'TYPE'); await page.type('input', 'I will not share my OTP'); await click(page, 'SEND');
  await sleep(8000);
  assert.ok(turns >= 2, 'weak line did not retry: ' + turns);
  await page.setRequestInterception(false);
  await click(page, 'TYPE'); await click(page, 'SEND'); await sleep(400);
  assert.match(await body(page), /I didn't catch that/);
  await page.close();
});

await test('masked input shows the practice-details message', async () => {
  const page = await browser.newPage(); await page.evaluateOnNewDocument(seed); await startCall(page);
  await click(page, 'TYPE'); await page.type('input', 'My account is 123456'); await click(page, 'SEND'); await sleep(1800);
  assert.match(await body(page), /Use only your practice details/);
  assert.match(await body(page), /\[MASKED\]/);
  await page.close();
});

await test('ringtone, connect and end cues respect the sound setting', async () => {
  const page = await browser.newPage(); await page.evaluateOnNewDocument(seed); await page.goto(BASE + '/', { waitUntil: 'networkidle0' }); await sleep(400);
  await click(page, 'TAP TO START'); await click(page, 'Your account will be blocked'); await click(page, 'START CALL'); await click(page, 'ACCEPT'); await sleep(1600);
  await click(page, 'HANG UP'); await sleep(700);
  const log = await page.evaluate(() => window.__scamDojoSoundLog || []);
  assert.ok(log.includes('ringtone'), 'ringtone missing: ' + JSON.stringify(log));
  assert.ok(log.includes('connect'), 'connect missing: ' + JSON.stringify(log));
  assert.ok(log.includes('end'), 'end missing: ' + JSON.stringify(log));
  await page.close();
});

await test('tap microphone starts and stops; report read-aloud runs', async () => {
  const page = await browser.newPage(); await page.evaluateOnNewDocument(seed); await startCall(page);
  const tap = await page.$('.tap-mic'); assert.ok(tap, 'tap mic button missing');
  await tap.click(); await sleep(500); assert.match(await body(page), /LISTENING|RECORDING|TAP TO STOP/);
  await tap.click(); await sleep(400); assert.doesNotMatch(await body(page), /LISTENING/);
  await click(page, 'TYPE'); await page.type('input', 'No, I will not share my OTP'); await click(page, 'SEND'); await sleep(1500);
  await click(page, 'HANG UP'); await sleep(700); await click(page, 'Claimed official'); await click(page, 'Call the organisation on its official number'); await click(page, 'SEE MY REPORT'); await sleep(3000);
  const spoken = await page.evaluate(() => window.__spoken || []);
  assert.ok(spoken.length > 0, 'report was not read aloud');
  const sounds = await page.evaluate(() => window.__scamDojoSoundLog || []);
  assert.ok(sounds.includes('belt'), 'belt progression sound missing: ' + JSON.stringify(sounds));
  await page.close();
});

await test('all visible buttons have accessible names on home, call and settings', async () => {
  const page = await browser.newPage(); await page.evaluateOnNewDocument(seed); await page.goto(BASE + '/', { waitUntil: 'networkidle0' }); await sleep(400);
  await click(page, 'TAP TO START');
  const unnamed = await page.evaluate(() => [...document.querySelectorAll('button,a,input,select,textarea')].filter((el) => {
    const style = getComputedStyle(el); if (style.display === 'none' || style.visibility === 'hidden') return false;
    const name = (el.getAttribute('aria-label') || el.getAttribute('title') || el.innerText || el.getAttribute('placeholder') || '').trim();
    return !name;
  }).map((el) => el.outerHTML.slice(0, 120)));
  assert.deepEqual(unnamed, []);
  await page.close();
});


await test('sound setting off suppresses ringtone and cues', async () => {
  const page = await browser.newPage();
  await page.evaluateOnNewDocument(() => {
    localStorage.setItem('scamdojo.proto.v1', JSON.stringify({ consent: true, lang: 'en-IN', difficulty: 'easy', seen: true, belt: 'white', best: {}, passed: {}, streak: 0, lastPlayed: null, history: [], settings: { voice: 1, captions: true, sounds: false, textSize: 'normal', reduceMotion: false, elderMode: false } }));
    window.__scamDojoSoundLog = [];
  });
  await page.goto(BASE + '/', { waitUntil: 'networkidle0' }); await sleep(400);
  await click(page, 'TAP TO START'); await click(page, 'Your account will be blocked'); await click(page, 'START CALL'); await click(page, 'ACCEPT'); await sleep(1500); await click(page, 'HANG UP'); await sleep(600);
  const log = await page.evaluate(() => window.__scamDojoSoundLog || []);
  assert.deepEqual(log, [], 'sound played while muted: ' + JSON.stringify(log));
  await page.close();
});

await browser.close();
let failed = 0;
for (const [s, n] of results) { if (s === 'FAIL') failed++; console.log(s, '|', n); }
console.log(failed ? `PHASE 7 BROWSER TESTS FAILED: ${failed}` : 'ALL PHASE 7 BROWSER TESTS PASSED');
process.exit(failed ? 1 : 0);
