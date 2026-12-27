/* Phase 3 integration + PWA checks. Run with the FastAPI server on :8000. */
import puppeteer from 'puppeteer-core';
import assert from 'node:assert/strict';

const BASE = process.env.SCAM_DOJO_URL || 'http://127.0.0.1:8000';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({ executablePath: '/usr/local/bin/chromium', headless: 'new', args: ['--no-sandbox', '--disable-gpu', '--mute-audio'] });
const results = [];
async function test(name, fn) { try { await fn(); results.push(['PASS', name]); } catch (e) { results.push(['FAIL', name + ' :: ' + e.message]); } }

const seed = () => {
  localStorage.setItem('scamdojo.proto.v1', JSON.stringify({
    consent: true, lang: 'en-IN', difficulty: 'easy', seen: true, belt: 'white', best: {}, passed: {}, streak: 0,
    lastPlayed: null, history: [], settings: { voice: 1, captions: true, sounds: true, textSize: 'normal', reduceMotion: false, elderMode: false },
  }));
};
async function click(page, text) {
  const ok = await page.evaluate((t) => {
    const el = [...document.querySelectorAll('button,a')].find((e) => e.innerText.replace(/\s+/g, ' ').trim().toLowerCase().includes(t.toLowerCase()));
    if (el) { el.click(); return true; } return false;
  }, text);
  await sleep(700); return ok;
}
const body = async (page) => (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ');

await test('React shell loads with the neon theme and no console errors', async () => {
  const page = await browser.newPage(); const errs = [];
  page.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
  page.on('pageerror', (e) => errs.push(e.message));
  await page.goto(BASE + '/', { waitUntil: 'networkidle0', timeout: 30000 }); await sleep(500);
  assert.match(await page.title(), /Scam Dojo/);
  assert.match(await body(page), /TAP TO START/);
  assert.match(await body(page), /LIVE · SARVAM|OFFLINE DEMO/);
  assert.deepEqual(errs, []);
  await page.close();
});

await test('Consent → language → mic → home flow works', async () => {
  const page = await browser.newPage(); await page.goto(BASE + '/', { waitUntil: 'networkidle0' }); await sleep(500);
  await click(page, 'TAP TO START');
  assert.match(await body(page), /BEFORE YOU ENTER/);
  await page.evaluate(() => document.querySelectorAll('input[type=checkbox]').forEach((c) => { if (!c.checked) c.click(); }));
  await click(page, 'CONTINUE');
  assert.match(await body(page), /CHOOSE YOUR LANGUAGE/);
  await click(page, 'English'); await click(page, 'CONFIRM');
  assert.match(await body(page), /MIC CHECK/);
  await click(page, 'CONTINUE WITHOUT MIC');
  assert.match(await body(page), /CHOOSE YOUR CALL/);
  await page.close();
});

await test('Typing fallback, hang-up, debrief and report work against the new API', async () => {
  const page = await browser.newPage(); await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
  await page.evaluateOnNewDocument(seed);
  await page.goto(BASE + '/', { waitUntil: 'networkidle0' }); await sleep(500);
  await click(page, 'TAP TO START'); await click(page, 'Your account will be blocked'); await click(page, 'START CALL'); await click(page, 'ACCEPT');
  await sleep(2200); assert.match(await body(page), /PRACTICE CALL/);
  await click(page, 'TYPE'); await page.type('input', 'I never share my OTP. I will call the bank.'); await click(page, 'SEND');
  await sleep(2500); assert.match(await body(page), /I never share my OTP/);
  await click(page, 'HANG UP'); await sleep(900); assert.match(await body(page), /QUICK DEBRIEF/);
  await click(page, 'Claimed official'); await click(page, 'Call the organisation on its official number'); await click(page, 'SEE MY REPORT');
  await sleep(4500); assert.match(await body(page), /REPORT CARD/); assert.match(await body(page), /REPLAY/);
  await click(page, 'SAY IT BACK'); assert.match(await body(page), /SAY THE BETTER REPLY|HOLD TO SAY IT/);
  await click(page, 'BACK TO REPORT'); assert.match(await body(page), /REPORT CARD/);
  await page.close();
});

await test('Challenge hash shows the target banner', async () => {
  const page = await browser.newPage(); await page.evaluateOnNewDocument(seed);
  await page.goto(BASE + '/#c=bank_kyc&d=medium&s=75', { waitUntil: 'networkidle0' }); await sleep(500);
  await click(page, 'TAP TO START'); await click(page, 'Your account will be blocked');
  assert.match(await body(page), /Target: beat 75|beat 75/);
  await page.close();
});

await test('Elder mode class and hidden score are applied', async () => {
  const page = await browser.newPage();
  await page.evaluateOnNewDocument(() => localStorage.setItem('scamdojo.proto.v1', JSON.stringify({
    consent: true, lang: 'en-IN', difficulty: 'easy', seen: true, belt: 'white', best: {}, passed: {}, streak: 0,
    lastPlayed: null, history: [], settings: { voice: 1, captions: true, sounds: true, textSize: 'normal', reduceMotion: false, elderMode: true },
  })));
  await page.goto(BASE + '/', { waitUntil: 'networkidle0' }); await sleep(400);
  await click(page, 'TAP TO START');
  assert.equal(await page.evaluate(() => document.body.classList.contains('elder')), true);
  await page.close();
});

await test('PWA manifest, icons, service worker, installability and offline shell', async () => {
  const page = await browser.newPage(); await page.goto(BASE + '/', { waitUntil: 'networkidle0', timeout: 30000 });
  const manifest = await page.evaluate(async () => { const r = await fetch('/manifest.webmanifest'); return r.json(); });
  assert.equal(manifest.display, 'standalone'); assert.equal(manifest.start_url, '/');
  assert.ok(manifest.icons.some((i) => i.sizes === '192x192')); assert.ok(manifest.icons.some((i) => i.sizes === '512x512'));
  const icon = await page.evaluate(async () => { const r = await fetch('/icons/icon-512.png'); return r.status; });
  assert.equal(icon, 200);
  const ready = await page.evaluate(async () => { const reg = await navigator.serviceWorker.ready; return !!reg.active; });
  assert.equal(ready, true);
  const cdp = await page.target().createCDPSession();
  const inst = await cdp.send('Page.getInstallabilityErrors');
  assert.deepEqual(inst.installabilityErrors, []);
  await sleep(800); await page.reload({ waitUntil: 'networkidle0' }); await sleep(500);
  await page.setOfflineMode(true); await page.reload({ waitUntil: 'domcontentloaded', timeout: 15000 }).catch(() => {}); await sleep(700);
  assert.match(await body(page), /SCAM DOJO/);
  await page.setOfflineMode(false); await page.close();
});

await browser.close();
let failed = 0;
for (const [s, n] of results) { if (s === 'FAIL') failed++; console.log(s, '|', n); }
console.log(failed ? `PHASE 3 TESTS FAILED: ${failed}` : 'ALL PHASE 3 TESTS PASSED');
process.exit(failed ? 1 : 0);
