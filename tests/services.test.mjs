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
