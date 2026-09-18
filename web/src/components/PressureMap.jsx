import { ArrowUpLeft, ChevronRight, CircleHelp } from 'lucide-react';
import { reviewCount, reviewHeading } from '../lib/evidence.js';
import SourceEvidence from './SourceEvidence.jsx';

function FlagDetail({ flag, includeSuggestion = false }) {
  return <details className={`reason-row ${flag.certainty === 'uncertain' ? 'uncertain' : ''}`}>
    <summary>
      <span className="reason-label">{flag.certainty === 'uncertain' && <CircleHelp size={15} aria-hidden="true" />}<span>{flag.label}{flag.certainty === 'uncertain' && <small>Needs your judgment</small>}</span></span>
      <span className="evidence-chips">{flag.evidence.map((span, index) => <span className="evidence-chip" key={`${span.start}-${index}`}>{span.text}</span>)}<ChevronRight size={15} className="details-chevron" aria-hidden="true" /></span>
    </summary>
    <div className="reason-explanation"><p>{flag.detail}</p>{includeSuggestion && flag.suggestion && <p className="uncertain-suggestion">{flag.suggestion}</p>}</div>
  </details>;
}

export default function PressureMap({ analysis, selectedId, onSelect, comparison }) {
  const count = reviewCount(analysis);
  const segment = analysis.segments.find(item => item.id === selectedId) || analysis.segments[0];
  const supported = segment.flags.filter(flag => flag.certainty === 'supported');
  const uncertain = segment.flags.filter(flag => flag.certainty === 'uncertain');
  const primaryFlags = supported.length ? supported : uncertain;
  const suggestions = [...new Set(primaryFlags.map(flag => flag.suggestion).filter(Boolean))];
  return <>
    <div className="result-heading">
      <h2>{reviewHeading(analysis)}</h2>
      <p>{count > 0 ? `${count} ${count === 1 ? 'place' : 'places'} to review in this passage.` : 'No supported bottleneck was flagged in this passage.'}</p>
      {comparison && <p className="comparison">Previous run: {comparison.count} of {comparison.segments} segments to review. This run: {count} of {analysis.segments.length}.</p>}
    </div>
    <SourceEvidence analysis={analysis} selectedId={segment.id} onSelect={onSelect} />
    <section className="evidence-detail" aria-labelledby="at-this-point">
      <h3 id="at-this-point">At this point</h3>
      {segment.flags.length ? <>
        <div className="reason-list">{primaryFlags.map(flag => <FlagDetail flag={flag} key={flag.id} />)}</div>
        {supported.length > 0 && uncertain.length > 0 && <details className="uncertain-checks">
          <summary><CircleHelp size={14} aria-hidden="true" />{uncertain.length} other {uncertain.length === 1 ? 'check needs' : 'checks need'} your judgment<ChevronRight size={14} className="details-chevron" aria-hidden="true" /></summary>
          <div className="reason-list">{uncertain.map(flag => <FlagDetail flag={flag} key={flag.id} includeSuggestion />)}</div>
        </details>}
      </> : <div className="quiet-state">No issue was flagged here. Check the source concepts and assumptions in Slot scenarios before drawing a conclusion.</div>}
      {segment.dependencies.length > 0 && <div className="dependencies">
        <h4>Connections to earlier ideas</h4>
        {segment.dependencies.map((dependency, index) => {
          const source = analysis.segments.find(item => item.id === dependency.source_segment_id);
          return <button type="button" className="dependency-link" key={`${dependency.concept_id}-${index}`} disabled={!source} onClick={() => onSelect(source.id)}>
            <ArrowUpLeft size={16} aria-hidden="true" /><span>{dependency.label}</span><small>{source ? `Segment ${analysis.segments.indexOf(source) + 1}` : 'Source unavailable'}{dependency.decision === 'uncertain' ? ' · uncertain' : ''}</small>
          </button>;
        })}
      </div>}
    </section>
    {suggestions.length > 0 && <section className="teaching-section" aria-labelledby="teaching-title">
      <h3 id="teaching-title">Make this easier to teach</h3>
      <div className="teaching-suggestions">{suggestions.map(suggestion => <p key={suggestion}>{suggestion}</p>)}</div>
    </section>}
    <p className="interpretation-note">These are possible bottlenecks, not measured student capacity.</p>
  </>;
}
