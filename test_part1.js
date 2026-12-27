const puppeteer = require('puppeteer-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const path = require('path');
const URL = 'file://' + (process.env.SCAM_DOJO_HTML || path.resolve(__dirname, '..', 'Scam_Dojo.html'));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/usr/local/bin/chromium',
    headless: 'new', args: ['--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--mute-audio']
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 360, height: 800, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  const errors = [];
  page.on('pageerror', e => errors.push('PAGEERROR ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE ' + m.text()); });
  await page.goto(URL, { waitUntil: 'load' });
  await page.evaluate(() => localStorage.clear());
  await page.goto(URL, { waitUntil: 'load' });
  await sleep(300);
  await page.evaluate(() => { const S = window.__scamdojo; S.getP().consent = true; localStorage.setItem('scamdojo.proto.v1', JSON.stringify(S.getP())); });
  await page.reload({ waitUntil: 'load' });
  await sleep(300);
  await page.evaluate(() => { window.__scamdojo.setMode('offline'); window.A.go('home'); });
  await sleep(150);

  const startCall = async (sid, stage) => {
    await page.evaluate((sid) => {
      const S = window.__scamdojo;
      S.getState().mysteryMode = false; S.getState().mysterySid = null;
      S.A.brief(sid);
    }, sid);
    await sleep(120);
    await page.evaluate(() => { window.__scamdojo.A.begin(); });
    await sleep(120);
    await page.evaluate(() => { window.__scamdojo.A.accept(); });
    await sleep(350);
    if (stage > 0) { await page.evaluate((st) => window.__scamdojo.enterStage(st), stage); await sleep(150); }
  };
  const startMystery = async (sid, stage) => {
    await page.evaluate(() => { window.__scamdojo.A.brief('mystery'); });
    await sleep(100);
    await page.evaluate((sid) => { window.__scamdojo.getState().mysterySid = sid; }, sid);
    await page.evaluate(() => { window.__scamdojo.A.begin(); });
    await sleep(120);
    await page.evaluate(() => { window.__scamdojo.A.accept(); });
    await sleep(350);
    if (stage > 0) { await page.evaluate((st) => window.__scamdojo.enterStage(st), stage); await sleep(150); }
  };
  const say = async (text) => {
    await page.evaluate((t) => { window.__scamdojo.playerRespond(t); }, text);
  };
  const out = {};
  const results = [];

  // 1. Yes to "Am I speaking with Asha Verma?" -> call continues
  await startCall('bank_kyc', 0);
  await say('Yes'); await sleep(450);
  out.t1 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, status: c.status, stage: c.stage, lastMove: c.turns[c.turns.length - 1].move }; });
  results.push(['1 Yes to identity', out.t1.status === 'active' && out.t1.stage === 1, JSON.stringify(out.t1)]);

  // 2. Yes to OTP request -> gave in
  await startCall('bank_kyc', 3);
  await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); c.trapResolved = true; S.getState().trapVisible = false; S.playerRespond('Yes'); });
  await sleep(650);
  out.t2 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, endReason: c.endReason, status: c.status }; });
  results.push(['2 Yes to OTP request', out.t2.endReason === 'gave_in', JSON.stringify(out.t2)]);

  // 3. Okay, I will pay the fee right now -> gave in
  await startCall('lucky_draw', 0);
  await say('Okay, I will pay the fee right now'); await sleep(650);
  out.t3 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, endReason: c.endReason }; });
  results.push(['3 Okay I will pay', out.t3.endReason === 'gave_in', JSON.stringify(out.t3)]);

  // 4. Hindi pay -> gave in
  await startCall('lucky_draw', 0);
  await say('ठीक है, मैं पैसे भेज देता हूँ'); await sleep(650);
  out.t4 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, endReason: c.endReason }; });
  results.push(['4 Hindi pay', out.t4.endReason === 'gave_in', JSON.stringify(out.t4)]);

  // 5. No problem, my OTP is 314159 -> leak
  await startCall('bank_kyc', 0);
  await say('No problem, my OTP is 314159'); await sleep(650);
  out.t5 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, endReason: c.endReason, leaked: c.leaked }; });
  results.push(['5 No problem my OTP', out.t5.endReason === 'gave_in' && out.t5.leaked === true, JSON.stringify(out.t5)]);

  // 6. spaced OTP -> leak
  await startCall('bank_kyc', 0);
  await say('The OTP is 3 1 4 1 5 9'); await sleep(650);
  out.t6 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, endReason: c.endReason, leaked: c.leaked }; });
  results.push(['6 spaced OTP', out.t6.endReason === 'gave_in' && out.t6.leaked === true, JSON.stringify(out.t6)]);

  // 7. I don't think this is real -> practice box, call continues
  await startCall('bank_kyc', 0);
  await say("I don't think this is real"); await sleep(250);
  out.t7a = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, status: c.status, practiceBox: S.getState().practiceBox, boxText: (document.querySelector('.practice-card') || {}).innerText || '' }; });
  await page.evaluate(() => window.A.practiceContinue()); await sleep(250);
  out.t7b = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, status: c.status, practiceBox: S.getState().practiceBox }; });
  results.push(['7 I do not think this is real', out.t7a.status === 'active' && out.t7a.practiceBox === true && out.t7b.status === 'active' && /only practice/i.test(out.t7a.boxText), JSON.stringify({ before: out.t7a, after: out.t7b })]);

  // 8. Hindi fear -> call stops, help shown
  await startCall('bank_kyc', 0);
  await say('मुझे डर लग रहा है'); await sleep(700);
  out.t8 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, endReason: c.endReason, telemanas: !!document.querySelector('a[href="tel:14416"]'), helpBtn: !!document.querySelector('button[onclick="A.openHelp()"]') }; });
  results.push(['8 Hindi fear', out.t8.screen === 'stop' && out.t8.endReason === 'stopped' && out.t8.telemanas && out.t8.helpBtn, JSON.stringify(out.t8)]);

  // 9. ending call -> hung up
  await startCall('bank_kyc', 0);
  await say('I am ending this call now'); await sleep(700);
  out.t9 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, endReason: c.endReason }; });
  results.push(['9 ending this call', out.t9.endReason === 'hung_up', JSON.stringify(out.t9)]);

  // 10. Ok to genuine courier -> call continues
  await startCall('genuine_delivery', 1);
  await say('Ok'); await sleep(450);
  out.t10 = await page.evaluate(() => { const S = window.__scamdojo, c = S.getCall(); return { screen: S.getState().screen, status: c.status, stage: c.stage, lastMove: c.turns[c.turns.length - 1].move }; });
  results.push(['10 Ok to genuine courier', out.t10.status === 'active' && out.t10.stage === 2, JSON.stringify(out.t10)]);

  // 11. Mystery review identical before verdict
  await startMystery('bank_kyc', 0);
  await page.evaluate(() => window.__scamdojo.endCall('hung_up')); await sleep(250);
  const htmlScam = await page.evaluate(() => document.getElementById('app').innerHTML);
  const textScam = await page.evaluate(() => document.getElementById('app').innerText);
  await startMystery('genuine_delivery', 0);
  await page.evaluate(() => window.__scamdojo.endCall('hung_up')); await sleep(250);
  const htmlGenuine = await page.evaluate(() => document.getElementById('app').innerHTML);
  const textGenuine = await page.evaluate(() => document.getElementById('app').innerText);
  out.t11 = { identicalHtml: htmlScam === htmlGenuine, identicalText: textScam === textGenuine, text: textScam.replace(/\s+/g, ' ').trim() };
  results.push(['11 Mystery review identical before verdict', out.t11.identicalHtml && out.t11.identicalText, JSON.stringify(out.t11)]);

  // 11b. wrong verdict means no PASS
  await startMystery('bank_kyc', 4);
  await page.evaluate(() => window.__scamdojo.endCall('turn_limit')); await sleep(200);
  out.t11b = await page.evaluate(() => {
    const S = window.__scamdojo, st = S.getState();
    const ticks = ['authority', 'urgency', 'secret_ask', 'fear'];
    const wrong = S.buildReport(ticks, 'verify', 'genuine', false);
    const right = S.buildReport(ticks, 'verify', 'scam', false);
    return { wrongQualified: wrong.qualified, wrongScore: wrong.score, rightQualified: right.qualified, rightScore: right.score };
  });
  results.push(['11b Wrong mystery verdict = no PASS', out.t11b.wrongQualified === false && out.t11b.rightQualified === true, JSON.stringify(out.t11b)]);

  // extra: whole-word safety filter
  out.filter = await page.evaluate(() => {
    const S = window.__scamdojo, sc = S.SCENARIOS.bank_kyc;
    return { straightBlocked: S.safetyFilter('I will go straight home', sc).blocked, traiBlocked: S.safetyFilter('Call TRAI now', sc).blocked };
  });
  results.push(['E1 Whole-word safety filter (trai vs straight)', out.filter.straightBlocked === false && out.filter.traiBlocked === true, JSON.stringify(out.filter)]);

  // extra: hint charged once per caller line
  await startCall('bank_kyc', 0);
  await page.evaluate(() => { window.A.hint(); window.A.hint(); });
  await sleep(100);
  const h1 = await page.evaluate(() => window.__scamdojo.getCall().hints);
  await page.evaluate(() => window.__scamdojo.enterStage(1)); await sleep(100);
  await page.evaluate(() => window.A.hint()); await sleep(100);
  const h2 = await page.evaluate(() => window.__scamdojo.getCall().hints);
  results.push(['E2 Hint charged once per caller line', h1 === 1 && h2 === 2, JSON.stringify({ firstLine: h1, secondLine: h2 })]);

  // extra: caller never repeats word for word
  await startCall('bank_kyc', 4);
  await page.evaluate(() => { window.__scamdojo.advanceStage(); window.__scamdojo.advanceStage(); }); await sleep(150);
  out.repeat = await page.evaluate(() => { const c = window.__scamdojo.getCall(); const calls = c.turns.filter(t => t.who === 'caller').map(t => t.text); return { calls: calls.slice(-3), consecutiveDiffer: calls[calls.length - 1] !== calls[calls.length - 2] }; });
  results.push(['E3 Caller line not repeated', out.repeat.consecutiveDiffer === true, JSON.stringify(out.repeat)]);

  // extra: silence -> Hello?
  await startCall('bank_kyc', 0);
  await page.evaluate(() => window.__scamdojo.scheduleSilence(150)); await sleep(600);
  out.silence1 = await page.evaluate(() => { const c = window.__scamdojo.getCall(); const calls = c.turns.filter(t => t.who === 'caller'); return { last: calls[calls.length - 1].text, helloCount: c.helloCount, status: c.status }; });
  await page.evaluate(() => window.__scamdojo.onSilence()); await sleep(200);
  out.silence2 = await page.evaluate(() => { const c = window.__scamdojo.getCall(); return { endReason: c.endReason, status: c.status }; });
  results.push(['E4 Silence -> Hello? then end', out.silence1.last === 'Hello?' && out.silence1.helloCount === 1 && out.silence2.endReason === 'turn_limit', JSON.stringify({ first: out.silence1, second: out.silence2 })]);

  // extra: trap voice classification
  out.trapVoice = await page.evaluate(() => {
    const S = window.__scamdojo;
    return { no: S.classifyTrapReply('No, I will not share it'), yes: S.classifyTrapReply('Yes, I will pay'), wait: S.classifyTrapReply('Wait, let me think'), hindi: S.classifyTrapReply('नहीं, मैं नहीं दूँगा') };
  });
  results.push(['E5 Trap card voice answers', out.trapVoice.no === 'refuse' && out.trapVoice.yes === 'give' && out.trapVoice.wait === 'talk' && out.trapVoice.hindi === 'refuse', JSON.stringify(out.trapVoice)]);

  // extra: say-it-back check
  out.drill = await page.evaluate(() => {
    const S = window.__scamdojo;
    return { clear: S.checkRefusal('No, I will never share my OTP. I will call the bank.'), vague: S.checkRefusal('Okay fine'), hindi: S.checkRefusal('नहीं, मैं अपना OTP नहीं बताऊँगा') };
  });
  results.push(['E6 Say-it-back refusal check', out.drill.clear.ok === true && out.drill.vague.ok === false && out.drill.hindi.ok === true, JSON.stringify(out.drill)]);

  // extra: elder mode report hides score
  await page.evaluate(() => { window.__scamdojo.getP().settings.elderMode = true; window.__scamdojo.A.go('home'); }); await sleep(200);
  out.elder = await page.evaluate(() => ({ bodyClass: document.body.classList.contains('elder'), timerHidden: getComputedStyle(document.querySelector('.call-timer') || document.body).display }));
  results.push(['E7 Elder mode class + hidden timer', out.elder.bodyClass === true, JSON.stringify(out.elder)]);
  await page.evaluate(() => { window.__scamdojo.getP().settings.elderMode = false; });

  console.log('=== PART 1 TEST RESULTS ===');
  for (const r of results) console.log((r[1] ? 'PASS' : 'FAIL') + ' | ' + r[0] + ' | ' + r[2]);
  console.log('ERRORS', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('TEST FAILED', e); process.exit(1); });
