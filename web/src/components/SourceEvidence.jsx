import { evidenceParts } from '../lib/evidence.js';

export function HighlightedSource({ passage, segment, evidence }) {
  return evidenceParts(passage, segment, evidence).map((part, index) => part.marked
    ? <mark key={index}>{part.text}</mark>
    : <span key={index}>{part.text}</span>);
}

export default function SourceEvidence({ analysis, selectedId, onSelect }) {
  return <div className="source-evidence">
    <nav className="segment-rail" aria-label="Passage segments">
      {analysis.segments.map((segment, index) => <button type="button" key={segment.id}
        className={`rail-point ${selectedId === segment.id ? 'selected' : ''} ${segment.status}`}
        onClick={() => onSelect(segment.id)} aria-current={selectedId === segment.id ? 'step' : undefined}
        aria-label={`Segment ${index + 1}: ${segment.status === 'clear' ? 'no flag' : segment.status === 'review' ? 'uncertain, review' : 'attention suggested'}`}>
        <span>{index + 1}</span>
      </button>)}
    </nav>
    <div className="map-legend" aria-label="Review status legend">
      <span><i className="legend-dot attention" aria-hidden="true" />Possible bottleneck</span>
      <span><i className="legend-dot review" aria-hidden="true" />Needs judgment</span>
      <span><i className="legend-dot clear" aria-hidden="true" />No flag</span>
    </div>
    <div className="segment-list" aria-label="Source passage">
      {analysis.segments.map((segment, index) => <button type="button" className={`segment-row ${selectedId === segment.id ? 'selected' : ''} ${segment.status}`} key={segment.id} onClick={() => onSelect(segment.id)} aria-pressed={selectedId === segment.id}>
        <span className="segment-number">{index + 1}</span>
        <span className="segment-copy"><HighlightedSource passage={analysis.passage} segment={segment} evidence={segment.flags.flatMap(flag => flag.evidence)} /></span>
      </button>)}
    </div>
  </div>;
}
