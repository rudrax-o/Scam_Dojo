const puppeteer = require('puppeteer-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const path = require('path');
const URL = 'file://' + (process.env.SCAM_DOJO_HTML || path.resolve(__dirname, '..', 'Scam_Dojo.html'));
(async () => {
  const browser = await puppeteer.launch({ executablePath: '/usr/local/bin/chromium', headless: 'new', args: ['--no-sandbox','--disable-gpu','--hide-scrollbars','--mute-audio'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 360, height: 800, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  const errors = []; page.on('pageerror', e => errors.push(e.message)); page.on('console', m => { if (m.type()==='error') errors.push(m.text()); });
  await page.goto(URL, { waitUntil: 'load' });
  await page.evaluate(() => localStorage.clear());
  await page.goto(URL, { waitUntil: 'load' }); await sleep(300);
  await page.evaluate(() => { const S = window.__scamdojo; S.getP().consent = true; localStorage.setItem('scamdojo.proto.v1', JSON.stringify(S.getP())); });
  await page.reload({ waitUntil: 'load' }); await sleep(300);
  await page.evaluate(() => { window.__scamdojo.setMode('offline'); window.A.go('home'); }); await sleep(150);

  const out = {};
  // elder mode: timer hidden in call
  await page.evaluate(() => { window.__scamdojo.getP().settings.elderMode = true; window.A.go('home'); });
  await sleep(300);
  await page.evaluate(() => { window.A.brief('bank_kyc'); }); await sleep(120);
  await page.evaluate(() => window.A.begin()); await sleep(120);
  await page.evaluate(() => window.A.accept()); await sleep(400);
  out.timer = await page.evaluate(() => { const el = document.querySelector('.call-timer'); return el ? getComputedStyle(el).display : 'no-timer'; });
  await page.evaluate(() => window.__scamdojo.endCall('hung_up')); await sleep(200);
  await page.evaluate(() => window.A.finishDebrief(true)); await sleep(400);
  out.elderReport = await page.evaluate(() => ({ scoreRing: !!document.querySelector('.score-ring'), parts: !!document.querySelector('.part-row'), text: document.querySelector('.screen').innerText.replace(/\s+/g,' ').slice(0, 260) }));
  await page.screenshot({ path: '/scratch/work/shots3/v2_elder_report.png' });

  // say-it-back drill
  await page.evaluate(() => { window.__scamdojo.getP().settings.elderMode = false; window.A.startDrill(); }); await sleep(200);
  out.drillScreen = await page.evaluate(() => window.__scamdojo.getState().screen);
  await page.evaluate(() => { document.getElementById('drillInput').value = 'No, I will never share my OTP. I will call the bank.'; window.A.drillTyped(); }); await sleep(250);
  out.drill = await page.evaluate(() => ({ ok: window.__scamdojo.getState().drill.ok, text: document.querySelector('.screen').innerText.replace(/\s+/g,' ').slice(0, 300) }));
  await page.screenshot({ path: '/scratch/work/shots3/v2_drill.png' });
  await page.evaluate(() => window.A.drillBack()); await sleep(200);

  // challenge link
  await page.evaluate(() => window.A.challenge()); await sleep(200);
  out.link = await page.evaluate(() => { const l = window.__scamdojo.getState().challengeLink; const u = new URL(l); const p = new URLSearchParams(u.hash.slice(1)); return { link: l, keys: [...p.keys()].sort(), c: p.get('c'), d: p.get('d'), s: p.get('s') }; });
  await page.evaluate(() => window.A.closeChallengeLink()); await sleep(100);
  out.parse = await page.evaluate(() => { location.hash = '#c=bank_kyc&d=hard&s=80'; window.__scamdojo.parseChallenge(); const c = window.__scamdojo.getState().challenge; return c; });
  await page.evaluate(() => { window.A.startChallenge(); }); await sleep(200);
  out.challengeStart = await page.evaluate(() => ({ screen: window.__scamdojo.getState().screen, sid: window.__scamdojo.getState().briefingId, diff: window.__scamdojo.getP().difficulty, banner: document.body.innerText.includes('Target: beat 80') }));
  await page.screenshot({ path: '/scratch/work/shots3/v2_challenge_brief.png' });

  // elder read aloud marker
  await page.evaluate(() => { window.__scamdojo.getP().settings.elderMode = true; window.__scamdojo.getState().lastSpokenKey = ''; window.A.go('home'); }); await sleep(700);
  out.elderRead = await page.evaluate(() => window.__scamdojo.getState().lastSpokenKey);

  console.log('=== PART 3 TEST RESULTS ===');
  console.log((out.timer === 'none' ? 'PASS' : 'FAIL') + ' | Elder mode hides timer | ' + JSON.stringify(out.timer));
  console.log((out.elderReport.scoreRing === false && out.elderReport.parts === false ? 'PASS' : 'FAIL') + ' | Elder report has no score/parts | ' + JSON.stringify(out.elderReport));
  console.log((out.drillScreen === 'drill' && out.drill.ok === true ? 'PASS' : 'FAIL') + ' | Say-it-back drill | ' + JSON.stringify(out.drill));
  console.log((out.link.keys.join(',') === 'c,d,s' ? 'PASS' : 'FAIL') + ' | Challenge link has only c,d,s | ' + JSON.stringify(out.link));
  console.log((out.parse && out.parse.sid === 'bank_kyc' && out.parse.diff === 'hard' && out.parse.score === 80 ? 'PASS' : 'FAIL') + ' | Challenge link parses | ' + JSON.stringify(out.parse));
  console.log((out.challengeStart.screen === 'briefing' && out.challengeStart.diff === 'hard' && out.challengeStart.banner ? 'PASS' : 'FAIL') + ' | Challenge opens same call | ' + JSON.stringify(out.challengeStart));
  console.log((out.elderRead.startsWith('home:') ? 'PASS' : 'FAIL') + ' | Elder instructions read marker | ' + JSON.stringify(out.elderRead));
  console.log('ERRORS', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('TEST FAILED', e); process.exit(1); });
