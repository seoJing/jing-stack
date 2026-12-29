// Private helper for jing-search. Only the pinned Open UI examples and verified CSS run here.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { chromium } from 'playwright';
import { findChromeBinary } from 'chrome-capture';

const pins = JSON.parse(readFileSync(new URL('../upstreams.json', import.meta.url)));
const hash = (data) => createHash('sha256').update(data).digest('hex');
const { control, menu, css } = JSON.parse(readFileSync(0, 'utf8'));
const html = readFileSync(new URL('../upstream/openui/controls.html', import.meta.url));
if (hash(html) !== pins.openui.files['controls.html'] ||
    (css !== undefined && (!menu || hash(css) !== pins.transitions.excerptSha256))) {
  throw Error('Unexpected UI example');
}

async function dropdown(page) {
  // Exercise the original selectors with a disposable element. Never import upstream JS.
  await page.setContent('<div class="t-dropdown" data-origin="top-center">Menu</div>');
  await page.addStyleTag({ content: css });
  const states = [];
  for (const state of ['', 'is-open', 'is-closing']) {
    states.push(await page.locator('.t-dropdown').evaluate(async (element, name) => {
      element.className = 't-dropdown ' + name;
      await Promise.all(element.getAnimations().map((animation) => animation.finished));
      const { opacity, pointerEvents, transitionDuration } = getComputedStyle(element);
      return { opacity, pointerEvents, transitionDuration };
    }, state));
  }
  return states;
}

const browser = await chromium.launch({ executablePath: await findChromeBinary(), headless: true });
try {
  const page = await browser.newPage({ offline: true, serviceWorkers: 'block', acceptDownloads: false });
  page.setDefaultTimeout(3000);
  await page.route('**/*', (route) => route.abort());
  await page.setContent(html.toString());
  const observed = {};
  if (control) {
    const select = page.locator('#select select');
    const read = () => select.evaluate((el) => ({
      value: el.value, label: el.querySelector('selectedcontent')?.textContent ?? null,
    }));
    observed.select = [await read()];
    await select.selectOption({ label: 'two' });
    observed.select.push(await read());
  }
  if (menu) {
    observed.popover = null;
    if (await page.evaluate(() => supportsPopover())) {
      const opened = () => page.locator('#foo').evaluate((el) => el.matches(':popover-open'));
      observed.popover = [await opened()];
      for (const index of [0, 0, 1, 2]) {
        await page.locator('button[popovertarget="foo"]').nth(index).click();
        observed.popover.push(await opened());
      }
    }
    if (css) {
      observed.dropdown = {};
      for (const reducedMotion of ['no-preference', 'reduce']) {
        await page.emulateMedia({ reducedMotion });
        observed.dropdown[reducedMotion] = await dropdown(page);
      }
    }
  }
  console.log(JSON.stringify(observed));
} finally {
  await browser.close();
}
