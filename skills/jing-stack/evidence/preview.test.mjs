import assert from 'node:assert/strict';
import { test } from 'node:test';
import { mkdtemp, rm, readFile, writeFile } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { chromium } from 'playwright';
import { renderPr, renderPost } from './preview.mjs';

const info = {
  repo: 'team/reader',
  author: 'example',
  title: 'fix: 대기 중인 항목을 보존합니다',
  base: 'main',
  head: 'fix/reader',
  baseSha: 'a'.repeat(40),
  candidate: 'b'.repeat(64),
  commit: 'fix: preserve paused items',
  draft: true,
};
const body =
  '## 배경\n\n사진이 안 보입니다.\n\n- [x] 좁은 화면\n- [ ] 실기기\n\n|너비|결과|\n|---|---|\n|390|확인|\n\n' +
  '[근거](https://example.org/evidence)\n\n![민감](https://example.org/tracking.png)\n\n' +
  '<script>window.injected=true</script>\n\n[실행](javascript:alert(1))\n\n' +
  '```html\n<div>abc</div>\n```\n';

test('the exact Markdown, PR fields and fixture mode are bound to the preview', () => {
  const base = renderPr(info, body);
  assert.equal(renderPr(info, body).id, base.id);
  for (const edit of [
    { repo: 'team/other' },
    { base: 'next' },
    { head: 'fix/x' },
    { candidate: 'd'.repeat(64) },
    { title: '다른 제목' },
    { draft: false },
    { commit: 'docs: another' },
  ]) {
    assert.notEqual(renderPr({ ...info, ...edit }, body).id, base.id);
  }
  assert.notEqual(renderPr(info, body.trim()).id, base.id);
  assert.throws(() => renderPr({ ...info, head: 'main' }, body));
  assert.throws(() => renderPr({ ...info, repo: 'team/a\n--web' }, body));
  assert.throws(() => renderPr({ ...info, head: '-flag' }, body));
  assert.throws(() => renderPr({ ...info, title: ' ' }, body));
  assert.throws(() => renderPr({ ...info, draft: 'false' }, body));
  assert.throws(() => renderPr(info, '\0'));
  const pending = { ...info, example: true, baseSha: null, candidate: null };
  assert.match(renderPr(pending, body).html, /검토 전 초안/);
  assert.doesNotMatch(renderPr(pending, body).html, /1 commit/);
  assert.throws(() => renderPr({ ...pending, example: false }, body));
  const review = { original: 'c'.repeat(64), rounds: 2, changes: '<주석>을 수정했습니다.' };
  const revision = renderPr({ ...info, review }, body);
  assert.match(revision.html, /OCR 2회/);
  assert.match(revision.html, /&lt;주석&gt;/);
  assert.notEqual(revision.id, base.id);
  assert.throws(() => renderPr({ ...info, review: { ...review, rounds: 1 } }, body));
  assert.doesNotMatch(base.html, /<script>window\.injected|href="javascript:|<img src="https:/);
});

test('checks the exported bytes locally and never overwrites an earlier preview', async (t) => {
  const dir = await mkdtemp(join(tmpdir(), 'jing-pr-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const [meta, md, html] = ['pr.json', 'body.md', 'pr.html'].map((name) => join(dir, name));
  await writeFile(meta, JSON.stringify(info));
  await writeFile(md, body);
  const run = (...args) =>
    spawnSync(process.execPath, ['preview.mjs', 'pr', meta, md, html, ...args], { encoding: 'utf8' });
  const first = run();
  assert.equal(first.status, 0, first.stderr);
  const id = JSON.parse(first.stdout).preview;
  const proof = join(dir, 'verification.json');
  const expected = { verified: true, candidate: info.candidate, base: info.baseSha, branch: info.head };
  await writeFile(proof, JSON.stringify(expected));
  const check = () => run('--check', id, '--verified', proof);
  assert.equal(check().status, 0);
  assert.notEqual(run().status, 0);
  const commit = '1'.repeat(40);
  await writeFile(proof, JSON.stringify({ ...expected, commit, message: info.commit }));
  assert.equal(check().status, 0);
  await writeFile(proof, JSON.stringify({ ...expected, commit, message: 'different' }));
  assert.notEqual(check().status, 0);
  await writeFile(proof, JSON.stringify({ ...expected, review: { rounds: 2, original: 'c'.repeat(64) } }));
  assert.notEqual(check().status, 0);
  for (const change of [
    { candidate: 'e'.repeat(64) },
    { branch: 'other' },
    { base: 'x' },
    { verified: false },
  ]) {
    await writeFile(proof, JSON.stringify({ ...expected, ...change }));
    assert.notEqual(check().status, 0);
  }
  await writeFile(proof, JSON.stringify(expected));
  const source = await readFile(html, 'utf8');
  await writeFile(html, source + 'x');
  assert.notEqual(check().status, 0);
  await writeFile(html, source);
  await writeFile(md, body + ' ');
  assert.notEqual(check().status, 0);
  await writeFile(md, body);
  await writeFile(meta, JSON.stringify({ ...info, example: true }));
  assert.notEqual(check().status, 0);
});

test('offline PR and article support keyboard, raw Markdown, safe links and narrow layouts', async (t) => {
  const dir = await mkdtemp(join(tmpdir(), 'jing-preview-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  t.after(() => browser.close());
  const page = await browser.newPage({ offline: true });
  const requests = [];
  page.on('request', (req) => {
    if (!req.url().startsWith('file:')) requests.push(req.url());
  });
  page.on('pageerror', (err) => requests.push(err.message));
  const long = '\n' + body.replaceAll('\n', '\r\n') + 'a'.repeat(160) + '\r\n';
  for (const [type, html] of [
    ['pr', renderPr({ ...info, head: 'fix/' + 'a'.repeat(85) }, long).html],
    ['blog', renderPost('# 개발자의 판단\n\n' + long)],
  ]) {
    const path = join(dir, type + '.html');
    await writeFile(path, html);
    await page.goto(pathToFileURL(path).href);
    assert.equal(await page.evaluate(() => window.injected), undefined);
    assert.equal(await page.locator('img,iframe,form,script[src],a[href^=javascript]').count(), 0);
    assert.equal(await page.locator('input[type=checkbox]:disabled').count(), 2);
    assert.equal(await page.locator('table').count(), 1);
    assert.equal(await page.locator('a[href^="https:"]').count(), 1);
    for (const width of [1440, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 850 });
      assert.ok(
        await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        type + ' ' + width,
      );
      if (type === 'pr') {
        assert.ok(await page.locator('.branches').evaluate((el) => el.scrollWidth <= el.clientWidth + 1));
      }
    }
    if (type === 'pr') {
      const button = page.getByRole('tab', { name: '미리보기' });
      await button.focus();
      await page.keyboard.press('ArrowRight');
      assert.equal(await page.getByRole('tab', { name: 'Markdown' }).getAttribute('aria-selected'), 'true');
      assert.equal(await page.locator('#raw').textContent(), long);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await page.keyboard.press('ArrowLeft');
      assert.equal(await button.getAttribute('aria-selected'), 'true');
      assert.ok(await page.locator('table').isVisible());
    } else {
      await page.locator('nav a').first().click();
      assert.equal(new URL(page.url()).hash, '#part-1');
    }
  }
  assert.deepEqual(requests, []);
});
