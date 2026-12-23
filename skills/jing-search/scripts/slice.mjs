// Local, structural REA graph adapter. Never executes, imports or fetches the observed program.
import { readFileSync, statSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { traverseApplicationFeature } from '../../jing-stack/upstream/rea/feature.mjs';

const usage =
  'node slice.mjs GRAPH.json (--seed ID [--seed ID] | --label EXACT | --symbol NAME) [--direction outgoing|incoming|both] [--stop ID]';
const maxBytes = 16 * 1024 * 1024;

function check(value, reason) {
  if (!value) throw new Error(reason);
}

function identifier(value) {
  check(
    typeof value === 'string' && /^[a-zA-Z0-9_./:#@-]{1,240}$/.test(value),
    'Invalid graph ID or relation.',
  );
  return value;
}

function unique(rows, key, limit) {
  check(Array.isArray(rows) && rows.length <= limit, 'Missing array or graph exceeds local budget.');
  const ids = new Set(rows.map((row) => identifier(row?.[key])));
  check(ids.size === rows.length, 'Duplicate graph ID.');
  return ids;
}

async function read(path) {
  if (path !== '-') {
    const stat = statSync(path);
    check(stat.isFile() && stat.size <= maxBytes, 'Use a graph file up to 16 MiB.');
    return JSON.parse(readFileSync(path, 'utf8'));
  }
  let total = 0;
  const chunks = [];
  for await (const chunk of process.stdin) {
    total += chunk.length;
    check(total <= maxBytes, 'Graph exceeds 16 MiB.');
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

function select(input, { seed, label, symbol, direction, stop }) {
  const graph = input?.normalized_result?.graph ?? input?.graph ?? input;
  const selection = input?.normalized_result?.source_selection ?? input?.source_selection;
  const status = graph?.coverage?.status;
  const ids = unique(graph?.nodes, 'node_id', 50000);
  unique(graph?.edges, 'edge_id', 100000);
  for (const row of graph.edges) {
    check(ids.has(row.source_node_id) && ids.has(row.target_node_id), 'Missing graph endpoint.');
    identifier(row.relation);
  }
  direction ??= symbol === undefined ? 'outgoing' : 'incoming';
  check(['outgoing', 'incoming', 'both'].includes(direction), 'Unknown traversal direction.');
  if (label !== undefined || symbol !== undefined) {
    check(!seed.length && (symbol === undefined || label === undefined), 'Use only one seed selector.');
    if (symbol !== undefined)
      check(/^[A-Za-z_$][\w$]{0,119}$/.test(symbol), 'Use one JavaScript identifier.');
    else check(label.trim().length > 0 && label.length <= 240, 'Use a non-empty label.');
    const matches = (value) =>
      typeof value === 'string' &&
      (symbol === undefined ? value === label : value.split(/[^\w$]+/).includes(symbol));
    const hits = graph.nodes.filter(
      (n) => Array.isArray(n.observations) && n.observations.some((o) => matches(o?.label)),
    );
    check(hits.length === 1, 'Expected one matching node. Inspect the graph and select a node ID.');
    seed = [hits[0].node_id];
  }
  for (const list of [seed, stop]) {
    check(
      new Set(list).size === list.length && list.every((id) => ids.has(id)),
      'Unknown or duplicate seed/stop ID.',
    );
  }
  check(seed.length > 0 && !seed.some((id) => stop.includes(id)), 'Specify distinct seed and stop IDs.');
  const { nodes, edges, predecessors } = traverseApplicationFeature(graph, seed, direction, new Set(stop));
  // Only return opaque identifiers, not labels, locations, observed code, or private artifact data.
  return {
    schema: 1,
    direction,
    seeds: seed,
    stops: stop,
    nodes: nodes.map((n) => n.node_id),
    edges: edges.map((e) => e.edge_id),
    predecessors: Object.fromEntries(predecessors),
    omitted: { nodes: graph.nodes.length - nodes.length, edges: graph.edges.length - edges.length },
    coverage: ['complete', 'partial', 'unknown'].includes(status) ? status : 'unknown',
    truncated: typeof graph.coverage?.truncated === 'boolean' ? graph.coverage.truncated : null,
    unselectedFiles:
      Number.isSafeInteger(selection?.unselected_files) && selection.unselected_files >= 0
        ? selection.unselected_files
        : null,
    reportedLimitations: Array.isArray(graph.limitations) ? graph.limitations.length : null,
    scope: 'supplied structural graph only',
  };
}

try {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      seed: { type: 'string', multiple: true, default: [] },
      label: { type: 'string' },
      symbol: { type: 'string' },
      stop: { type: 'string', multiple: true, default: [] },
      direction: { type: 'string' },
      help: { type: 'boolean', short: 'h' },
    },
  });
  if (values.help) console.log(usage);
  else {
    check(positionals.length === 1, usage);
    console.log(JSON.stringify(select(await read(positionals[0]), values), null, 2));
  }
} catch (error) {
  console.error('No feature slice.', error instanceof SyntaxError ? 'Invalid JSON.' : error.message);
  process.exitCode = 2;
}
