// MIT © 2026 morluto. See LICENSE in this folder.
// Port of morluto/rea@bf7edeb7805e5867ae9feb9f92fb9cdd7554e7c7, src/domain/javascript/
// javascriptFeatureGraphIndex.ts:63–90 and javascriptFeatureTraversal.ts:23–77.
// Jing Stack: ES module, standalone helpers, no graph cache, optional stop nodes.
// JS string comparisons use UTF-16. The upstream graph IDs are ASCII.
function compareUnicodeCodePoints(left, right) {
  return left < right ? -1 : Number(left > right);
}

function sortByStringKey(values, key) {
  values.sort((left, right) => compareUnicodeCodePoints(left[key], right[key]));
}

function appendToMapList(map, key, item) {
  if (!map.has(key)) map.set(key, []);
  map.get(key).push(item);
}

export const buildFeatureAdjacency = (
  edges,
  direction,
) => {
  const adjacency = new Map();
  for (const edge of edges) {
    if (direction !== "incoming")
      appendToMapList(adjacency, edge.source_node_id, {
        edge,
        nextNodeId: edge.target_node_id,
        ascends: false,
      });
    if (direction !== "outgoing")
      appendToMapList(adjacency, edge.target_node_id, {
        edge,
        nextNodeId: edge.source_node_id,
        ascends: direction === "both" && edge.relation === "contains",
      });
  }
  for (const entries of adjacency.values())
    if (entries.length > 1)
      entries.sort(
        (left, right) =>
          compareUnicodeCodePoints(left.edge.edge_id, right.edge.edge_id) ||
          compareUnicodeCodePoints(left.nextNodeId, right.nextNodeId),
      );
  return adjacency;
};

export const traverseApplicationFeature = (
  graph,
  seedNodeIds,
  direction,
  stopNodeIds = new Set(),
) => {
  const nodeById = new Map(graph.nodes.map((node) => [node.node_id, node]));
  const adjacency = buildFeatureAdjacency(graph.edges, direction);
  const visited = new Set(seedNodeIds);
  const retainedEdges = new Map();
  const predecessors = new Map();
  const ascendedOnly = new Set();
  const queue = [...seedNodeIds];
  for (let offset = 0; offset < queue.length; offset += 1) {
    const current = queue[offset];
    if (current === undefined || stopNodeIds.has(current)) continue;
    const confined = ascendedOnly.has(current);
    for (const entry of adjacency.get(current) ?? []) {
      if (confined && !entry.ascends) continue;
      retainedEdges.set(entry.edge.edge_id, entry.edge);
      const next = entry.nextNodeId;
      if (!nodeById.has(next)) continue;
      const nextConfined = confined || entry.ascends;
      if (visited.has(next) && (nextConfined || !ascendedOnly.has(next)))
        continue;
      if (!visited.has(next)) {
        visited.add(next);
        predecessors.set(next, {
          previousNodeId: current,
          edgeId: entry.edge.edge_id,
        });
      }
      if (nextConfined) ascendedOnly.add(next);
      else ascendedOnly.delete(next);
      queue.push(next);
    }
  }
  const nodes = [];
  for (const nodeId of visited) {
    const node = nodeById.get(nodeId);
    if (node !== undefined) nodes.push(node);
  }
  if (nodes.length > 1) sortByStringKey(nodes, "node_id");
  const edges = [...retainedEdges.values()];
  if (edges.length > 1) sortByStringKey(edges, "edge_id");
  return {
    nodes,
    edges,
    predecessors,
  };
};
