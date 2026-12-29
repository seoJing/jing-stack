import { strict as assert } from 'node:assert';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { acceptOnce, pileOrigin } from '../skills/jing-search/examples/baseline.mjs';
import { traverseApplicationFeature } from '../skills/jing-stack/upstream/rea/feature.mjs';
import { renderSourcePage } from '../skills/jing-stack/evidence/review-report.mjs';

const script = fileURLToPath(new URL('../skills/jing-search/scripts/slice.mjs', import.meta.url));
function graph(list, extra = []) {
  return {
    nodes: [...new Set([...list.flatMap((x) => x.slice(0, 2)), ...extra])].map((node_id) => ({
      node_id,
      observations: [{ label: 'private-' + node_id }],
    })),
    edges: list.map(([source_node_id, target_node_id, relation = 'calls'], i) => ({
      edge_id: 'e' + i,
      source_node_id,
      target_node_id,
      relation,
    })),
    limitations: ['private detail'],
  };
}

function run(data, args, ok = true) {
  const result = spawnSync(process.execPath, [script, '-', ...args], {
    input: JSON.stringify(data),
    encoding: 'utf8',
    timeout: 10000,
  });
  assert.equal(result.status, ok ? 0 : 2, result.stderr);
  if (!ok) {
    assert.equal(result.stdout, '');
    return;
  }
  assert.doesNotMatch(result.stdout, /private-/);
  return JSON.parse(result.stdout);
}

test('REA bidirectional traversal cannot reach a sibling just because the file is shared', () => {
  const data = graph([
    ['file', 'motion', 'contains'],
    ['file', 'chat', 'contains'],
    ['motion', 'rotate'],
    ['chat', 'save'],
  ]);
  const input = { normalized_result: { graph: data } };
  const res = run(input, ['--label', 'private-rotate', '--direction', 'both']);
  assert.deepEqual(res.nodes, ['file', 'motion', 'rotate']);
  assert.deepEqual(res.edges, ['e0', 'e2']);
  assert.equal(res.predecessors.file.previousNodeId, 'motion');
  assert.equal(res.reportedLimitations, 1);
  assert.deepEqual(res.omitted, { nodes: 2, edges: 2 });
  assert.deepEqual(run(data, ['--seed', 'rotate']).nodes, ['rotate']);
  assert.deepEqual(run({ graph: data }, ['--seed', 'rotate', '--direction', 'incoming']).nodes, res.nodes);
});

test('a direct later call reopens a previously ascended container, cycles terminate', () => {
  const data = graph([
    ['parent', 'start', 'contains'],
    ['start', 'other'],
    ['other', 'bridge'],
    ['bridge', 'parent'],
    ['parent', 'picked'],
    ['picked', 'other'],
  ]);
  const result = traverseApplicationFeature(data, ['start'], 'both');
  assert.deepEqual(
    result.nodes.map((n) => n.node_id),
    ['bridge', 'other', 'parent', 'picked', 'start'],
  );
  assert.deepEqual(
    result.edges.map((e) => e.edge_id),
    ['e0', 'e1', 'e2', 'e3', 'e4', 'e5'],
  );
  const stopped = run(data, ['--seed', 'start', '--stop', 'bridge']);
  assert.deepEqual(stopped.nodes, ['bridge', 'other', 'start']);
  assert.equal(stopped.predecessors.bridge.edgeId, 'e2');
  const direct = graph([
    ['parent', 'start', 'contains'],
    ['start', 'other'],
    ['other', 'bridge'],
    ['bridge', 'parent'],
    ['parent', 'picked'],
  ]);
  assert.ok(traverseApplicationFeature(direct, ['start'], 'both').nodes.some((n) => n.node_id === 'picked'));
});

test('a symbol follows callers, avoids co-exported functions and carries partial REA coverage', () => {
  const data = graph([
    ['screen', 'module', 'imports'],
    ['module', 'geometry', 'exposes'],
    ['module', 'receipt', 'exposes'],
  ]);
  data.nodes.find((n) => n.node_id === 'geometry').observations[0].label =
    'baseline.mjs:pileOrigin:return-shapes';
  data.coverage = { status: 'partial', truncated: false };
  const input = { normalized_result: { graph: data, source_selection: { unselected_files: 1 } } };
  const result = run(input, ['--symbol', 'pileOrigin']);
  assert.deepEqual(result.nodes, ['geometry', 'module', 'screen']);
  assert.equal(result.direction, 'incoming');
  assert.equal(result.coverage, 'partial');
  assert.equal(result.truncated, false);
  assert.equal(result.unselectedFiles, 1);
  const broad = run(input, ['--symbol', 'pileOrigin', '--direction', 'both']);
  assert.ok(broad.nodes.includes('receipt'));
  run(input, ['--symbol', 'pile'], false);
  run(input, ['--symbol', 'pileOrigin', '--label', 'baseline'], false);
});

