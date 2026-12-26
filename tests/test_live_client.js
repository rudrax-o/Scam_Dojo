const puppeteer = require('puppeteer-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const URL = process.env.SCAM_DOJO_URL || 'http://127.0.0.1:8765/';
(async () => {
  const browser = await puppeteer.launch({
    executablePath: '/usr/local/bin/chromium', headless: 'new',
    args: ['--no-sandbox','--disable-gpu','--hide-scrollbars','--mute-audio',
      '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required']
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 360, height: 800, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  const errors = [];
  page.on('pageerror', e => errors.push('PAGEERROR ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE ' + m.text()); });
  await page.goto(URL, { waitUntil: 'load' });
  await page.evaluate(() => localStorage.clear());
  await page.goto(URL, { waitUntil: 'load' });
  await sleep(700);
  console.log('mode', await page.evaluate(() => window.__scamdojo.getState().mode), 'health', await page.evaluate(() => window.__scamdojo.getState().health && window.__scamdojo.getState().health.mode));
  await page.evaluate(() => { const S = window.__scamdojo; S.getP().consent = true; localStorage.setItem('scamdojo.proto.v1', JSON.stringify(S.getP())); });
  await page.reload({ waitUntil: 'load' }); await sleep(700);
  await page.evaluate(() => window.A.go('home')); await sleep(300);
  await page.screenshot({ path: '/scratch/work/shots3/v2_live_home.png' });
  await page.evaluate(() => window.A.brief('bank_kyc')); await sleep(200);
  await page.evaluate(() => window.A.begin()); await sleep(200);
  await page.evaluate(() => window.A.accept()); await sleep(1800);
  console.log('after accept', await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, liveCallId: c && c.liveCallId, turns: c && c.turns.length, first: c && c.turns[0] && c.turns[0].text }; }));
  await page.screenshot({ path: '/scratch/work/shots3/v2_live_call.png' });
  // typed reply -> live /api/turn
  await page.evaluate(() => { window.A.toggleTyping(); });
  await sleep(150);
  await page.type('#typedInput', 'I will call the bank on the number on my card.');
  await page.evaluate(() => window.A.sendTyped());
  await sleep(1800);
  console.log('after typed turn', await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { stage: c.stage, turn: c.turn, lastCaller: c.turns.filter(t => t.who === 'caller').slice(-1)[0].text, signsNamed: c.signsNamed, mode: S.getState().mode }; }));
  await page.screenshot({ path: '/scratch/work/shots3/v2_live_turn.png' });
  // microphone via MediaRecorder -> /api/stt -> /api/turn
  await page.evaluate(() => window.A.talkDown({ preventDefault(){} }));
  await sleep(900);
  await page.evaluate(() => window.A.talkUp({ preventDefault(){} }));
  await sleep(2200);
  console.log('after mic turn', await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); const p = c.turns.filter(t => t.who === 'player'); return { stage: c.stage, playerTurns: p.map(x => x.text), micOn: S.getState().micOn, mode: S.getState().mode }; }));
  await page.screenshot({ path: '/scratch/work/shots3/v2_live_mic.png' });
  console.log('errors', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('LIVE TEST FAILED', e); process.exit(1); });
