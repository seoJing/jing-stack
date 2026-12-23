import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { findChromeBinary } from 'chrome-capture';
import { chromium } from 'playwright';
import { renderReview } from './review-report.mjs';

const fixture = new URL('./demo.html', import.meta.url).href;

test('rejects invalid viewport dimensions before launching Chrome', async () => {
  const { captureEvidence } = await import('./index.mjs');
  const options = { outputDir: tmpdir(), url: fixture, chromePath: join(tmpdir(), 'missing-chrome') };
  for (const viewport of [
    null, { width: 390 }, { height: 844 }, { width: 0, height: 844 },
    { width: 390, height: -1 }, { width: 390.5, height: 844 }, { width: 390, height: '844' },
  ]) {
    await assert.rejects(captureEvidence({ ...options, viewport }, () => {}), {
      name: 'TypeError', message: /viewport.*positive integers/,
    });
  }
});

test('records a real click, renders local media, and reports pass/fail', { timeout: 45_000 }, async (t) => {
  const { captureEvidence } = await import('./index.mjs');
  const outputDir = process.env.JING_STACK_EVIDENCE_DIR || await mkdtemp(join(tmpdir(), 'jing-stack-evidence-'));
  if (!process.env.JING_STACK_EVIDENCE_DIR) t.after(() => rm(outputDir, { recursive: true, force: true }));
  const result = await captureEvidence({ outputDir, url: fixture, title: 'Local click <demo>' }, async (page) => {
    assert.equal(await page.locator('output').textContent(), 'Count: 0');
    await page.waitForTimeout(600); // give the recorded before state time on screen
    await page.getByRole('button', { name: 'Increment' }).click();
    assert.equal(await page.locator('output').textContent(), 'Count: 1');
    await page.waitForTimeout(900); // give the recorded after state time on screen
    return 'Count changed from 0 to 1';
  });
  assert.equal(result.status, 'passed');
  const probe = (path, entries, opts = []) => JSON.parse(execFileSync('ffprobe', [
    '-v', 'error', ...opts, '-show_entries', entries, '-of', 'json', path,
  ], { encoding: 'utf8' }));
  for (const path of [result.before, result.after]) {
    const png = probe(path, 'stream=codec_name,width,height').streams[0];
    assert.deepEqual(png, { codec_name: 'png', width: 800, height: 450 });
  }
  const video = probe(result.video, 'stream=codec_name,width,height,nb_read_frames:format=format_name,duration', ['-count_frames']);
  assert.equal(video.streams[0].codec_name, 'av1');
  assert.equal(video.streams[0].width, 800);
  assert.equal(video.streams[0].height, 450);
  assert.match(video.format.format_name, /\bmp4\b/);
  assert.ok(Number(video.format.duration) >= 1);
  assert.ok(Number(video.streams[0].nb_read_frames) > 1);

  // Decode native MP4 frames independently and check the fixture's changed background.
  const pixel = (second) => execFileSync('ffmpeg', ['-v', 'error', '-ss', second, '-i', result.video,
    '-frames:v', '1', '-vf', 'crop=2:2:0:0,format=rgb24', '-f', 'rawvideo', 'pipe:1']);
  const before = pixel('0'); // select the first frame, even if static frames were coalesced
  const after = pixel(String(Number(video.format.duration) - 0.3));
  assert.ok(before.length && before[2] > before[1] + 30, 'initial frame is blue');
  assert.ok(after.length && after[2] < 50 && Math.abs(after[1] - after[2]) < 15, 'final frame is near-black');
  const browser = await chromium.launch({ executablePath: await findChromeBinary(), headless: true });
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.goto(pathToFileURL(result.report).href);
  assert.equal(await page.locator('h1').textContent(), 'Local click <demo>');
  assert.match(await page.locator('main').innerText(), /passed[\s\S]*Count changed from 0 to 1/);
  assert.deepEqual(await page.locator('img').evaluateAll((images) => images.map((img) => img.naturalWidth)), [800, 800]);
  await page.waitForFunction(() => document.querySelector('video').readyState >= 2);
  assert.equal(await page.locator('video').evaluate((video) => video.videoWidth), 800);
  await page.locator('video').evaluate((video) => video.play());
  await page.waitForFunction(() => document.querySelector('video').currentTime > 0.2);
  await page.locator('video').evaluate((video) => video.pause());

  // Exercise the decision-first renderer with real media wider than either report column.
  const embeddedMedia = await Promise.all([
    { path: result.before, label: 'Before', alt: 'Count 0', type: 'image/png' },
    { path: result.after, label: 'After', alt: 'Count 1', type: 'image/png' },
    { path: result.video, label: 'Recording', alt: 'Click changes the count', type: 'video/mp4' },
  ].map(async ({ path, label, alt, type }) => ({
    label, alt, src: `data:${type};base64,${(await readFile(path)).toString('base64')}`,
  })));
  const qaReport = join(result.dir, 'qa-report.html');
  await writeFile(qaReport, renderReview({
    title: 'Click QA', label: 'Local fixture', summary: result.summary,
    decision: 'Pass', risk: 'Physical device not run', base: 'base', candidate: 'candidate', lead: 'E1',
    requirements: [{ id: 'R1', title: 'Click the counter' }],
    cases: [
      { id: 'C1', requirement: 'R1', title: 'Click', environment: 'Chrome', method: 'Click',
        expected: 'Count 1', observed: 'Count 1', status: 'pass', evidence: ['E1', 'E2'] },
      { id: 'C2', requirement: 'R1', title: 'Device', environment: 'Physical device', method: 'Tap',
        expected: 'Count 1', status: 'not-run' },
    ],
    evidence: [
      { id: 'E1', title: 'Click states', note: 'Same tab', base: 'base', candidate: 'candidate', media: embeddedMedia.slice(0, 2) },
      { id: 'E2', title: 'Click recording', note: 'Same tab', base: 'base', candidate: 'candidate', media: embeddedMedia.slice(2) },
    ],
  }));
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(pathToFileURL(qaReport).href);
    const images = await page.locator('img').evaluateAll(async (elements) => Promise.all(elements.map(async (image) => {
      await image.decode();
      const bounds = image.getBoundingClientRect();
      const figure = image.closest('figure');
      const frame = figure.getBoundingClientRect();
      return { naturalWidth: image.naturalWidth, naturalHeight: image.naturalHeight,
        renderedWidth: bounds.width, renderedHeight: bounds.height, figureWidth: figure.clientWidth,
        inside: bounds.left >= frame.left && bounds.right <= frame.right };
    })));
    assert.equal(images.length, 2);
    for (const image of images) {
      assert.equal(image.naturalWidth, 800);
      assert.equal(image.naturalHeight, 450);
      assert.ok(image.inside && image.renderedWidth <= image.figureWidth + 1,
        `image clips its figure at ${width}px: ${JSON.stringify(image)}`);
      assert.ok(Math.abs(image.renderedHeight - image.renderedWidth * 450 / 800) <= 1);
    }
    const originals = page.getByRole('button', { name: /원본 보기/ });
    assert.equal(await originals.count(), 2);
    const figureBounds = await page.locator('.lead figure').evaluateAll((figs) =>
      figs.map((f) => f.getBoundingClientRect().top));
    assert.equal(figureBounds[0] === figureBounds[1], width === 1440);
    const dialog = page.getByRole('dialog', { name: '검수 이미지 원본' });
    await originals.first().focus();
    await page.keyboard.press('Enter');
    const photo = dialog.locator('img');
    assert.equal(await photo.getAttribute('alt'), 'Count 0');
    assert.equal(await photo.evaluate((img) => img.clientWidth), 800);
    if (width === 390) {
      assert.ok(await dialog.locator('.original').evaluate((el) => el.scrollWidth > el.clientWidth));
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    await page.keyboard.press('Escape');
    await dialog.waitFor({ state: 'hidden' });
    assert.ok(await originals.first().evaluate((el) => el === document.activeElement));
    await originals.last().click();
    assert.equal(await photo.getAttribute('alt'), 'Count 1');
    await dialog.getByRole('button', { name: '닫기' }).click();
    await dialog.waitFor({ state: 'hidden' });
    const recording = page.locator('video');
    await recording.scrollIntoViewIfNeeded();
    await page.waitForFunction(() => document.querySelector('video').readyState >= 2);
    const videoBounds = await recording.evaluate((element) => {
      const bounds = element.getBoundingClientRect();
      const figure = element.closest('figure');
      const frame = figure.getBoundingClientRect();
      return { naturalWidth: element.videoWidth, naturalHeight: element.videoHeight,
        renderedWidth: bounds.width, renderedHeight: bounds.height, figureWidth: figure.clientWidth,
        inside: bounds.left >= frame.left && bounds.right <= frame.right };
    });
    assert.equal(videoBounds.naturalWidth, 800);
    assert.equal(videoBounds.naturalHeight, 450);
    assert.ok(videoBounds.inside && videoBounds.renderedWidth <= videoBounds.figureWidth + 1,
      `video clips its figure at ${width}px`);
    assert.ok(Math.abs(videoBounds.renderedHeight - videoBounds.renderedWidth * 450 / 800) <= 1);
    await recording.evaluate((element) => { element.muted = true; return element.play(); });
    await page.waitForFunction(() => document.querySelector('video').currentTime > 0.2);
    await recording.evaluate((element) => element.pause());
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const noteDisplay = await page.locator('.cell-note').first().evaluate((note) => getComputedStyle(note).display);
    assert.equal(noteDisplay, width > 660 ? 'block' : 'inline');
    await page.getByRole('combobox', { name: 'QA 상태 필터' }).selectOption('not-run');
    assert.equal(await page.locator('tbody tr:visible').count(), 1);
    assert.equal(await page.locator('tbody tr:visible').getAttribute('data-status'), 'not-run');
  }
  const viewport = { width: 390, height: 844 };
  const failed = await captureEvidence({ outputDir, url: fixture, viewport }, async (page) => {
    await page.waitForTimeout(350);
    assert.fail('expected <test> failure');
  });
  assert.equal(failed.status, 'failed');
  for (const path of [failed.before, failed.video, failed.after]) {
    assert.deepEqual(probe(path, 'stream=width,height').streams[0], viewport);
  }
  assert.match(await readFile(failed.report, 'utf8'), /expected &lt;test&gt; failure/);
  await writeFile(join(outputDir, 'verification.json'), JSON.stringify({
    fixture: fileURLToPath(fixture), chrome: browser.version(), result, failed, video, qaReport,
    firstFrame: [...before.subarray(0, 3)], lastFrame: [...after.subarray(0, 3)],
  }, null, 2) + '\n');
  t.diagnostic(`Pass report: ${result.report}\nFail report: ${failed.report}\n${JSON.stringify(video)}`);
});
