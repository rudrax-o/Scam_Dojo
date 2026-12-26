import puppeteer from 'puppeteer-core';
import assert from 'node:assert/strict';
const BASE = process.env.SCAM_DOJO_URL || 'http://127.0.0.1:8000';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({ executablePath: '/usr/local/bin/chromium', headless: 'new', args: ['--no-sandbox', '--disable-gpu', '--mute-audio'] });
const page = await browser.newPage();
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await page.evaluateOnNewDocument(() => {
  localStorage.setItem('scamdojo.proto.v1', JSON.stringify({ consent: true, lang: 'en-IN', difficulty: 'easy', seen: true, belt: 'white', best: {}, passed: {}, streak: 0, lastPlayed: null, history: [], settings: { voice: 1, captions: true, sounds: true, textSize: 'normal', reduceMotion: false, elderMode: false } }));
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
const body = () => page.evaluate(() => document.body.innerText);
assert.equal(await click('TAP TO START'), true);
await sleep(400);
assert.equal(await click('SETTINGS'), true);
await sleep(300);
assert.equal(await click('CHANGE'), true);
await sleep(300);
assert.equal(await click('தமிழ்'), true);
await sleep(300);
assert.equal(await click('CONFIRM'), true);
await sleep(500);
assert.match(await body(), /செட்டிங்ஸ்|தலைப்புகள்|முன்னேற்றம்/);
await page.evaluate(() => { const e = document.querySelector('.back'); if (e) e.click(); });
await sleep(700);
const home = await body();
assert.match(home, /உங்கள் அழைப்பைத் தேர்ந்தெடுக்கவும்/);
assert.match(home, /உங்கள் கணக்கு பிளாக் செய்யப்படும்/);
const fonts = await page.evaluate(() => ({
  tamil: document.fonts.check('16px "Noto Sans Tamil"'),
  bengali: document.fonts.check('16px "Noto Sans Bengali"'),
  telugu: document.fonts.check('16px "Noto Sans Telugu"'),
  gujarati: document.fonts.check('16px "Noto Sans Gujarati"'),
  kannada: document.fonts.check('16px "Noto Sans Kannada"'),
  malayalam: document.fonts.check('16px "Noto Sans Malayalam"'),
  gurmukhi: document.fonts.check('16px "Noto Sans Gurmukhi"'),
  oriya: document.fonts.check('16px "Noto Sans Oriya"'),
  devanagari: document.fonts.check('16px "Noto Sans Devanagari"'),
}));
assert.ok(Object.values(fonts).every(Boolean), JSON.stringify(fonts));
assert.deepEqual(errors, []);
console.log('PASS | switching to Tamil updates the entire UI and all Noto script fonts load');
await browser.close();
