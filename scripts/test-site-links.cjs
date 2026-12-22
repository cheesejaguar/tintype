#!/usr/bin/env node
// Local synthetic checks for both deployments. Intercept every resource before
// opening either origin. Never send test files, reports or receipts to a service.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require('playwright');

const site = path.resolve(__dirname, '../site');
const publicSite = 'https://tintype.ai/';
const legacy = 'https://cheesejaguar.github.io/tintype/';
const check = publicSite + 'check';

async function test(browser) {
  const page = await browser.newPage({ reducedMotion: 'reduce', serviceWorkers: 'block' });
  const $ = (selector) => page.locator(selector);
  const errors = [];
  const traffic = [];
  const positive = { score: .87, verdict: 'ai-generated', views: 6 };
  let detection = positive;
  let scanFailure;
  let delayedScan;
  let stylesReady;
  let lensReady;
  let healthReady;
  let checkerScripts;
  await page.clock.install();
  page.setDefaultTimeout(5000);
  page.on('pageerror', (e) => errors.push(e.message));
  await page.addInitScript(() => {
    window.shared = [];
    Object.defineProperty(navigator, 'share', { configurable: true, writable: true,
      value: async (payload) => window.shared.push(payload) });
    Object.defineProperty(navigator, 'clipboard', { configurable: true,
      value: { writeText: async (text) => window.shared.push(text) } });
  });

  await page.route('**/*', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const root = [publicSite, legacy].find((prefix) => url.href.startsWith(prefix));
    if (root && request.method() === 'GET') {
      const relative = url.pathname.slice(new URL(root).pathname.length);
      if (relative === 'site.js') checkerScripts++;
      if (relative.endsWith('.css')) await stylesReady.promise;
      if (relative === 'lens.js') await lensReady.promise;
      const file = path.resolve(site, relative || 'index.html');
      if (file.startsWith(site + path.sep)) return route.fulfill({ path: file });
    }
    const headers = {
      'Access-Control-Allow-Origin': new URL(page.url()).origin,
      'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    traffic.push(url.href);
    if (request.headers().referer || request.headers().cookie) errors.push('Leaked cross-site state');
    const json = (value, status = 200) => route.fulfill({ headers, status, json: value });
    if (url.pathname === '/health') {
      await healthReady.promise;
      return json({ version: '0.6.0' });
    }
    if (url.pathname === '/v1/detect') {
      const body = request.postDataBuffer();
      if (request.method() !== 'POST' || !body?.includes(photo.buffer) ||
          !body.includes('filename="photo"') || body.includes(photo.name)) {
        errors.push('Expected original bytes with a generic filename');
      }
      if (scanFailure === 'reset') return route.abort('connectionreset');
      if (scanFailure === 'timeout' || scanFailure === 'delayed') {
        delayedScan = () => json(detection);
        return;
      }
      if (scanFailure === 503) return json({ error: { code: 'busy' } }, 503);
      if (scanFailure === 500) return json({ error: { message: {} } }, 500);
      if (scanFailure === 429) return json({ error: { limit: 'global_daily' } }, 429);
      headers['Access-Control-Expose-Headers'] = 'RateLimit, RateLimit-Policy';
      headers.RateLimit = '"ip-short";r=4;t=600, "ip-daily";r=10;t=3600';
      headers['RateLimit-Policy'] = '"ip-short";q=30;w=600, "ip-daily";q=200;w=86400';
      return json(detection);
    }
    if (url.pathname === '/v1/misses/config') return json({
      feedback_enabled: true, images_enabled: true, consent_version: '2026-12-12',
      max_bytes: 10000000, max_pixels: 50000000,
    });
    if (url.pathname === '/v1/misses') {
      if (!request.headers()['content-type']?.startsWith('application/json')) return route.abort();
      return json({ id: request.postDataJSON().id, received: true }, 202);
    }
    if (url.pathname.endsWith('/delete')) return json({ deleted: true });
    errors.push('Unexpected request: ' + url.href);
    return route.abort();
  });

  const photo = { name: 'private.png', mimeType: 'image/png',
    buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64') };
  for (const [root, width] of [[publicSite, 320], [legacy, 1280]]) {
    traffic.length = 0;
    checkerScripts = 0;
    stylesReady = Promise.withResolvers();
    lensReady = Promise.withResolvers();
    healthReady = Promise.withResolvers();
    await page.setViewportSize({ width, height: width === 320 ? 568 : 820 });
    await page.emulateMedia({ reducedMotion: root === publicSite ? 'no-preference' : 'reduce' });
    // Warm the server even while styles are loading. Neither the decorative
    // script nor a slow health response should delay a scan.
    const waking = page.waitForRequest('**/health');
    await page.goto(root + '?private=discard#try', { waitUntil: 'commit' });
    await waking;
    stylesReady.resolve();
    await $('#demo-file:enabled').waitFor({ state: 'attached' });
    const attrs = await $('#demo').evaluate((el) => ({ ...el.dataset }));
    const { endpoint, misses, brandedEndpoint, brandedMisses } = attrs;
    assert.notEqual(brandedEndpoint, endpoint);
    assert.notEqual(brandedMisses, misses);
    const [scan, reports] = root === publicSite ? [brandedEndpoint, brandedMisses] : [endpoint, misses];
    assert.match(scan, /^https:\/\/[a-z0-9.-]+\.run\.app\/v1\/detect$/);
    assert.match(reports, /^https:\/\/[a-z0-9.-]+\.run\.app\/v1\/misses$/);
    await page.evaluate(() => {
      const frame = document.getElementById('frame');
      const observer = new MutationObserver(() => {
        if (frame.dataset.state !== 'result') return;
        observer.disconnect();
        const gauge = document.getElementById('demo-gauge');
        window.firstResult = {
          score: gauge.style.getPropertyValue('--score'),
          markTransition: getComputedStyle(gauge.querySelector('.gauge-mark')).transitionDuration,
          previewTransition: getComputedStyle(document.getElementById('demo-preview')).transitionDuration,
        };
      });
      observer.observe(frame, { attributes: true, attributeFilter: ['data-state'] });
    });
    await $('#demo-file').setInputFiles(photo);
    await $('#demo-result').waitFor();
    assert.deepEqual(await page.evaluate(() => window.firstResult), {
      score: String(positive.score), markTransition: '0s', previewTransition: '0s',
    });
    lensReady.resolve();
    healthReady.resolve();
    await page.waitForLoadState('domcontentloaded');
    assert.equal(checkerScripts, 1, 'the early preload should be reused');
    assert.equal(await $('#demo-verdict').textContent(), 'Flagged: likely AI-generated');
    await page.waitForFunction(() => document.getElementById('demo-preview').naturalWidth === 1);
    const share = $('#share-checker');
    await share.press('Enter');
    assert.deepEqual(await page.evaluate(() => window.shared), [{ title: 'Tintype AI Image Detector', url: check }]);
    await page.evaluate(() => {
      navigator.share = async () => { throw new DOMException('Dismissed', 'AbortError'); };
    });
    await share.press('Space');
    assert.equal(await $('#share-status').textContent(), '');
    assert.equal(await page.evaluate(() => window.shared.length), 1);
    await page.evaluate(() => { navigator.share = undefined; });
    await share.click();
    assert.equal(await page.evaluate(() => window.shared[1]), check);
    await page.evaluate(() => { navigator.clipboard.writeText = async () => { throw new Error('Denied'); }; });
    await share.click();
    assert.ok((await $('#share-status').textContent()).includes(check));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    assert.deepEqual(traffic, [new URL('/health', scan).href, scan]);
    await $('#report-toggle').click();
    await $('input[name="label"][value="real"]').check();
    await page.waitForFunction(() => !document.getElementById('feedback-submit').disabled);
    assert.equal(await $('#feedback-image').isVisible(), false);
    await $('#feedback-submit').click();
    await $('#feedback').waitFor({ state: 'hidden' });
    assert.deepEqual(traffic.slice(2), [reports + '/config', reports]);
    assert.equal(await $('.check-facts a[href="https://tintype.ai/play"]').count(), 1);

    // A displayed zero can be rounded. The verdict always uses the unrounded response.
    for (const score of [0, .0004, .15, .5]) {
      if (score === 0) await $('#try').evaluate((section) => section.scrollIntoView());
      detection = { score, verdict: 'likely-real', views: 6 };
      await $('#demo-file').setInputFiles(photo);
      await $('#demo-result').waitFor();
      assert.equal(await $('#demo-verdict').textContent(), 'No AI detected');
      assert.equal(await $('#demo-announce').textContent(), 'No AI detected. Score ' + score.toFixed(3) + '.');
      assert.match(await $('#demo-explain').textContent(), /doesn’t prove the image is real/);
      assert.equal(await page.evaluate(() => document.activeElement.id), 'demo-verdict');
      if (score === 0) {
        const inView = await page.evaluate(() =>
          document.getElementById('demo-verdict').getBoundingClientRect().top >= 0 &&
          document.getElementById('demo-score').getBoundingClientRect().bottom <= innerHeight);
        assert.ok(inView, 'the verdict and score should fit on the first screen');
      }
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    }
    // An incomplete or contradictory response must never reassure the visitor.
    for (const invalid of [{ score: 0 }, { score: .9, verdict: 'likely-real' },
      { score: 0, verdict: 'ai-generated' }, { score: -1, verdict: 'likely-real' },
      { score: 1.1, verdict: 'ai-generated' }, { score: null, verdict: 'likely-real' }]) {
      detection = invalid;
      await $('#demo-file').setInputFiles(photo);
      await $('#demo-form').waitFor();
      assert.match(await $('#demo-status').textContent(), /try again/i);
      assert.equal(await $('#demo-announce').textContent(), '');
      assert.equal(await $('#demo-result').isVisible(), false);
      assert.equal(await $('#report-toggle').isVisible(), false);
      assert.equal(await $('#demo-file').isEnabled(), true);
    }
    detection = { ...positive, score: .5001 };
    await $('#demo-file').setInputFiles(photo);
    await $('#demo-result').waitFor();
    assert.equal(await $('#demo-verdict').textContent(), 'Flagged: likely AI-generated');
    assert.match(await $('#demo-score').textContent(), /just above 0\.500/);
    assert.equal(await $('#demo-status').textContent(), '');
    detection = positive;

    // A lost response or even a 503 can follow a counted scan. Only a new
    // selection should resend the bytes, including when it is the same file.
    for (const [failure, message] of [
      ['reset', /result/i], [503, /busy/i], [500, /HTTP 500/i], [429, /capacity/i], ['timeout', /result/i],
    ]) {
      const before = traffic.length;
      scanFailure = failure;
      const posted = page.waitForRequest(scan);
      await $('#demo-file').setInputFiles(photo);
      await posted;
      if (failure === 'timeout') await page.clock.fastForward(60001);
      await $('#demo-form').waitFor();
      if (failure === 'timeout') await delayedScan();
      await page.clock.fastForward(5000);
      assert.deepEqual(traffic.slice(before), [scan], 'unexpected retry after ' + failure);
      assert.match(await $('#demo-status').textContent(), message);
      assert.equal(await $('#demo-remaining').textContent(), '');
      assert.equal(await $('#demo-file').isEnabled(), true);
      assert.equal(await $('#demo-announce').textContent(), '');
      assert.equal(await $('#demo-result').isVisible(), false);
      assert.equal(await $('#report-toggle').isVisible(), false);

      scanFailure = null;
      await $('#demo-file').setInputFiles(photo);
      await $('#demo-result').waitFor();
      assert.deepEqual(traffic.slice(before), [scan, scan]);
      assert.equal(await $('#demo-status').textContent(), '');
      assert.match(await $('#demo-remaining').textContent(), /4 of 30 photos left/);
      assert.equal(await $('#demo-verdict').textContent(), 'Flagged: likely AI-generated');
    }

    // Finishing a slow scan still announces the result, but must leave the
    // keyboard on a link the visitor deliberately focused while waiting.
    scanFailure = 'delayed';
    const started = page.waitForRequest(scan);
    await $('#demo-file').setInputFiles(photo);
    await started;
    await $('#demo-wait').waitFor();
    const footerLink = $('footer a').first();
    await footerLink.focus();
    await delayedScan();
    await $('#demo-result').waitFor();
    assert.equal(await footerLink.evaluate((el) => el === document.activeElement), true);
    assert.match(await $('#demo-announce').textContent(), /Score 0\.870/);
    scanFailure = null;

    // Returning to an idle tab should wake once on intent, never poll or rescan.
    const count = traffic.length;
    await page.clock.fastForward(600001);
    assert.equal(traffic.length, count);
    const link = $('a[href="#try"]').first();
    const renewed = page.waitForRequest('**/health');
    if (root === publicSite) await link.focus();
    else await link.hover();
    await renewed;
    await link.focus();
    await $('#frame').dispatchEvent('dragenter');
    await $('#frame').dispatchEvent('dragleave');
    assert.deepEqual(traffic.slice(count), [new URL('/health', scan).href]);
  }

  const old = { id: '20261201-' + 'a'.repeat(32), day: '2026-12-01', token: 'b'.repeat(32) };
  await page.evaluate((r) => localStorage.setItem('tintype.receipts', JSON.stringify([r])), old);
  await page.goto(publicSite + '#contribute');
  assert.equal(await $('#receipts-list li').count(), 0);
  await $('#contribute a[href="' + legacy + '#contribute"]').click();
  await $('#receipts-list button').click();
  await $('#receipts-list button').waitFor({ state: 'hidden' });
  assert.equal(traffic.at(-1), new URL('/v1/contributions/' + old.id + '/delete', await $('#demo').getAttribute('data-endpoint')).href);

  // During rollout a cached GitHub Pages document can load the new script
  // before it has any of the share controls.
  const previous = (await fs.readFile(path.join(site, 'index.html'), 'utf8'))
    .replace(/^.*id="share-(?:checker|status|hint)".*$/gm, '');
  await page.route(legacy, (route) => route.fulfill({ contentType: 'text/html', body: previous }));
  await page.goto(legacy);
  await page.reload();
  assert.equal(await $('#share-checker').count(), 0);
  assert.equal(await $('#demo-file').isEnabled(), true);
  await $('#demo-file').setInputFiles(photo);
  await $('#demo-result').waitFor();
  assert.deepEqual(errors, []);
  console.log('Both origins passed: independent warm-up, immediate scores, single uploads, explicit retries, sharing, image-free feedback and original receipt access.');
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.TINTYPE_CHROMIUM });
  try { await test(browser); } finally { await browser.close(); }
})().catch((error) => { console.error(error); process.exitCode = 1; });
