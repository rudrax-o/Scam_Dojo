import puppeteer from 'puppeteer-core';
import assert from 'node:assert/strict';
const BASE = process.env.SCAM_DOJO_URL || 'http://127.0.0.1:8000';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({ executablePath: '/usr/local/bin/chromium', headless: 'new', args: ['--no-sandbox', '--disable-gpu', '--mute-audio'] });
const page = await browser.newPage();
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await page.evaluateOnNewDocument(() => {
  localStorage.setItem('scamdojo.proto.v1', JSON.stringify({ consent: true, lang: 'en-IN', difficulty: 'easy', seen: true, belt: 'white', best: {}, passed: {}, streak: 0, lastPlayed: null, history: [], settings: { voice: 1, captions: true, sounds: true, textSize: 'normal', reduceMotion: false, elderMode: false } }));
  window.__audioLog = [];
  window.Audio = function (src) {
    this.src = src; this.pause = () => {}; this.addEventListener = () => {};
    this.play = () => { window.__audioLog.push(String(src)); return Promise.resolve(); };
  };
});
const errors = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push(e.message));
await page.goto(BASE + '/', { waitUntil: 'networkidle0', timeout: 30000 });
await sleep(500);
const click = async (text) => page.evaluate((text) => {
  const els = [...document.querySelectorAll('button,a,[role=button],.scenario-card,.lang-tile,.navbtn')];
  const el = els.find((e) => (e.innerText || '').trim().includes(text) || (e.getAttribute('aria-label') || '').includes(text));
  if (el) { el.click(); return true; } return false;
}, text);
assert.equal(await click('TAP TO START'), true);
await sleep(400);
assert.equal(await click('SETTINGS'), true);
await sleep(300);
assert.equal(await click('CHANGE'), true);
await sleep(300);
const tiles = await page.evaluate(() => [...document.querySelectorAll('.lang-tile')].map((b) => ({ text: b.innerText, pressed: b.getAttribute('aria-pressed') })));
assert.equal(tiles.length, 11, JSON.stringify(tiles));
for (let i = 0; i < 11; i++) {
  await page.evaluate((i) => document.querySelectorAll('.lang-tile')[i].click(), i);
  await sleep(80);
}
const log = await page.evaluate(() => window.__audioLog);
for (const code of ['hi-IN','bn-IN','ta-IN','te-IN','gu-IN','kn-IN','ml-IN','mr-IN','pa-IN','od-IN','en-IN']) {
  assert.ok(log.includes(`/audio/greet/${code}.mp3`), code + ' greeting not played: ' + JSON.stringify(log));
}
const body = await page.evaluate(() => document.body.innerText);
assert.ok(!/PLAYABLE/.test(body), 'misleading PLAYABLE label remains');
assert.match(body, /OFFLINE DEMO/i);
assert.deepEqual(errors, []);
console.log('PASS | all 11 language tiles play their own greeting and show OFFLINE DEMO label');
await browser.close();
