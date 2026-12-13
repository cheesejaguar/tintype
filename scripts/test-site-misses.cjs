#!/usr/bin/env node
// Run with Node 22 and Playwright. All requests are intercepted, including
// fonts and images. Never submit a test correction to the public service.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require('playwright');

const site = path.join(__dirname, '../site');
const local = 'http://localhost:8000';
const receipt = 'tintype.misses.receipt.';
const config = {
  feedback_enabled: true, images_enabled: false, consent_version: '2026-12-12',
  max_bytes: 10000000, max_pixels: 50000000,
};
const original = {
  score: .15, verdict: 'likely-real', views: 6, second_opinion: true,
  name: 'not-a-report-field', logit: -2, unrelated: 'do not send',
};

async function test(browser) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', (err) => errors.push(err.message));
  page.setDefaultTimeout(4500);
  const $ = (selector) => page.locator(selector);
  const radio = (name) => $('input[name="label"][value="' + name + '"]');
  const input = $('#demo-file');
  const include = $('#feedback-image');
  const confirm = $('#feedback-confirm');
  const submit = $('#feedback-submit');
  const payload = await fs.readFile(path.join(site, 'assets/demo.png'));
  const photo = { name: 'sensitive-name.png', mimeType: 'image/png', buffer: payload };
  const scans = [];
  const reports = [];
  const deletes = [];
  let opens = 0;
  let data = original;
  let outcome = 202;
  let deleteStatus = 204;
  const stored = (id) => page.evaluate((key) => JSON.parse(localStorage.getItem(key)), receipt + id);
  const cors = {
    'Access-Control-Allow-Origin': local,
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Expose-Headers': 'Retry-After',
  };
  await page.route('**/*', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const urlPath = url.pathname;
    const json = (obj, status = 200) => route.fulfill({ status, headers: cors, json: obj });
    if (url.origin === local) {
      const file = path.resolve(site, '.' + (urlPath === '/' ? '/index.html' : urlPath));
      if (file.startsWith(site + path.sep)) return route.fulfill({ path: file });
      return route.abort();
    }
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers: cors });
    if (urlPath === '/health') return json({ version: '0.6.0', demo: { contributions: true, consent: '2026-12-12' } });
    if (urlPath === '/v1/detect') {
      scans.push(request.postDataBuffer().toString('latin1'));
      return json(data);
    }
    if (urlPath === '/v1/misses/config') {
      opens += 1;
      return json(config);
    }
    if (urlPath === '/v1/misses') {
      const headers = request.headers();
      const body = request.postDataBuffer();
      const withImage = headers['content-type'].startsWith('multipart/form-data');
      const form = withImage ? await new Response(body, { headers }).formData() : null;
      const report = JSON.parse(form ? form.get('report') : body.toString());
      const key = await stored(report.id);
      reports.push({ report, form, key, headers });
      if (outcome === 0) return route.abort();
      return json({ id: report.id, received: outcome === 202 }, outcome);
    }
    if (urlPath.endsWith('/delete')) {
      deletes.push({ urlPath, body: request.postDataJSON() });
      if (urlPath.startsWith('/v1/contributions/')) return json({ deleted: true });
      return route.fulfill({ status: deleteStatus, headers: cors });
    }
    errors.push('Unexpected request to ' + url.origin + urlPath);
    return route.abort();
  });

  await page.goto(local + '/#try');
  const scan = async () => {
    await input.setInputFiles(photo);
    await $('#demo-result').waitFor();
    assert.equal(await $('#feedback').isVisible(), false);
    assert.equal(await $('#report-toggle').isVisible(), true);
    await page.waitForFunction(() => document.getElementById('demo-preview').naturalWidth > 0);
  };
  const open = async () => {
    await $('#report-toggle').click();
    await page.waitForFunction(() => !document.getElementById('feedback-status').textContent.includes('Checking'));
  };
  const delivered = async () => {
    await submit.click();
    await $('#feedback').waitFor({ state: 'hidden' });
    assert.equal(await $('#report-toggle').isVisible(), false);
  };
  const rejected = async () => {
    await submit.click();
    await page.waitForFunction(() => !document.getElementById('feedback-fields').disabled &&
      document.getElementById('feedback-status').textContent.length > 0);
  };
  await page.evaluate(() => localStorage.setItem('tintype.contribute', JSON.stringify({ choice: 'yes', consent: '2026-12-12' })));
  await scan();
  assert.equal(opens, 0);
  assert.equal(reports.length, 0);
  assert.match(scans[0], /name="file"; filename="photo"/);
  assert.doesNotMatch(scans[0], /name="consent"|sensitive-name/);
  await open();
  assert.equal(await radio('real').isVisible(), false);
  assert.equal(await submit.isDisabled(), true);
  await radio('ai').check();
  assert.equal(await include.isVisible(), false);
  await $('#feedback-generator').selectOption('gemini');
  await delivered();
  const flag = reports.at(-1);
  assert.equal(flag.form, null);
  assert.equal(flag.key, null);
  assert.equal(flag.headers.referer, undefined);
  assert.equal(flag.headers.cookie, undefined);
  assert.match(flag.report.id, /^[a-f0-9]{32}$/);
  assert.deepEqual(flag.report, {
    id: flag.report.id, platform: 'web', model: '0.6.0', score: .15, verdict: 'real',
    label: 'ai', generator: 'gemini', views: 6, second_opinion: true,
  });

  config.images_enabled = true;
  config.consent_version = 'stale';
  await scan();
  await open();
  await radio('ai').check();
  assert.equal(await include.isVisible(), false);
  config.consent_version = '2026-12-12';
  for (const score of [.4, .6]) {
    data = { ...original, score, verdict: score > .5 ? 'ai-generated' : 'likely-real' };
    await scan();
    await open();
    await radio(score > .5 ? 'real' : 'ai').check();
    assert.equal(await include.isVisible(), false);
  }
  data = { ...original, model_version: '1.2.0', verdict: 'ai-generated', score: .94, jpeg_quality: 100 };
  await scan();
  await open();
  await radio('real').check();
  await include.check();
  assert.equal(await submit.isDisabled(), true);
  await confirm.check();
  assert.equal(await submit.isDisabled(), false);
  await $('#feedback-cancel').click();
  await open();
  assert.equal(await include.isChecked(), false);
  assert.equal(await confirm.isChecked(), false);
  assert.equal(await submit.isDisabled(), true);
  await radio('real').check();
  await include.check();
  await confirm.check();
  await radio('edited').check();
  assert.equal(await include.isChecked(), false);
  assert.equal(await include.isVisible(), false);
  await delivered();
  assert.equal(reports.at(-1).form, null);
  assert.equal(reports.at(-1).report.label, 'edited');
  assert.equal(reports.at(-1).report.generator, undefined);

  // A previously enabled pilot can close while the form is open.
  await scan();
  await open();
  await radio('real').check();
  await include.check();
  await confirm.check();
  config.images_enabled = false;
  await rejected();
  assert.equal(reports.length, 2);
  assert.equal(await include.isVisible(), false);
  assert.equal(await include.isChecked(), false);
  config.images_enabled = true;

  data = { ...original, model_version: '1.2.0' };
  await scan();
  await open();
  await radio('ai').check();
  await include.check();
  await confirm.check();
  assert.equal(reports.length, 2);
  for (const width of [320, 390, 1280]) {
    await page.setViewportSize({ width, height: 920 });
    const layout = await $('#feedback').evaluate((form) => ({
      right: form.getBoundingClientRect().right, overflow: form.scrollWidth - form.clientWidth,
    }));
    assert.ok(layout.right <= width && layout.overflow <= 1, 'Report fits at ' + width);
  }
  await delivered();
  const image = reports.at(-1);
  const record = image.report;
  assert.equal(record.model, '1.2.0');
  assert.equal(record.creator && record.permission && record.us_adult, true);
  assert.equal(record.consent_version, '2026-12-12');
  assert.match(record.token, /^[0-9a-f]{64}$/);
  assert.equal(image.key.token, record.token);
  assert.deepEqual([...image.form.keys()], ['report', 'image']);
  assert.equal(image.form.get('image').name, 'photo');
  assert.ok(Buffer.from(await image.form.get('image').arrayBuffer()).equals(payload));
  config.feedback_enabled = false;
  await page.reload();
  await $('#contribute summary').click();
  const remove = $('#receipts-list button').first();
  deleteStatus = 503;
  await remove.click();
  await page.waitForFunction(() => document.getElementById('receipts-status').textContent.includes('try again'));
  assert.equal((await stored(record.id)).token, record.token);
  deleteStatus = 204;
  await remove.click();
  await remove.waitFor({ state: 'hidden' });
  assert.deepEqual(deletes.at(-1), { urlPath: '/v1/misses/' + record.id + '/delete', body: { token: record.token } });
  assert.equal(await stored(record.id), null);

  await scan();
  await open();
  await radio('ai').check();
  assert.equal(await submit.isDisabled(), true);
  assert.equal(await include.isVisible(), false);
  config.feedback_enabled = true;
  await scan();
  await open();
  await radio('ai').check();
  for (const status of [400, 413, 429, 503]) {
    outcome = status;
    await rejected();
    assert.equal(reports.at(-1).form, null);
  }
  await include.check();
  await confirm.check();
  outcome = 0;
  await rejected();
  const lost = reports.at(-1).report;
  assert.equal((await stored(lost.id)).token, lost.token);
  outcome = 202;
  await delivered();
  assert.deepEqual(reports.at(-1).report, lost);

  const legacy = { id: '20261201-' + 'a'.repeat(32), day: '2026-12-01', token: 'b'.repeat(32) };
  await page.evaluate((r) => localStorage.setItem('tintype.receipts', JSON.stringify([r])), legacy);
  await page.reload();
  if (await $('#contribute').getAttribute('open') === null) await $('#contribute summary').click();
  await $('#receipts-clear').click();
  await remove.waitFor({ state: 'hidden' });
  assert.deepEqual(deletes.at(-1), { urlPath: '/v1/contributions/' + legacy.id + '/delete', body: { token: legacy.token } });
  await page.evaluate(() => { Storage.prototype.setItem = () => { throw new Error('No storage'); }; });
  await scan();
  await open();
  await radio('ai').check();
  await include.check();
  await confirm.check();
  const before = reports.length;
  await rejected();
  assert.equal(reports.length, before);
  await include.uncheck();
  await delivered();
  assert.equal(reports.at(-1).form, null);
  assert.deepEqual(errors, []);
  console.log('Passed checker, correction, consent, blocked storage, retries, withdrawal and mobile layout checks.');
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.TINTYPE_CHROMIUM });
  try {
    await test(browser);
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
