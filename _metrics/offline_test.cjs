'use strict';
// Run with "node _metrics/offline_test.cjs" from the project root
// or set NODE_PATH to a local node_modules containing Playwright.
// No server, real site, telemetry, screenshots or persistent browser profile.
const { join } = require('node:path');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');
const { chromium } = require(require.resolve('playwright', {
  paths: [__dirname, process.cwd(), join(process.cwd(), 'frontend')],
}));
const source = pathToFileURL(join(__dirname, '..', 'index.html')).href;
const viewports = [320, 375, 390, 690, 800, 1280];
const synthetic = Array.from({ length: 10 }, (_, i) =>
  [210.25 + i, 9751.12 + i, 9802.45 + i * 2].map(n => n.toFixed(2)).join('\t')
).join('\n');

// Independent numeric comparison for the test oracle only. Do not use an
// Apply click or creation of a new array as proof of non-sample usage.
const numericRows = text => text.trim().split(/\r?\n/).map(line =>
  line.trim().split(/\t|[ ，,]+/).map(Number)
);
function isSample(text, original) {
  const rows = numericRows(text);
  return rows.length === original.length && rows.every((row, i) =>
    row.length === 3 && row.every((value, j) => value === original[i][j])
  );
}

async function check(browser, width) {
  const context = await browser.newContext({
    viewport: { width, height: 880 }, isMobile: width <= 690, hasTouch: width <= 690,
    reducedMotion: 'reduce', offline: true, serviceWorkers: 'block',
  });
  try {
    // Allow just the local document. Deny even attempted network requests;
    // also watch APIs that might otherwise be hidden by CSP or offline mode.
    const attempted = [], errors = [];
    await context.route('**/*', route => {
      if (route.request().url() === source) return route.continue();
      return route.abort('blockedbyclient');
    });
    context.on('request', request => {
      if (request.url() !== source) attempted.push(request.resourceType());
    });
    await context.addInitScript(() => {
      window.blockedCalls = [];
      for (const [target, name] of [
        [window, 'fetch'], [navigator, 'sendBeacon'], [XMLHttpRequest.prototype, 'send'],
        [window, 'WebSocket'], [window, 'EventSource'], [window, 'WebTransport'],
      ]) {
        if (typeof target[name] === 'function') target[name] = function () {
          window.blockedCalls.push(name);
          throw new Error('Network forbidden in offline smoke test');
        };
      }
      addEventListener('securitypolicyviolation', e => window.blockedCalls.push(e.violatedDirective));
    });
    const page = await context.newPage();
    page.setDefaultTimeout(4500);
    page.on('pageerror', e => errors.push(e.name));
    await page.goto(source);
    const text = sel => page.locator(sel).innerText();
    const kpis = () => page.locator('.kpi b').allInnerTexts();
    // Validation feedback now shares the grid with the charts. Snapshot all outputs separately.
    const outputs = () => page.locator('#stock, #basis, .summary, .source, .notes')
      .evaluateAll(nodes => nodes.map(node => node.outerHTML));
    const submit = async input => {
      await page.locator('#paste').fill(input);
      await page.locator('#apply').click();
    };
    async function layout(stage) {
      const metrics = await page.evaluate(() => {
        const boxes = ['#stock .chart svg', '#basis .chart svg', '.cta', '#try', '#apply', '#reset-data']
          .map(sel => document.querySelector(sel)).filter(el => el.getClientRects().length)
          .map(el => el.getBoundingClientRect());
        return {
          viewport: innerWidth, scroll: document.documentElement.scrollWidth,
          inside: boxes.every(r => r.left >= -1 && r.right <= innerWidth + 1 && r.width > 0 && r.height > 0),
          stacked: boxes[1].top >= boxes[0].bottom,
          valid: [...document.querySelectorAll('.chart svg polyline')].every(el =>
            el.points.length === 5 && !/NaN|Infinity/.test(el.getAttribute('points'))),
        };
      });
      assert.equal(metrics.viewport, width, stage);
      assert.ok(metrics.scroll <= width && metrics.inside && metrics.valid, stage + ': ' + JSON.stringify(metrics));
      if (width <= 690) assert.ok(metrics.stacked, 'charts must stack on phones');
      assert.equal(await page.locator('.chart svg').count(), 2);
    }
    async function privateCheck() {
      assert.equal(page.url(), source);
      assert.deepEqual(attempted, [], 'unexpected resource request');
      assert.deepEqual(await page.evaluate(() => window.blockedCalls), [], 'outbound attempt');
      assert.deepEqual(errors, [], 'uncaught page error');
      assert.equal(await page.evaluate(() => [...document.links].some(a =>
        /9751|9802|9751%2[Ee]|%09|%0[Aa]/.test(a.href))), false, 'data in link');
    }
    const original = await page.locator('#paste').inputValue();
    const sample = numericRows(original);
    assert.equal(sample.length, 10);
    assert.ok(sample.every(row => row.length === 3 && row.every(Number.isFinite)));
    const note = await text('#note');
    assert.deepEqual(await kpis(), ['410', '80']);
    await layout('initial');
    await page.locator('#second').click();
    assert.deepEqual(await kpis(), ['398', '25']);
    assert.equal(await text('#note'), note);
    assert.equal(await page.locator('.chart polyline').count(), 4);
    await page.locator('#data button').nth(2).click();
    assert.match(await text('#stock .readout'), /周三.*403.*416/);
    assert.match(await text('#basis .readout'), /周三.*3,445.*3,385.*60/);
    for (const target of ['stock', 'basis']) {
      await page.locator('[data-target="' + target + '"]').click();
      assert.equal(await page.evaluate(() => document.activeElement.id), target);
    }
    await page.locator('#try summary').click();
    await layout('expanded');
    const equivalent = sample.map(row => row.map(n => n.toFixed(2)).join('，')).join('\r\n');
    for (const input of [original, equivalent]) {
      assert.ok(isSample(input, sample));
      await submit(input);
      assert.deepEqual(await kpis(), ['398', '25']);
    }
    const malformed = [
      '', original.split('\n').slice(0, 9).join('\n'), '库存\t现货\t期货\n' + original,
      ...['1\t2', '1,,2,3', '1， ，2，3', '1\t2\t3\t', '\t1\t2\t3', '1\t2\t3\t4', '1\t\t3', '1\t-2\t3', '1\t2.333\t3',
        '100000\t2\t3', '1\t=7+1\t3'].map(bad => original.replace(/^[^\n]+/, bad)),
    ];
    for (const input of malformed) {
      const before = await outputs();
      assert.equal(before.length, 5);
      await submit(input);
      assert.match(await text('#result'), /需要|请|有误|不合法|格式/);
      assert.deepEqual(await outputs(), before,
        'invalid input changed the previous charts');
    }
    const oneChange = original.replace(/^422\t/, '422.01\t');
    assert.ok(!isSample(oneChange, sample));
    await submit(oneChange);
    await page.locator('#first').click();
    assert.match(await text('#data'), /422\.01/);
    await submit(synthetic);
    assert.ok(!isSample(synthetic, sample));
    assert.deepEqual(await kpis(), ['219.25', '-60.33']);
    assert.match(await text('#basis .readout'), /9,760\.12.*9,820\.45.*-60\.33/);
    assert.match(await text('#stock .kpi span'), /\+5/);
    assert.match(await text('#basis .kpi span'), /[−-]5/);
    assert.notEqual(await text('#note'), note);
    await layout('custom');
    await submit(synthetic);
    assert.deepEqual(await kpis(), ['219.25', '-60.33']);
    await submit('bad');
    assert.deepEqual(await kpis(), ['219.25', '-60.33']);
    await privateCheck();
    await page.locator('#reset-data').click();
    assert.deepEqual(await kpis(), ['410', '80']);
    assert.equal(await text('#note'), note);
    assert.equal(await page.locator('#paste').inputValue(), original);
    await submit(Array(10).fill('0\t0\t0').join('\n'));
    assert.deepEqual(await kpis(), ['0', '0']);
    await layout('flat');
    await submit(synthetic);
    await privateCheck();
    await page.click('#try summary');
    assert.equal(await page.inputValue('#q-spot'), '9760.12');
    await page.fill('#q-spot', '9850');
    await page.press('#q-spot', 'Enter');
    assert.deepEqual(await kpis(), ['219.25', '29.55']);
    const rows = numericRows(await page.inputValue('#paste'));
    const expected = numericRows(synthetic);
    expected[9][1] = 9850;
    assert.deepEqual(rows, expected);
    await privateCheck();
    await page.reload();
    assert.equal(await page.locator('#paste').inputValue(), original);
    assert.deepEqual(await kpis(), ['410', '80']);
    await privateCheck();
    console.log('PASS ' + width + 'px — samples, ' + malformed.length +
      ' invalid tables, changed data, chart links, reset, reload, no outbound attempts');
  } finally { await context.close(); }
}
(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    for (let i = 0; i < viewports.length; i += 3) {
      const checked = await Promise.allSettled(viewports.slice(i, i + 3).map(w => check(browser, w)));
      for (const [j, result] of checked.entries()) {
        if (result.status === 'rejected') {
          console.error('FAIL ' + viewports[i + j] + 'px', result.reason);
          process.exitCode = 1;
        }
      }
    }
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
