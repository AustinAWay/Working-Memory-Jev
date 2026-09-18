import { useState } from 'react';
import { ArrowRight, ChevronDown, ChevronRight } from 'lucide-react';
import ScenarioPanel from './ScenarioPanel.jsx';
import { evidenceParts } from '../lib/evidence.js';

const flagName = flag => flag.label.replace(/(?:\s*·\s*needs review|\s+needs review|\s+is uncertain)$/i, '');

function EvidenceCheck({ flag }) {
  return <div className={`evidence-check ${flag.certainty === 'uncertain' ? 'uncertain' : ''}`}>
    <p className="check-label">{flagName(flag)}{flag.certainty === 'uncertain' && <span>Uncertain</span>}</p>
    {flag.suggestion && <p className="teaching-action">{flag.suggestion}</p>}
    <details className="check-explanation"><summary>Reason</summary><div className="exact-quotes">{flag.evidence.map((span, index) => <q key={`${span.start}-${index}`}><mark>{span.text}</mark></q>)}</div>{flag.detail && <p>{flag.detail}</p>}</details>
  </div>;
}

export default function SentenceReview({ sentence, analysis, open, setOpen, onSourceSentence, scenarios, updateScenario, capacity, familiarity, setFamiliarity }) {
  const segments = analysis.segments.filter(segment => sentence.segmentIds.includes(segment.id));
  const [selectedId, setSelectedId] = useState(sentence.peakSegmentId || segments[0]?.id);
  const flags = [...sentence.supportedFlags, ...sentence.uncertainFlags];
  const lead = flags[0];
  const dependencies = segments.flatMap(segment => segment.dependencies);
  const evidence = flags.flatMap(flag => flag.evidence);
  return <details className="sentence-review" id={`review-${sentence.id}`} open={open} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary><span className="sentence-index">{sentence.index + 1}</span><span className="sentence-text">{open ? evidenceParts(analysis.passage, sentence, evidence).map((part, index) => part.marked ? <mark key={index}>{part.text}</mark> : <span key={index}>{part.text}</span>) : sentence.text}</span><ChevronDown size={17} className="sentence-chevron" aria-hidden="true" /></summary>
    <div className="sentence-body">
      <div className="sentence-insight">
        <p className="sentence-budget-reason">{Number.isFinite(sentence.peak) ? <><strong>{sentence.peak}</strong> {sentence.confirmed ? 'reviewed' : 'suggested'} {sentence.peak === 1 ? 'element' : 'elements'} · {sentence.incomplete ? 'highest assessed' : 'at peak'} · {capacity} {capacity === 1 ? 'slot' : 'slots'}</> : 'Grouping not assessed.'}</p>
        {lead && <EvidenceCheck flag={lead} />}
      </div>
      <details className="word-review">
        <summary>Words &amp; connections <ArrowRight size={15} aria-hidden="true" /></summary>
        <div className="word-review-content">
          {flags.length > 1 && <div className="additional-checks">{flags.slice(1).map(flag => <details className="additional-check" key={flag.id}><summary><span>{flagName(flag)}{flag.certainty === 'uncertain' && ' · uncertain'}</span><ChevronRight size={14} aria-hidden="true" /></summary><EvidenceCheck flag={flag} /></details>)}</div>}
          {dependencies.length > 0 && <div className="earlier-connections"><h4>Earlier connections</h4>{dependencies.map((dependency, index) => {
            const sourceSegment = analysis.segments.find(segment => segment.id === dependency.source_segment_id);
            const sourceSentence = analysis.sentences.find(item => item.id === sourceSegment?.sentence_id);
            return <button type="button" className="dependency-link" key={`${dependency.concept_id}-${index}`} disabled={!sourceSentence} onClick={() => onSourceSentence(sourceSentence.id)}><span>{dependency.label}</span><small>{sourceSentence ? `Sentence ${sourceSentence.index + 1}` : 'Source unavailable'}{dependency.decision === 'uncertain' && ' · uncertain'}</small></button>;
          })}</div>}
          <details className="assumptions-review"><summary>Edit grouping <ChevronRight size={15} aria-hidden="true" /></summary><ScenarioPanel embedded analysis={analysis} selectedId={selectedId} onSelect={setSelectedId} allowedSegmentIds={sentence.segmentIds} scenarios={scenarios} updateScenario={updateScenario} capacity={capacity} familiarity={familiarity} setFamiliarity={setFamiliarity} /></details>
        </div>
      </details>
    </div>
  </details>;
}