test('invalid graphs, duplicate IDs, ambiguous labels and missing seeds fail without a partial slice', () => {
  const data = graph([
    ['a', 'b'],
    ['b', 'c'],
  ]);
  for (const args of [
    [],
    ['--seed', 'missing'],
    ['--seed', 'a', '--stop', 'a'],
    ['--label', 'private'],
    ['--seed', 'a', '--direction', 'all'],
  ])
    run(data, args, false);
  data.nodes[1].observations[0].label = 'private-a';
  run(data, ['--label', 'private-a'], false);
  run({ ...data, nodes: [...data.nodes, data.nodes[0]] }, ['--seed', 'a'], false);
  run({ ...data, edges: [...data.edges, data.edges[0]] }, ['--seed', 'a'], false);
  run({ ...data, nodes: data.nodes.slice(0, 2) }, ['--seed', 'a'], false);
});

test('card origins meet at the same center after a resize, even/odd fans are symmetric', () => {
  for (const n of [1, 2, 3, 4, 5]) {
    const parent = { left: 14, top: 30, width: 600, height: 160 };
    const angles = [];
    for (let i = 0; i < n; i++) {
      const card = { left: 25 + i * 120, top: 50, width: 80, height: 120 };
      const { x, y, angle } = pileOrigin(parent, card, i, n, 1.5, 0.5);
      assert.equal(card.left + card.width / 2 + 1.5 * x, 314);
      assert.equal(card.top + card.height / 2 + 0.5 * y, 110);
      angles.push(angle);
    }
    assert.equal(
      angles.reduce((a, b) => a + b),
      0,
    );
    assert.throws(() => pileOrigin(parent, parent, n, n), /Invalid/);
    assert.throws(() => pileOrigin(parent, parent, 0, n, 0, 1), /Invalid/);
  }
});

test('presentation and repeated receipt cannot alter the original result, including zero visible cards', () => {
  const ids = ['A', 'A', 'B'];
  const receipt = acceptOnce(null, ids, (id) => id === 'B');
  ids.length = 0;
  assert.deepEqual(receipt.owned, ['A', 'A', 'B']);
  assert.deepEqual(receipt.visible, ['B']);
  assert.equal(
    acceptOnce(receipt, ['C'], () => assert.fail()),
    receipt,
  );
  assert.throws(() => receipt.visible.push('X'));
  assert.throws(() => acceptOnce(null, [], Boolean));
  assert.deepEqual(acceptOnce(null, ['A'], () => false).visible, []);
});

test('product reports separate absent tests, missing license and untrusted narrative from execution', () => {
  const get = (name) =>
    JSON.parse(
      readFileSync(new URL('../skills/jing-search/examples/' + name + '.verified.json', import.meta.url)),
    );
  const study = get('draw');
  const product = study.sources[0].product;
  product.unknown = '<script>alert(1)</script>';
  const page = renderSourcePage(study);
  assert.match(page, /&lt;script&gt;/);
  assert.match(page, /원문 추출 제외/);
  assert.match(page, /별도 화면 관찰 기록/);
  assert.match(page, /획득 10장 · 팩 이력 1건/);
  assert.match(page, /원본 테스트는 찾지 못했습니다/);
  assert.doesNotMatch(page, /<script>|name="jing-checks"|name="jing-plan"/);
  for (const change of [
    { tests: 'located' },
    { url: 'javascript:alert(1)' },
    { url: 'https://demo.org/">' },
    { entry: 'unknown' },
    { connections: [['open', 'missing']] },
    { identity: { ...product.identity, sha256: 'x' } },
  ]) {
    const source = get('draw');
    Object.assign(source.sources[0].product, change);
    assert.throws(() => renderSourcePage(source));
  }
  assert.match(renderSourcePage(get('pool')), /원본 테스트 위치/);
});

test('traffic observations show only bounded status counts for a selected code anchor', () => {
  const study = JSON.parse(
    readFileSync(new URL('../skills/jing-search/examples/pool.verified.json', import.meta.url)),
  );
  const product = study.sources[0].product;
  assert.doesNotMatch(renderSourcePage(study), /통신 관찰/);
  const ok = { status: 200, count: 2, body: 'private-body' };
  const traffic = { node: 'route', method: 'POST', responses: [ok, { status: null, count: 1 }] };
  product.traffic = { ...traffic, url: 'private-url' };
  const page = renderSourcePage(study);
  assert.match(page, /통신 관찰.*<code>route<\/code> · POST · HTTP 200 2건 · 상태 미확인 1건/);
  assert.match(page, /해당 코드가 요청을 보냈는지는 확인되지 않았습니다/);
  assert.doesNotMatch(page, /private-(url|body)/);
  product.traffic = { ...traffic, node: 'send', responses: [] };
  assert.match(renderSourcePage(study), /일치 기록 없음/);
  for (const change of [
    { node: 'missing' },
    { node: 'count' }, // A test anchor is not an application call.
    { method: 'private-method' },
    { responses: [ok, ok] },
    { responses: [{ status: 600, count: 1 }] },
    { responses: [{ status: '200', count: 1 }] },
    { responses: [{ status: 200, count: 0 }] },
    { responses: [ok, { status: 404, count: 99 }] },
  ]) {
    product.traffic = { ...traffic, ...change };
    assert.throws(() => renderSourcePage(study), /Invalid traffic/);
  }
});

