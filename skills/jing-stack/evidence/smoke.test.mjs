import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { findChromeBinary } from 'chrome-capture';
import { chromium } from 'playwright';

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
  assert.ok(after.length && after[1] > after[2] + 30, 'final frame is green');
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
    fixture: fileURLToPath(fixture), chrome: browser.version(), result, failed, video,
    firstFrame: [...before.subarray(0, 3)], lastFrame: [...after.subarray(0, 3)],
  }, null, 2) + '\n');
  t.diagnostic(`Pass report: ${result.report}\nFail report: ${failed.report}\n${JSON.stringify(video)}`);
});