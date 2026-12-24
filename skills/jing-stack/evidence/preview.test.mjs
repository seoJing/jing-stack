import assert from 'node:assert/strict';
import { test } from 'node:test';
import { mkdtemp, rm, readFile, writeFile } from 'node:fs/promises';
import { spawn, spawnSync } from 'node:child_process';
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

test('edit title and Markdown, preview the selection and export only the changed draft offline', async (t) => {
  const dir = await mkdtemp(join(tmpdir(), 'jing-edit-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const browser = await chromium.launch({ channel: 'chrome' });
  t.after(() => browser.close());
  const page = await browser.newPage({ offline: true, viewport: { width: 1440, height: 900 } });
  page.setDefaultTimeout(2500);
  const source = renderPr(info, body);
  const path = join(dir, 'pr.html');
  await writeFile(path, source.html);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('request', (req) => {
    if (/^https?:/.test(req.url())) errors.push(req.url());
  });
  await page.goto(pathToFileURL(path).href);
  await page.getByRole('tab', { name: /Markdown/ }).click();
  const editor = page.getByRole('textbox', { name: 'PR 본문' });
  assert.equal(await editor.count(), 1, 'Markdown tab must be editable');
  assert.equal(await editor.inputValue(), body);
  const save = page.getByRole('button', { name: '수정본 다운로드' });
  assert.ok(await save.isDisabled());
  assert.ok(await save.evaluate((e) => e.getBoundingClientRect().bottom <= innerHeight));
  await editor.fill('하나\n둘\n');
  await editor.selectText();
  await page.getByRole('button', { name: '체크리스트' }).click();
  assert.equal(await editor.inputValue(), '- [ ] 하나\n- [ ] 둘\n');
  const title = '수정한 제목 <예시>';
  await page.getByLabel('PR 제목').fill(title);
  await editor.fill('  ');
  assert.ok(await save.isDisabled());
  const tail = '\n\n' + body + '\n</textarea><img src=x onerror=alert(1)>\n';
  await editor.fill('확인한 내용' + tail);
  await editor.evaluate((e) => e.setSelectionRange(0, 6));
  await page.getByRole('button', { name: '굵게' }).click();
  const changed = '**확인한 내용**' + tail;
  assert.equal(await editor.inputValue(), changed);
  assert.equal(await page.locator('#preview strong').first().innerText(), '확인한 내용');
  assert.ok(await page.locator('#preview').isVisible());
  assert.ok(!(await page.locator('aside details').isVisible()));
  await page.getByRole('tab', { name: '미리보기' }).click();
  assert.equal(await page.locator('main > h1').textContent(), title);
  assert.equal(await page.locator('img,iframe,a[href^=javascript]').count(), 0);
  assert.equal(await page.locator('table').count(), 1);
  assert.equal(await page.evaluate(() => window.injected), undefined);
  const download = page.waitForEvent('download');
  await save.click();
  const data = JSON.parse(await readFile(await (await download).path(), 'utf8'));
  assert.deepEqual(data, { preview: source.id, title, body: changed });
  assert.equal(await readFile(path, 'utf8'), source.html);
  await page.getByRole('tab', { name: /Markdown/ }).click();
  for (const width of [768, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  }
  assert.deepEqual(errors, []);
});

test('import an offline edit into a fresh draft, never transfer approval or edit the target', async (t) => {
  const dir = await mkdtemp(join(tmpdir(), 'jing-import-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const file = (name) => join(dir, name);
  await writeFile(file('pr.json'), JSON.stringify(info));
  await writeFile(file('body.md'), body);
  const old = renderPr(info, body).id;
  const edit = { preview: old, title: '다시 확인', body: '## 제목\n\n수정한 글  \n' };
  const run = (...args) => spawnSync(process.execPath, ['preview.mjs', ...args], { encoding: 'utf8' });
  const apply = async (change, name = 'new') => {
    await writeFile(file('edit.json'), JSON.stringify(change));
    return run('apply', file('pr.json'), file('body.md'), file('edit.json'), file(name));
  };
  // An import always carries the entire body, not an instruction to patch a range.
  assert.notEqual((await apply({ preview: old, title: info.title, splice: [0, 0, 'x'] }, 'partial')).status, 0);
  const result = await apply(edit);
  assert.equal(result.status, 0, result.stderr);
  const next = renderPr({ ...info, title: edit.title }, edit.body);
  assert.equal(JSON.parse(result.stdout).preview, next.id);
  assert.notEqual(old, next.id);
  assert.equal(await readFile(file('new/pr.html'), 'utf8'), next.html);
  assert.deepEqual(JSON.parse(await readFile(file('new/pr.json'), 'utf8')), { ...info, title: edit.title });
  assert.equal(await readFile(file('new/body.md'), 'utf8'), edit.body);
  assert.equal(await readFile(file('body.md'), 'utf8'), body);
  assert.notEqual((await apply(edit)).status, 0);
  for (const bad of [
    { preview: next.id },
    { head: 'other' },
    { title: '' },
    { body: '  ' },
    { body: '\ud800' },
  ]) {
    assert.notEqual((await apply({ ...edit, ...bad }, 'bad')).status, 0);
    await assert.rejects(readFile(file('bad/pr.json')), { code: 'ENOENT' });
  }
  await writeFile(
    file('proof'),
    JSON.stringify({ verified: true, base: info.baseSha, candidate: info.candidate, branch: info.head }),
  );
  const check = (id) =>
    run(
      'pr',
      file('new/pr.json'),
      file('new/body.md'),
      file('new/pr.html'),
      '--check',
      id,
      '--verified',
      file('proof'),
    );
  assert.notEqual(check(old).status, 0);
  assert.equal(check(next.id).status, 0);
});

test(
  'save from the local editor, reopen it and reject stale or foreign writes',
  { timeout: 15000 },
  async (t) => {
    const dir = await mkdtemp(join(tmpdir(), 'jing-local-'));
    t.after(() => rm(dir, { recursive: true, force: true }));
    const meta = join(dir, 'pr.json');
    const md = join(dir, 'body.md');
    const out = join(dir, 'edits');
    await writeFile(meta, JSON.stringify(info));
    await writeFile(md, body);
    // Pause one GET after it reads metadata so a POST completes between the two reads.
    const hook = join(dir, 'pause.mjs');
    await writeFile(
      hook,
      `
    import fs from 'node:fs/promises';
    import { syncBuiltinESMExports } from 'node:module';
    const read = fs.readFile;
    let pause = false;
    process.once('message', () => { pause = true; process.send('ready'); });
    fs.readFile = async (...args) => {
      const data = await read(...args);
      if (pause && args[0] === process.argv[3]) {
        pause = false;
        process.send('reading');
        await new Promise(resolve => process.once('message', resolve));
      }
      return data;
    };
    syncBuiltinESMExports();
  `,
    );
    const server = spawn(
      process.execPath,
      ['--import', pathToFileURL(hook).href, 'preview.mjs', 'edit', meta, md, out],
      { stdio: ['ignore', 'pipe', 'pipe', 'ipc'] },
    );
    t.after(() => server.kill());
    const { value } = await server.stdout[Symbol.asyncIterator]().next();
    assert.ok(value, 'edit must start a loopback editor');
    const { url } = JSON.parse(value);
    const origin = new URL(url).origin;
    assert.equal(new URL(url).hostname, '127.0.0.1');
    assert.equal((await fetch(origin)).status, 404);
    const initial = renderPr(info, body).id;
    const attempt = (edit, from = origin) =>
      fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Origin: from },
        body: JSON.stringify({ preview: initial, title: '수정', body: '본문', ...edit }),
      });
    assert.equal((await attempt({}, 'https://example.org')).status, 403);
    assert.equal((await attempt({ head: 'main' })).status, 400);
    const browser = await chromium.launch({ channel: 'chrome' });
    t.after(() => browser.close());
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    page.setDefaultTimeout(4000);
    await page.goto(url);
    const changed = '## 직접 쓴 문장\n\n- [x] 그대로 유지  \n';
    await page.getByLabel('PR 제목').fill('직접 고친 제목');
    const raw = page.getByLabel('PR 본문', { exact: true });
    await raw.fill(changed);
    const message = () => new Promise((resolve) => server.once('message', resolve));
    const ready = message();
    server.send('pause');
    assert.equal(await ready, 'ready');
    const reading = message();
    const concurrent = fetch(url, { signal: AbortSignal.timeout(5000) });
    assert.equal(await reading, 'reading');
    await page.getByRole('button', { name: '수정본 저장' }).click();
    await page.getByText(/저장했습니다/).waitFor();
    const latest = async () => JSON.parse(await readFile(join(out, 'latest.json'), 'utf8'));
    server.send('resume');
    const concurrentHtml = await (await concurrent).text();
    assert.ok(concurrentHtml.includes(initial), 'GET must return both fields from the original snapshot');
    const first = await latest();
    const saved = { ...info, title: '직접 고친 제목' };
    assert.equal(first.preview, renderPr(saved, changed).id);
    assert.equal(await readFile(join(first.directory, 'body.md'), 'utf8'), changed);
    assert.deepEqual(JSON.parse(await readFile(join(first.directory, 'pr.json'), 'utf8')), saved);
    assert.equal((await attempt({})).status, 409);
    await page.reload();
    assert.equal(await raw.inputValue(), changed);
    await raw.fill('두 번째 저장');
    await raw.press('Control+s');
    await page.getByText(/저장했습니다/).waitFor();
    const second = await latest();
    assert.notEqual(first.directory, second.directory);
    assert.equal(await readFile(join(second.directory, 'body.md'), 'utf8'), '두 번째 저장');
    assert.equal(await readFile(join(first.directory, 'body.md'), 'utf8'), changed);
    assert.equal(await readFile(md, 'utf8'), body);
  },
);
