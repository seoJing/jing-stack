import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { chromium } from 'playwright';
import { renderReview, renderSourcePage } from './review-report.mjs';

const sample = () => ({
  title: '<PDF>',
  label: '확인용',
  summary: '설명',
  decision: '실기기 확인',
  risk: '실기기 미검증',
  base: 'a',
  candidate: 'b',
  requirements: [{ id: 'R1', title: '미리보기' }],
  cases: [
    {
      id: 'QA-01',
      requirement: 'R1',
      title: '자동 확인',
      environment: 'Chrome',
      method: '에뮬레이션',
      expected: '페이지 표시',
      observed: '표시됨',
      status: 'pass',
      evidence: ['E1'],
    },
    {
      id: 'QA-02',
      requirement: 'R1',
      title: '실기기 확인',
      environment: 'Galaxy',
      method: '실기기',
      expected: '페이지 표시',
      status: 'not-run',
    },
    {
      id: 'QA-03',
      requirement: 'R1',
      title: '차단 확인',
      environment: 'Safari',
      method: '실기기',
      expected: '원본 열림',
      status: 'blocked',
      observed: '장비 없음',
    },
    {
      id: 'QA-04',
      requirement: 'R1',
      title: '실패 확인',
      environment: 'Desktop',
      method: '자동',
      expected: '원본 열림',
      status: 'fail',
      observed: '열리지 않음',
      evidence: ['E1'],
    },
    {
      id: 'QA-05',
      requirement: 'R1',
      title: '이력 확인',
      environment: 'Desktop',
      method: '자동',
      expected: '원본 열림',
      status: 'unknown',
    },
  ],
  evidence: [{ id: 'E1', title: '실제 기록', base: 'a', candidate: 'b', note: '로컬 확인', media: [] }],
});

test('a product proof binds the named feature, not just the repository and revision', () => {
  const read = (name) =>
    JSON.parse(
      readFileSync(new URL('../../jing-search/examples/' + name + '.verified.json', import.meta.url)),
    );
  const report = sample();
  report.study = read('reveal');
  const { repo, revision } = report.study.sources[0];
  report.study.sources.push(read('pool').sources[0], read('flip').sources[0]);
  for (const key of [repo + '@' + revision, repo + '@' + revision + '#missing']) {
    report.evidence[0].source = key;
    assert.throws(() => renderReview(report), /missing source/);
  }
  report.evidence[0].source = repo + '@' + revision + '#pool';
  const html = renderReview(report);
  assert.equal((html.match(/이 작업에서 확인 · 실제 기록/g) ?? []).length, 1);
  assert.ok(html.indexOf('pool · ' + repo) < html.indexOf('이 작업에서 확인 · 실제 기록'));
  assert.match(html, /name="jing-checks" content="open"/);
});

test('rejects a pass without evidence and evidence from another candidate', () => {
  const bad = sample();
  bad.cases[0].id = ['QA-01'];
  assert.throws(() => renderReview(bad), /id/i);
  const a = sample();
  a.cases[0].evidence = [];
  assert.throws(() => renderReview(a), /evidence/i);
  const b = sample();
  b.evidence[0].candidate = 'stale';
  assert.throws(() => renderReview(b), /candidate/i);
  const c = sample();
  c.cases[0].evidence = ['missing'];
  assert.throws(() => renderReview(c), /evidence/i);
  const d = sample();
  d.evidence[0].media = [{ label: '외부', alt: '외부', src: 'https://example.invalid/private.png' }];
  assert.throws(() => renderReview(d), /media/i);
});

