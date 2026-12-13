// Run from misses/ with the Python test environment on PATH. No network requests.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
const fs = require('node:fs');
const fixture = JSON.parse(execFileSync('python', ['-c', [
  'from tests.test_misses import env, send, photo, picture',
  'import base64,json',
  'e = env.__wrapped__()',
  'empty = e.review.get("/").get_data(as_text=True)',
  'r = photo()',
  'assert send(e.pilot, r).status_code == 202',
  'resp = e.review.get("/")',
  'print(json.dumps(dict(empty=empty, page=resp.get_data(as_text=True), id=r["id"],',
  '  csp=resp.headers["Content-Security-Policy"], photo=base64.b64encode(picture()).decode())))',
].join('\n')]));
async function test(browser, width, approve) {
  const page = await browser.newPage({viewport:{width, height: 800}});
  page.setDefaultTimeout(4000);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  const decision = [];
  const base = 'https://review.invalid';
  await page.route('**/*', async route => {
    const request = route.request();
    const {origin, pathname} = new URL(request.url());
    assert.equal(origin, base);
    if (pathname === '/') return route.fulfill({headers:{'Content-Security-Policy': fixture.csp},
      contentType:'text/html', body:decision.length ? fixture.empty : fixture.page});
    if (pathname === '/photo/' + fixture.id) return route.fulfill({contentType:'image/jpeg',
      body:Buffer.from(fixture.photo, 'base64')});
    if (['/static/review.css', '/static/review.js'].includes(pathname)) {
      return route.fulfill({contentType:pathname.endsWith('js') ? 'text/javascript' : 'text/css',
        body:fs.readFileSync('.' + pathname)});
    }
    if (pathname === '/decision/' + fixture.id) {
      assert.equal(request.method(), 'POST');
      assert.equal(request.headers().origin, base);
      assert.equal(request.headers()['x-tintype-review'], '1');
      decision.push(request.postDataJSON());
      return route.fulfill({status:204});
    }
    await route.abort();
  });
  await page.goto(base);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  const button = page.locator('#approve');
  assert.ok(await button.isDisabled());
  if (approve) {
    await page.locator('#evidence').selectOption('verified-generator');
    assert.ok(await button.isDisabled());
    await page.locator('#checked').check();
    await button.click();
  } else {
    await page.locator('#reject').click();
  }
  await page.getByText('Nothing to review').waitFor();
  assert.deepEqual(decision, [approve
    ? {action:'approve', checked:true, evidence:'verified-generator'} : {action:'reject'}]);
  assert.deepEqual(errors, []);
  await page.close();
}
(async () => {
  const browser = await chromium.launch({executablePath:process.env.TINTYPE_CHROMIUM});
  try {
    await test(browser, 1280, true);
    await test(browser, 375, false);
    console.log('Private review approval and rejection passed with synthetic fixtures.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
