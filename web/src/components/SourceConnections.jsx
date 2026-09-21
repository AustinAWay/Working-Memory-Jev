import { useLayoutEffect, useState } from 'react';
import { layoutConnections, sourceSlices } from '../lib/connection-layout.js';
import { RELATION_LABELS } from '../lib/semantic-connections.js';

function describe(path) {
  const from = path.fromSource?.text ?? path.fromId, to = path.toSource?.text ?? path.toId;
  return `${from} — ${RELATION_LABELS[path.relation] || path.relation} — ${to}`;
}

function measureConnections(container, connections) {
  const box = container.getBoundingClientRect();
  const elements = [...container.querySelectorAll('[data-source-start][data-source-end]')];
  const textSpans = elements.map(element => ({start: Number(element.dataset.sourceStart), end: Number(element.dataset.sourceEnd)}));
  const sources = new Map(connections.flatMap(edge => [[edge.fromId,edge.from], [edge.toId,edge.to]]));
  const sourceRects = new Map();
  for (const [id, source] of sources) {
    const rects = [];
    for (const slice of sourceSlices(source, textSpans)) {
      // The only child is source text. Slot badges are siblings outside the span.
      const textNode = elements[slice.index].firstChild;
      if (!textNode || textNode.nodeType !== 3 || slice.end > textNode.length) continue;
      const range = container.ownerDocument.createRange();
      range.setStart(textNode, slice.start);
      range.setEnd(textNode, slice.end);
      for (const rect of range.getClientRects()) if (rect.width > 0 && rect.height > 0) {
        rects.push({left: rect.left-box.left, top: rect.top-box.top, right: rect.right-box.left, bottom: rect.bottom-box.top});
      }
    }
    sourceRects.set(id, rects);
  }
  return {width:box.width,height:box.height,paths:layoutConnections(connections,sourceRects,box.width)};
}

export default function SourceConnections({ containerRef, connections, layoutKey }) {
  const [layout, setLayout] = useState({width:0,height:0,paths:[]});
  useLayoutEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const win = container.ownerDocument.defaultView;
    let cancelled = false;
    let frame = null;
    const measure = () => {
      frame = null;
      if (!cancelled) setLayout(measureConnections(container, connections));
    };
    const schedule = () => {
      if (frame === null && !cancelled) frame = win.requestAnimationFrame(measure);
    };
    measure();
    const observer = win.ResizeObserver ? new win.ResizeObserver(schedule) : null;
    observer?.observe(container);
    win.addEventListener('resize', schedule);
    // Coordinates are container-relative; this also covers scrollable ancestors.
    win.addEventListener('scroll', schedule, true);
    const fonts = container.ownerDocument.fonts;
    fonts?.ready.then(schedule);
    fonts?.addEventListener?.('loadingdone', schedule);
    return () => {
      cancelled = true;
      if (frame !== null) win.cancelAnimationFrame(frame);
      observer?.disconnect();
      win.removeEventListener('resize', schedule);
      win.removeEventListener('scroll', schedule, true);
      fonts?.removeEventListener?.('loadingdone', schedule);
    };
  }, [containerRef, connections, layoutKey]);

  if (!layout.paths.length || !layout.width || !layout.height) return null;
  return <svg className="source-connections" width={layout.width} height={layout.height} viewBox={`0 0 ${layout.width} ${layout.height}`} aria-hidden="true" focusable="false">
    {layout.paths.map(path => <g key={path.key} className={`source-connection relation-${path.relation || 'unknown'} ${path.certainty === 'supported' ? 'supported' : 'uncertain'}`} data-from-id={path.fromId} data-to-id={path.toId}>
      <path className="source-connection-hit" d={path.d} vectorEffect="non-scaling-stroke"><title>{describe(path)}</title></path>
      <path className="source-connection-line" d={path.d} vectorEffect="non-scaling-stroke" />
      <circle cx={path.from.x} cy={path.from.y} r="1.8" />
      <circle cx={path.to.x} cy={path.to.y} r="1.8" />
    </g>)}
  </svg>;
}