test('renders safe labels, truthful totals, and direct evidence links', async () => {
  const html = renderReview(sample());
  assert.ok(html.includes('&lt;PDF&gt;'));
  assert.ok(!html.includes('<PDF>'));
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    await page.setContent(html);
    for (const status of ['pass', 'not-run', 'blocked', 'fail', 'unknown']) {
      assert.equal(await page.locator(`[data-total="${status}"]`).textContent(), '1');
      assert.equal(await page.locator(`tr[data-status="${status}"]`).count(), 1);
    }
    const evidenceLink = page.locator('tr[data-status=pass] a[href="#E1"]');
    assert.equal(await evidenceLink.count(), 1);
    await evidenceLink.click();
    await page.getByRole('combobox', { name: 'QA 상태 필터' }).selectOption('not-run');
    assert.equal(await page.locator('tbody tr:visible').count(), 1);
    assert.equal(await page.locator('tbody tr:visible').getAttribute('data-status'), 'not-run');
    assert.equal(await page.locator('#E1').count(), 1);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  } finally {
    await browser.close();
  }
});
test('QA metadata distinguishes required checks from optional devices and uncovered requirements', () => {
  const input = sample();
  assert.match(renderReview(input), /name="jing-checks" content="open"/);
  input.cases = input.cases.slice(0, 2);
  input.cases[1].optional = true;
  const html = renderReview(input);
  assert.match(html, /name="jing-base" content="a"/);
  assert.match(html, /name="jing-candidate" content="b"/);
  assert.match(html, /name="jing-checks" content="ready"/);
  input.requirements.push({ id: 'R2', title: 'uncovered' });
  assert.match(renderReview(input), /name="jing-checks" content="open"/);
  input.cases[1].status = 'fail';
  input.cases[1].evidence = ['E1'];
  input.cases[1].observed = 'failure on an optional device';
  input.requirements.pop();
  assert.match(renderReview(input), /name="jing-checks" content="open"/);
});

test('trace and gate metadata are explicit, pinned and candidate-specific', () => {
  const input = sample();
  const scope = {
    candidate: 'b',
    base: 'a',
    paths: ['demo.php'],
    branch: 'feature',
    bytes: 2400,
    limit: 100000,
    local_images: {},
    max_rounds: 5,
    window_minutes: 120,
    review_plan: createHash('sha256')
      .update(JSON.stringify(['feature', ['demo.php'], [], 2400, 100000, 5, 120]))
      .digest('hex'),
  };
  const a = {
    repo: 'test/cli',
    revision: 'a'.repeat(40),
    observed: '<p>read</p>',
    take: 'target',
    leave: 'publish',
    revisit: 'growth',
    probe: 'try it',
    license: 'LICENSE',
    licenseSha256: 'a'.repeat(64),
    anchors: ['caller', 'implementation', 'test'].map((role, i) => ({
      role,
      path: 'demo.py',
      start: i + 1,
      end: i + 1,
      sha256: 'b'.repeat(64),
    })),
  };
  const study = { schema: 1, question: 'why?', local: 'baseline', sources: [a] };
  input.evidence[0].source = a.repo + '@' + a.revision;
  assert.throws(() => renderReview(input), /missing source/);
  const page = renderSourcePage(study);
  assert.match(page, /<h1>why\?<\/h1>/);
  assert.doesNotMatch(page, /name="jing-checks"|name="jing-plan"/);
  const report = renderReview({ ...input, scope, study });
  assert.match(report, /href="#E1">이 작업에서 확인/);
  assert.match(report, /https:\/\/github.com\/test\/cli\/blob\/a{40}\/demo\.py#L3-L3/);
  assert.match(report, /&lt;p&gt;read/);
  assert.match(report, /demo\.php/);
  assert.match(report, /최대 5회/);
  assert.match(report, /120분/);
  for (const change of [
    { bytes: 1200 },
    { max_rounds: 10 },
    { paths: ['other.php'] },
    { window_minutes: 240 },
  ])
    assert.throws(() => renderReview({ ...input, scope: { ...scope, ...change } }), /budget/);
  assert.throws(() => renderReview({ ...input, scope: { ...scope, candidate: 'stale' } }));
  a.repo = 'javascript:hello';
  assert.throws(() => renderReview({ ...input, study }));
  a.repo = 'test/cli';
  a.anchors.pop();
  assert.throws(() => renderReview({ ...input, study }));
});
