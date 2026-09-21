const isSpan = span => Number.isInteger(span?.start) && Number.isInteger(span?.end) && span.start >= 0 && span.end > span.start;
const isRect = rect => rect && ['left', 'top', 'right', 'bottom'].every(key => Number.isFinite(rect[key])) && rect.right > rect.left && rect.bottom > rect.top;
const center = rect => ({x: (rect.left + rect.right) / 2, y: rect.top - 2});
const rounded = value => Math.round(value * 100) / 100;

/** Intersections use JavaScript/DOM UTF-16 offsets, never word-string matching. */
export function sourceSlices(source, textSpans) {
  if (!isSpan(source)) return [];
  return textSpans.flatMap((span, index) => {
    if (!isSpan(span) || span.end <= source.start || span.start >= source.end) return [];
    return [{index, start: Math.max(source.start, span.start) - span.start, end: Math.min(source.end, span.end) - span.start}];
  });
}

export function mostConnectedGroup(step) {
  if (!step?.groups?.length) return null;
  const groupIds = new Set(step.groups.map(group => group.id));
  const counts = new Map();
  for (const edge of step.connections || []) {
    for (const id of new Set(edge.groupIds || [edge.groupId])) {
      if (groupIds.has(id)) counts.set(id, (counts.get(id) || 0) + 1);
    }
  }
  return step.groups.reduce((best, group) => (counts.get(group.id) || 0) > (counts.get(best.id) || 0) ? group : best).id;
}

/**
 * Every accepted connection in the passage, once each, with its source
 * endpoints resolved from the first reading step that carries it. The trace
 * repeats a connection in every step where it stays active; the passage view
 * draws it once.
 */
export function passageConnections(trace) {
  const seen = new Set();
  const edges = [];
  for (const step of trace?.steps || []) {
    const sources = new Map(step.groups.flatMap(group => group.sources.map(source => [source.id, source])));
    for (const connection of step.connections || []) {
      const key = connection.judgmentKey || `${connection.fromId}-${connection.toId}-${connection.relation}`;
      if (seen.has(key)) continue;
      const from = sources.get(connection.fromId), to = sources.get(connection.toId);
      if (!from || !to) continue;
      seen.add(key);
      edges.push({...connection, from, to, stepId: step.id});
    }
  }
  return edges;
}

function closestFragments(fromRects, toRects) {
  let best = null;
  for (const from of fromRects.filter(isRect)) for (const to of toRects.filter(isRect)) {
    const a = center(from), b = center(to);
    const sameLine = Math.abs(from.top - to.top) <= Math.min(from.bottom - from.top, to.bottom - to.top) * 0.4;
    const cost = Math.abs(a.x - b.x) + Math.abs(a.y - b.y) * 3;
    if (!best || cost < best.cost) best = {a, b, sameLine, cost};
  }
  return best;
}

/** No arrowheads: relation labels alone do not establish an arrow's direction. */
export function connectionPath(fromRects, toRects, width, lane = 0) {
  const pair = closestFragments(fromRects, toRects);
  if (!pair || !Number.isFinite(width) || width <= 0) return null;
  const {a, b, sameLine} = pair;
  const level = Math.max(0, lane) % 4;
  const rise = 10 + level * 3;
  const topA = Math.max(1, a.y - rise), topB = Math.max(1, b.y - rise);
  const p = value => rounded(value);
  let d;
  if (sameLine) {
    // Overlapping exact mentions still need two distinct attachment points.
    const spread = Math.abs(a.x - b.x) < 3 ? 3 : 0;
    const ax = Math.max(1, a.x - spread), bx = Math.min(width - 1, b.x + spread);
    d = `M ${p(ax)} ${p(a.y)} C ${p(ax)} ${p(topA)} ${p(bx)} ${p(topB)} ${p(bx)} ${p(b.y)}`;
    return {d, from: {x:ax,y:a.y}, to: {x:bx,y:b.y}, sameLine:true};
  }
  const left = 3 + level * 3;
  const right = Math.max(left, width - left);
  const gutter = a.x + b.x < width ? left : right;
  d = `M ${p(a.x)} ${p(a.y)} C ${p(a.x)} ${p(topA)} ${p(gutter)} ${p(topA)} ${p(gutter)} ${p(topA)} L ${p(gutter)} ${p(topB)} C ${p(gutter)} ${p(topB)} ${p(b.x)} ${p(topB)} ${p(b.x)} ${p(b.y)}`;
  return {d, from:a, to:b, sameLine:false};
}

/** Rect maps cannot introduce edges: only explicit input connections are drawn. */
export function layoutConnections(connections, sourceRects, width) {
  // Lanes are assigned per text line, so two paths anchored above the same
  // line never share a horizontal run and read as one continuous line.
  const lanes = new Map();
  const lineKey = y => Math.round(y / 8);
  const laneFor = (...ys) => {
    const keys = [...new Set(ys.map(lineKey))];
    const lane = Math.max(0, ...keys.map(key => lanes.get(key) || 0));
    for (const key of keys) lanes.set(key, lane + 1);
    return lane;
  };
  return connections.flatMap((edge, index) => {
    const from = sourceRects.get(edge.fromId) || [], to = sourceRects.get(edge.toId) || [];
    const probe = connectionPath(from, to, width, 0);
    if (!probe) return [];
    const lane = laneFor(probe.from.y, probe.to.y);
    const route = lane ? connectionPath(from, to, width, lane) : probe;
    return [{...edge, fromSource: edge.from, toSource: edge.to, ...route, lane,
      key:`${edge.groupId}-${edge.fromId}-${edge.toId}-${index}`}];
  });
}