test('one public UI observation is distinct from a separate implementation and test evidence', () => {
  const observation = {
    method: 'Fixture browser', steps: [{ action: 'Open <card>', result: '0 → 1 <script>' }], limit: 'One screen',
  };
  const ui = {
    name: 'Demo & Co', url: 'https://example.org/cards', focus: 'open', observation,
    take: 'Reveal', leave: 'Storage', revisit: 'Sync', probe: 'Repeat', unknown: 'Internal state',
  };
  const study = { schema: 1, question: 'How?', local: 'One pack', sources: [], ui };
  const html = renderSourcePage(study);
  assert.match(html, /화면 관찰 1건/);
  assert.match(html, /href="https:\/\/example.org\/cards"/);
  assert.match(html, /Demo &amp; Co/);
  assert.match(html, /Open &lt;card&gt;.*0 → 1 &lt;script&gt;/);
  assert.match(html, /관찰 한계 · One screen/);
  assert.match(html, /미확인<\/dt><dd>Internal state/);
  assert.doesNotMatch(html, /<script>|코드 선례|고정한 소스|name="jing-checks"/);
  observation.performance = { fetch: 0, xhr: 1, elapsedMs: 123, appeared: true, body: 'private-value' };
  const measured = renderSourcePage(study);
  assert.match(measured, /클릭 시도부터 표시 확인까지 123ms · fetch 0건 · XHR 1건/);
  assert.match(measured, /백그라운드 통신.*인과관계.*응답 내용.*서버 지연/);
  assert.doesNotMatch(measured, /private-value/);
  const { sources } = JSON.parse(
    readFileSync(new URL('../skills/jing-search/examples/flip.verified.json', import.meta.url)),
  );
  assert.match(renderSourcePage({ ...study, sources }), /별도 구현 비교[\s\S]*react-card-flip/);
  for (const url of ['http://example.org/', 'https://127.0.0.1/', 'https://a.internal/', 'https://example.org/?token=x'])
    assert.throws(() => renderSourcePage({ ...study, ui: { ...ui, url } }));
  observation.steps.push(observation.steps[0]);
  assert.throws(() => renderSourcePage(study));
});

test('unavailable browser counts never become zero or a confirmed display', () => {
  const study = JSON.parse(
    readFileSync(new URL('../skills/jing-search/examples/draw.verified.json', import.meta.url)),
  );
  const note = study.sources[0].product.observation;
  assert.doesNotMatch(renderSourcePage(study), /클릭 시도부터/);
  const unavailable = { fetch: null, xhr: null, elapsedMs: 5000, appeared: false };
  note.performance = unavailable;
  const html = renderSourcePage(study);
  assert.match(html, /관찰 종료\(표시 미확인\)까지 5000ms · 통신 관찰 불가/);
  assert.doesNotMatch(html, /fetch 0건|XHR 0건/);
  for (const change of [{ fetch: 0 }, { xhr: 1 }, { fetch: -1, xhr: 2 }, { elapsedMs: 0.5 }, { appeared: 1 }]) {
    note.performance = { ...unavailable, ...change };
    assert.throws(() => renderSourcePage(study), /Invalid browser performance/);
  }
});

test('a local test click requires a local source and shows the independent UI outcome', () => {
  const study = JSON.parse(
    readFileSync(new URL('../skills/jing-search/examples/pool.verified.json', import.meta.url)),
  );
  const source = study.sources[0];
  const ui = { button: 'open', result: 'ready', appeared: true, blocked: false };
  source.product.traffic = { node: 'route', method: 'POST', responses: [], ui };
  assert.throws(() => renderSourcePage(study)); // Public URLs cannot carry a local click.
  source.product.url = '/demo';
  assert.throws(() => renderSourcePage(study));
  source.repo = 'local';
  const html = renderSourcePage(study);
  assert.match(html, /로컬 테스트 앱/);
  assert.doesNotMatch(html, /href="\/demo"/);
  assert.match(html, /open<\/code> 1회 클릭 · <code>ready<\/code> 숨김 → 표시 확인 · 범위 밖 요청 차단 없음/);
  assert.match(html, /일치 기록 없음/);
  source.product.traffic.ui = { ...ui, appeared: false, blocked: true };
  assert.match(renderSourcePage(study), /표시 미확인 · 범위 밖 요청 차단 있음/);
  for (const change of [{ result: 'open' }, { button: 'a b' }, { appeared: 1 }, { blocked: 'no' }]) {
    source.product.traffic.ui = { ...ui, ...change };
    assert.throws(() => renderSourcePage(study));
  }
  source.product.traffic.ui = ui;
  for (const url of ['//example.org', '/demo/../other', '/demo/./other', '/demo?key=x']) {
    source.product.url = url;
    assert.throws(() => renderSourcePage(study));
  }
});
