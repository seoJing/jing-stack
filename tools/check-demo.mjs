import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { join, resolve } from 'node:path';
import { mkdir, readFile } from 'node:fs/promises';
import { strict as assert } from 'node:assert';
const require = createRequire(new URL('../skills/jing-stack/evidence/package.json', import.meta.url));
const { chromium, webkit, firefox } = require('playwright');
const engine = process.env.JING_TEST_BROWSER || 'chrome';
if (!['chrome', 'firefox', 'webkit'].includes(engine)) throw Error('Choose chrome, firefox or webkit.');
const [input, output] = process.argv.slice(2);
if (!input) throw Error('Use node tools/check-demo.mjs DIRECTORY [NEW_SCREENSHOTS_DIR]');
if (output) await mkdir(output, { mode: 0o700 });
const browser =
  engine === 'chrome'
    ? await chromium.launch({ channel: 'chrome', headless: true })
    : await { webkit, firefox }[engine].launch({ headless: true });
console.log(engine, browser.version());
const errors = [];
try {
  const page = await browser.newPage({ offline: true, reducedMotion: 'reduce' });
  page.setDefaultTimeout(6000);
  await page.addInitScript(() => {
    // Test both outcomes without touching the host clipboard.
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        async writeText(value) {
          if (window.innerWidth <= 390) throw Error('Clipboard blocked by the browser.');
          window.localCopy = value;
        },
      },
    });
  });
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('request', (req) => {
    if (!req.url().startsWith('file:')) errors.push(req.url());
  });
  const [first, second, pr] = await Promise.all(
    ['qa-1.json', 'qa-2.json', 'pr.json'].map(async (f) =>
      JSON.parse(await readFile(join(input, f), 'utf8')),
    ),
  );
  assert.notEqual(first.candidate, second.candidate);
  assert.equal(second.candidate, pr.candidate);
  assert.equal(second.base, pr.baseSha);
  assert.equal(pr.example, true);
  assert.equal(pr.review.original, first.candidate);
  assert.equal(pr.review.rounds, 2);
  assert.equal(first.scope.max_rounds, 3);
  for (const file of [
    'index',
    'feature',
    'origin',
    'reveal',
    'pool',
    'draw',
    'study',
    'qa-1',
    'qa-2',
    'pr',
    'blog',
  ]) {
    const url = pathToFileURL(join(resolve(input), file + '.html')).href;
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: width === 1440 ? 1000 : 844 });
      await page.goto(url);
      assert.equal(await page.locator('h1').count(), 1);
      assert.ok((await page.locator('[data-slot]').count()) > 0);
      assert.equal(
        await page.evaluate(() =>
          getComputedStyle(document.documentElement).getPropertyValue('--primary').trim().toLowerCase(),
        ),
        '#1d4ed8',
      );
      assert.ok(
        await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        file + ' at ' + width,
      );
      if (output && width !== 320) await page.screenshot({ path: join(output, file + '-' + width + '.png') });
      if (file === 'index') {
        await page.locator('summary').focus();
        await page.keyboard.press('Enter');
        assert.equal(await page.locator('details p:visible').count(), 2);
        assert.equal(await page.locator('[data-slot=item][href]').count(), 5);
        for (const href of await page
          .locator('a')
          .evaluateAll((links) => links.map((a) => a.getAttribute('href')))) {
          assert.match(href, /^(qa-[12]|study|pr|blog|body|feature)\.(html|md)$/);
          assert.ok((await readFile(join(input, href))).length);
        }
      } else if (file === 'feature') {
        const start = page.locator('#start'),
          skip = page.locator('#skip'),
          tally = page.locator('#tally');
        const centered = await page.locator('.move').evaluateAll((nodes) => {
          const centers = nodes.map((node) => {
            const b = node.getBoundingClientRect();
            return [b.x + b.width / 2, b.y + b.height / 2];
          });
          return centers.every(([x, y]) => Math.hypot(x - centers[1][0], y - centers[1][1]) < 1);
        });
        assert.ok(centered, 'Stack starts at one point.');
        for (const [id, count] of [
          ['pool', 7],
          ['origin', 4],
          ['reveal', 6],
        ]) {
          const choice = page.locator('[data-select=' + id + ']');
          await choice.focus();
          await page.keyboard.press('Enter');
          const panel = page.locator('[data-panel]:visible');
          assert.equal(await panel.getAttribute('data-panel'), id);
          assert.equal(await panel.locator('a').getAttribute('href'), id + '.html');
          assert.ok((await panel.innerText()).includes(count + '개 파일'));
        }
        await start.click();
        assert.equal(await tally.textContent(), '지급 5장 · 공개 3장');
        assert.equal(await page.locator('#stage').getAttribute('data-state'), 'shown');
        assert.ok(await skip.isDisabled());
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        if (output && width !== 320)
          await page.screenshot({ path: join(output, 'shown-' + width + '.png'), fullPage: true });
        for (const detail of await page.locator('details').all()) await detail.locator('summary').click();
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        if (width === 1440) {
          await page.emulateMedia({ reducedMotion: 'no-preference' });
          await start.click();
          assert.equal(await tally.textContent(), '지급 5장 · 공개 중');
          assert.equal(
            await page.locator('#stage').evaluate((node) => node.getAnimations({ subtree: true }).length),
            6,
          );
          await skip.click();
          assert.equal(await tally.textContent(), '지급 5장 · 공개 3장');
          await start.click();
          await page.keyboard.press('Escape');
          assert.ok(await skip.isDisabled());
          await start.click();
          await page.locator('#stage[data-state=shown]').waitFor();
          assert.equal(await tally.textContent(), '지급 5장 · 공개 3장');
          await page.emulateMedia({ reducedMotion: 'reduce' });
        }
      } else if (['origin', 'reveal', 'pool', 'draw'].includes(file)) {
        assert.equal(await page.locator('meta[name=jing-checks]').count(), 0);
        assert.equal(await page.locator('.study-row').count(), file === 'reveal' ? 2 : 1);
        const target =
          file === 'draw' ? 'https://shazeus.github.io/pokemon-pack-simulator/' : 'https://draftmancer.com/';
        assert.equal(await page.locator('a[href="' + target + '"]').count(), 1);
        if (file === 'draw')
          assert.ok((await page.locator('.study-row').innerText()).includes('원문 추출 제외'));
        assert.match(
          await page.locator('.study-row').first().innerText(),
          file === 'pool' ? /원본 테스트 위치/ : /원본 테스트는 찾지 못했습니다/,
        );
        await page.locator('.study-row details summary').first().click();
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      } else if (file === 'study') {
        assert.equal(await page.locator('.study-row').count(), 3);
        assert.equal(await page.locator('meta[name=jing-checks]').count(), 0);
        assert.equal(await page.locator('a[href*="/blob/"]').count(), 13);
        for (const row of await page.locator('details').all()) {
          if ((await row.getAttribute('open')) === null) await row.locator('summary').click();
          assert.ok(await row.locator('dl').isVisible());
        }
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      } else if (file.startsWith('qa-')) {
        const n = file === 'qa-1' ? 2 : 3;
        assert.equal(await page.locator('[data-total=pass]').textContent(), String(n));
        const filter = page.getByRole('combobox', { name: 'QA 상태 필터' });
        await filter.selectOption('fail');
        assert.equal(await page.locator('tbody tr:visible').count(), 0);
        assert.ok(await page.locator('.empty-result').isVisible());
        await filter.selectOption('pass');
        assert.ok(await page.locator('.empty-result').isHidden());
        assert.equal(await page.locator('tbody tr:visible').count(), n);
        assert.equal(await page.locator('.study-row').count(), 3);
        const details = page.locator('.study-row, .scope details');
        assert.equal(await details.count(), 4);
        for (const section of await details.all()) {
          if ((await section.getAttribute('open')) === null) {
            await section.locator('summary').focus();
            await page.keyboard.press('Enter');
          }
          assert.notEqual(await section.getAttribute('open'), null);
        }
        assert.ok(
          await page.evaluate(() =>
            [...document.querySelectorAll('a[href^="#"]')].every((a) =>
              document.getElementById(a.hash.slice(1)),
            ),
          ),
        );
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      } else if (file === 'pr') {
        assert.match(await page.locator('aside').innerText(), /모의 OCR 2회/);
        await page.getByRole('tab', { name: 'Markdown' }).click();
        assert.equal(
          await page.locator('#raw').textContent(),
          await readFile(join(input, 'body.md'), 'utf8'),
        );
        await page.keyboard.press('ArrowLeft');
        assert.ok(await page.locator('#preview').isVisible());
        await page.getByRole('button', { name: '어둡게' }).click();
        assert.equal(await page.locator('#theme').getAttribute('aria-pressed'), 'true');
        if (output && width === 1440) await page.screenshot({ path: join(output, 'pr-dark.png') });
        await page.getByRole('button', { name: '본문 복사' }).click();
        if (width > 390) {
          assert.equal(
            await page.evaluate(() => window.localCopy),
            await readFile(join(input, 'body.md'), 'utf8'),
          );
        } else {
          assert.ok(await page.locator('#raw').isVisible());
          assert.match(await page.locator('#copied').textContent(), /직접 복사/);
          assert.ok(await page.evaluate(() => window.getSelection().toString().length > 0));
        }
      } else {
        assert.ok((await page.locator('nav a').count()) >= 2);
        if (width <= 390)
          assert.ok(
            await page
              .locator('pre')
              .evaluateAll((nodes) => nodes.every((el) => el.scrollWidth <= el.clientWidth + 1)),
          );
        await page.locator('nav a').last().click();
        assert.ok(new URL(page.url()).hash.startsWith('#part-'));
      }
    }
    console.log(file, 'OK 1440 / 390 / 320');
  }
  assert.deepEqual(errors, []);
  console.log('No external requests, no script errors');
} finally {
  await browser.close();
}
