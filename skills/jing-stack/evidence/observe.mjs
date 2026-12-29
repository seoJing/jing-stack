// Private helper for feature.py. One disposable local test page and one known action.
import { readFileSync } from 'node:fs';
import { chromium } from 'playwright';
import { findChromeBinary } from 'chrome-capture';

async function observe({ url, button, result, path, method }) {
  const target = new URL(url);
  if (
    !/^http:\/\/127\.0\.0\.1:[1-9]\d{0,4}\/[a-zA-Z0-9_./~-]*$/.test(url) ||
    target.href !== url || !target.port ||
    ![button, result].every((id) => /^[a-zA-Z0-9_-]{1,64}$/.test(id)) || button === result ||
    !/^\/[a-zA-Z0-9_./~-]+$/.test(path) || new URL(path, target).href !== target.origin + path ||
    !['GET', 'POST'].includes(method)
  ) throw Error('Invalid local scope');
  const endpoint = target.origin + path;
  const browser = await chromium.launch({ executablePath: await findChromeBinary(), headless: true });
  try {
    const context = await browser.newContext({ serviceWorkers: 'block', acceptDownloads: false });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    const statuses = [];
    const active = new WeakMap();
    let started = false, opened = false, blocked = false, overflow = false;
    // Playwright routing alone does not intercept following hops of a redirect.
    const session = await context.newCDPSession(page);
    session.on('Fetch.requestPaused', async ({ requestId, responseStatusCode: code }) => {
      const redirect = [301, 302, 303, 307, 308].includes(code);
      if (redirect) blocked = true;
      if (redirect) await session.send('Fetch.failRequest', { requestId, errorReason: 'BlockedByClient' });
      else await session.send('Fetch.continueRequest', { requestId });
    });
    await session.send('Fetch.enable', { patterns: [{ urlPattern: '*', requestStage: 'Response' }] });
    await context.routeWebSocket('**/*', (socket) => { blocked = true; return socket.close(); });
    await context.route('**/*', (route) => {
      const req = route.request();
      const main = req.frame() === page.mainFrame();
      const type = req.resourceType();
      if (main && !opened && type === 'document' && req.method() === 'GET' && req.url() === url) {
        opened = true;
        return route.continue();
      }
      if (main && req.method() === 'GET' && ['script', 'stylesheet', 'image', 'font'].includes(type)
          && req.url().startsWith(target.origin + '/')) return route.continue();
      if (main && started && ['fetch', 'xhr'].includes(type) && req.method() === method && req.url() === endpoint) {
        if (statuses.length < 100) {
          active.set(req, statuses.length);
          statuses.push(null);
          return route.continue();
        }
        overflow = true;
      }
      blocked = true;
      return route.abort();
    });
    page.on('response', (response) => {
      const index = active.get(response.request());
      if (index !== undefined) statuses[index] = response.status();
    });
    const navigation = await page.goto(url);
    if (!navigation?.ok() || page.url() !== url) throw Error('Unexpected page');
    const click = page.locator(`button[data-testid="${button}"]`);
    const outcome = page.getByTestId(result);
    await click.click({ trial: true });
    if (await outcome.isVisible()) throw Error('Result already visible');
    started = true;
    await click.click();
    let appeared = true;
    try {
      await outcome.waitFor({ state: 'visible' });
    } catch (error) {
      if (error.name !== 'TimeoutError') throw error;
      appeared = false;
    }
    started = false;
    if (overflow || page.url() !== url || context.pages().length !== 1) throw Error('Scope changed');
    return { statuses, appeared, blocked };
  } finally {
    await browser.close();
  }
}

try {
  const input = JSON.parse(readFileSync(0, 'utf8'));
  console.log(JSON.stringify(await observe(input)));
} catch {
  // Browser errors can include DOM fragments or URLs.
  process.exitCode = 1;
}
