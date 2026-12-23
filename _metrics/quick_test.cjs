// First-screen trial, with local HTML and a simulated collector. No external requests.
'use strict';
const { chromium } = require('playwright');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const assert = require('node:assert/strict');
const html = readFileSync(join(__dirname, '..', 'index.html'), 'utf8');
const home = 'https://jeffliu05042.github.io/research-chart-lab/';
const collector = 'https://huatudlc.online/chart-lab/v1/event';

async function check(browser, width, height) {
  const ctx = await browser.newContext({
    viewport:{ width, height }, reducedMotion:'reduce', serviceWorkers:'block',
    isMobile:width < 700, hasTouch:width < 700,
  });
  const actions = [], errors = [];
  await ctx.route('**/*', async route => {
    const req = route.request();
    if (req.url().startsWith(home+'?')) return route.fulfill({contentType:'text/html',body:html});
    if (req.url() !== collector) {
      errors.push('unexpected request');
      return route.abort();
    }
    const event = req.postDataJSON();
    if (Object.keys(event).sort().join(',') !== 'action,channel,id' ||
        event.channel !== 'xueqiu' || req.headers().referer || req.headers().cookie ||
        !/^[a-f0-9]{32}$/.test(event.id)) errors.push('unexpected telemetry');
    actions.push(event.action);
    return route.fulfill({status:204,headers:{'Access-Control-Allow-Origin':new URL(home).origin}});
  });
  try {
    const p = await ctx.newPage();
    p.setDefaultTimeout(5000);
    p.on('pageerror', err => errors.push(err.message));
    const results = () => p.locator('.kpi b').allInnerTexts();
    const contents = () => p.locator('#stock,#basis,.source,.notes,.summary')
      .evaluateAll(els=>els.map(el=>el.outerHTML));
    const checkEvents = async expected => {
      await p.waitForLoadState('networkidle');
      assert.deepEqual(errors, []);
      assert.deepEqual(actions, expected);
    };
    await p.goto(home+'?src=xueqiu');
    const primary = p.locator('#quick button[type=submit]');
    const spot = p.locator('#q-spot');
    const initial = await contents();
    const original = await p.inputValue('#paste');
    const box = await primary.boundingBox();
    assert.ok(box.y + box.height <= height && box.height >= 44, 'visible primary action');
    assert.equal(await p.locator('#try').getAttribute('open'), null);
    assert.equal(await spot.inputValue(),'3440');
    await checkEvents(['visit']);
    for (const text of ['41\n42', '41\t42', '41\r\n42\r\n']) {
      const pasted = await spot.evaluate((el, raw) => {
        const data = new DataTransfer();
        data.setData('text/plain', raw);
        return el.dispatchEvent(new ClipboardEvent('paste', {clipboardData:data, cancelable:true}));
      }, text);
      assert.equal(pasted, false);
      assert.match(await p.innerText('#quick-status'), /只能粘贴一个数字/);
      assert.equal(await spot.inputValue(),'3440');
    }
    await primary.click();
    await spot.fill('3440.00');
    await spot.press('Enter');
    for (const value of ['', '-1', '100000', '3,500', '=2+3', '5.001', '3e4']) {
      await spot.fill(value);
      await primary.click();
      assert.equal(await spot.getAttribute('aria-invalid'), 'true');
      assert.deepEqual(await contents(), initial);
    }
    await spot.fill('3390');
    await checkEvents(['visit']);
    await spot.press('Enter');
    assert.deepEqual(await results(), ['410','30']);
    assert.equal(await p.inputValue('#paste'), original.replace('3440\t3360','3390\t3360'));
    assert.match(await p.innerText('#quick-status'), /80 → 30/);
    assert.match(await p.innerText('#headline'), /基差减少 10/);
    assert.match(await p.innerText('#review'), /3,390.*3,360.*30/);
    assert.match(await p.getAttribute('#basis svg', 'aria-label'), /70、30元/);
    assert.equal(await p.locator('.chart svg').count(),2);
    if (width < 691) {
      const first = await p.locator('#basis').boundingBox();
      assert.ok(first.y >= 0 && first.y + first.height <= height + 1, 'price result visible');
      assert.ok(first.y < (await p.locator('#stock').boundingBox()).y);
    }
    await checkEvents(['visit','used']);
    await p.fill('#q-stock','399.01');
    await p.click('#second');
    assert.equal(await p.inputValue('#q-stock'),'398');
    await p.fill('#q-futures','3495');
    await primary.click();
    assert.deepEqual(await results(), ['398','-75']);
    assert.match(await p.innerText('#basis .kpi span'), /上周五.*−105/);
    await p.click('#first');
    assert.equal(await p.inputValue('#q-stock'),'399.01');
    await primary.click();
    assert.deepEqual(await results(),['399.01','30']);
    await p.click('#try summary');
    await p.fill('#paste','invalid');
    await p.click('#try summary');
    await p.fill('#q-stock','400');
    await primary.click();
    assert.match(await p.innerText('#quick-status'), /未提交/);
    assert.equal(await p.inputValue('#paste'),'invalid');
    await p.click('#try summary');
    assert.ok(await p.isVisible('#draft-warning'));
    await p.fill('#paste',original.replace('422','411'));
    assert.ok(await p.isVisible('#draft-warning'));
    assert.match(await p.innerText('#apply'), /替换周五草稿/);
    await p.click('#undo-paste');
    await p.click('#try summary');
    assert.equal(await p.inputValue('#q-stock'), '400');
    await primary.click();
    assert.deepEqual(await results(),['400','30']);
    await p.click('#reset-data');
    assert.deepEqual(await results(),['410','80']);
    assert.equal(await p.inputValue('#paste'),original);
    await checkEvents(['visit','used','opened']);
    await p.click('#try summary');
    assert.equal(await p.isVisible('#draft-warning'), false);
    await p.click('#try summary');
    await p.click('.summary a');
    assert.equal(await p.locator('#ask a').first().getAttribute('href'),
      'https://www.xueqiu.com/3159564493/421381673');
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await checkEvents(['visit','used','opened']);
    console.log('PASS quick trial, first screen, privacy, draft, reset and reply',width,height);
  } finally { await ctx.close(); }
}
(async()=>{
  const browser = await chromium.launch();
  try {
    for (const [w,h] of [[320,568],[390,844],[768,1024],[1280,800]]) await check(browser,w,h);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
