import puppeteer from 'puppeteer-core';
import assert from 'node:assert/strict';
const BASE = process.env.SCAM_DOJO_URL || 'http://127.0.0.1:8000';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({
  executablePath: '/usr/local/bin/chromium', headless: 'new',
  args: ['--no-sandbox', '--disable-gpu', '--mute-audio', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
    '--use-file-for-fake-audio-capture=/scratch/work/web/tests/vad-test.wav'],
});
const page = await browser.newPage();
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await page.evaluateOnNewDocument(() => {
  localStorage.setItem('scamdojo.proto.v1', JSON.stringify({ consent: true, lang: 'en-IN', difficulty: 'easy', seen: true, belt: 'white', best: {}, passed: {}, streak: 0, lastPlayed: null, history: [], settings: { voice: 1, captions: true, sounds: true, textSize: 'normal', reduceMotion: true, elderMode: false } }));
});
const errors = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push(e.message));
await page.goto(BASE + '/', { waitUntil: 'networkidle0', timeout: 30000 });
await sleep(500);
const click = async (text) => page.evaluate((text) => {
  const els = [...document.querySelectorAll('button,a,[role=button],.scenario-card,.lang-tile')];
  const el = els.find((e) => (e.innerText || '').trim().includes(text) || (e.getAttribute('aria-label') || '').includes(text));
  if (el) { el.click(); return true; } return false;
}, text);
const body = () => page.evaluate(() => document.body.innerText);
assert.equal(await click('TAP TO START'), true); await sleep(400);
assert.equal(await click('Your account will be blocked'), true); await sleep(400);
assert.equal(await click('START CALL'), true); await sleep(400);
assert.equal(await click('ACCEPT'), true); await sleep(2500);
const a11y = await page.evaluate(() => {
  const cab = getComputedStyle(document.querySelector('#cabinet'));
  const btn = document.createElement('button'); btn.className = 'pxbtn small'; document.body.appendChild(btn);
  const smallH = getComputedStyle(btn).minHeight; btn.remove();
  const labels = [...document.querySelectorAll('[aria-label]')].map((e) => e.getAttribute('aria-label')).filter(Boolean);
  return {
    base: cab.getPropertyValue('--base').trim(), smallH,
    reduce: document.body.classList.contains('reduce-motion'),
    labels,
    captions: !!document.querySelector('.captions'),
    captionSetting: JSON.parse(localStorage.getItem('scamdojo.proto.v1')).settings.captions,
  };
});
assert.equal(a11y.base, '16px', JSON.stringify(a11y));
assert.ok(parseInt(a11y.smallH, 10) >= 48, a11y.smallH);
assert.equal(a11y.reduce, true);
assert.ok(a11y.captions && a11y.captionSetting === true, JSON.stringify(a11y));
assert.ok(a11y.labels.length > 0, 'screen-reader labels missing');
// Hands-free VAD: press and hold the mic; it should auto-stop after speech -> silence.
const mic = await page.$('.mic-main');
assert.ok(mic, 'mic button');
const box = await mic.boundingBox();
await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
await page.mouse.down();
await sleep(1200);
const during = await body();
assert.match(during, /LISTENING|RECORDING|00:2/, 'recording did not start');
await sleep(3200); // do not release: VAD should stop it
const after = await body();
assert.doesNotMatch(after, /LISTENING/, 'VAD did not auto-stop after silence');
await page.mouse.up();
const backup = await page.evaluate(async () => { const r = await fetch('/demo-backup.wav'); return { status: r.status, size: (await r.blob()).size }; });
assert.equal(backup.status, 200); assert.ok(backup.size > 10000);
assert.deepEqual(errors.filter((e) => !e.includes('503')), []);
console.log('PASS | accessibility (16px, 48px, aria labels, captions, reduced motion), VAD auto-stop, 30s meter and backup audio');
await browser.close();
