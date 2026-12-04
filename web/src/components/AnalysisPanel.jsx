import { useMemo, useState } from 'react';
import { AlertTriangle, ChevronDown } from 'lucide-react';
import { buildOverview } from '../lib/overview.js';
import { buildExport, displayNumber, downloadFile, readableReport } from '../lib/export.js';
import SentenceReview from './SentenceReview.jsx';
import PassageHeatmap from './PassageHeatmap.jsx';

function scoreValue(score, decimals) {
  return typeof score?.value === 'number' && Number.isFinite(score.value) ? score.value.toFixed(decimals) : '—';
}

function confidenceLabel(score) {
  return scoreValue(score, 0) === '—' || !score?.confidence || score.confidence.level === 'unavailable'
    ? 'Unavailable' : `${score.confidence.label} confidence`;
}

function ScoreStrip({ estimates }) {
  return <div className="score-strip" aria-label="Estimated slots">
    <p className="score-strip-label">{estimates?.provisional ? 'Provisional Jev estimates' : 'Jev estimates'}</p>
    <dl className="slot-estimates">
      <div><dt>Average</dt><dd><span className="slot-estimate-value">{scoreValue(estimates?.average, 1)}</span><span className="slot-estimate-confidence">{confidenceLabel(estimates?.average)}</span></dd></div>
      <div><dt>{estimates?.peak?.partial ? 'Highest assessed' : 'Peak'}</dt><dd><span className="slot-estimate-value">{scoreValue(estimates?.peak, 0)}</span><span className="slot-estimate-confidence">{confidenceLabel(estimates?.peak)}</span></dd></div>
    </dl>
  </div>;
}

function AnalysisDetails({ analysis, estimates }) {
  const { usage, meta } = analysis;
  const notes = [...new Set([...analysis.warnings, ...(meta.coverage_notes || []), ...analysis.segments.flatMap(segment => [...(segment.memory?.notes || []), ...(segment.relational_memory?.notes || [])])])];
  return <details className="analysis-details"><summary>Analysis details</summary>
    {estimates && <div className="score-explanation">
      <p>Confidence is a heuristic conditional on the current grouping, not a numeric probability.</p>
      <div className="score-confidence-reasons">{[['Average', estimates.average], [estimates.peak.partial ? 'Highest assessed' : 'Peak', estimates.peak]].map(([label, score]) => <div key={label}><h4>{label} · {confidenceLabel(score)}</h4>{score.confidence.reasons.length > 0 && <ul>{score.confidence.reasons.map((reason, index) => <li key={index}>{reason}</li>)}</ul>}</div>)}</div>
      <h4>Score method</h4>
      <dl className="score-method"><div><dt>Average</dt><dd>{estimates.method.average}</dd></div><div><dt>Peak</dt><dd>{estimates.method.peak}</dd></div><div><dt>Confidence</dt><dd>{estimates.method.confidence}</dd></div><div><dt>Assessed clauses</dt><dd>{estimates.assessedClauseCount} of {estimates.clauseCount}</dd></div></dl>
    </div>}
    {notes.length > 0 && <ul>{notes.map((warning, index) => <li key={index}>{warning}</li>)}</ul>}
    <dl><div><dt>Model</dt><dd>{meta.model}</dd></div><div><dt>Prompt</dt><dd>{meta.prompt_version}</dd></div><div><dt>Requests</dt><dd>{displayNumber(usage.request_count)}</dd></div><div><dt>Tokens</dt><dd>{displayNumber(usage.input_tokens)} in · {displayNumber(usage.output_tokens)} out</dd></div><div><dt>Estimated API cost</dt><dd>{typeof usage.estimated_cost_usd === 'number' ? '$' : ''}{displayNumber(usage.estimated_cost_usd, 6)}</dd></div><div><dt>Analysis time</dt><dd>{displayNumber(usage.seconds, 1)} seconds</dd></div></dl>
    <p>Experimental estimate, not measured memory load.</p>
  </details>;
}

export default function AnalysisPanel({ result, status, error, elapsed, scenarios, updateScenario, capacity, familiarity, setFamiliarity }) {
  const [showSentences, setShowSentences] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const [openSentences, setOpenSentences] = useState(new Set());
  const [showTools, setShowTools] = useState(false);
  const overview = useMemo(
    () => result ? buildOverview(result, scenarios, capacity) : null,
    [result, scenarios, capacity],
  );
  if (!result) {
    if (status === 'error') return <section className="analysis-state error-state" role="alert"><AlertTriangle size={18} /><p>{error}</p></section>;
    if (status === 'cancelled') return <p className="cancelled-note" role="status">Cancelled.</p>;
    return null;
  }
  const reviewSentences = overview.sentences.filter(sentence => sentence.needsReview);
  const shown = showAll || reviewSentences.length === 0 ? overview.sentences : overview.sentences.filter(sentence => sentence.needsReview || openSentences.has(sentence.id));
  const countToShow = shown.length;
  const exportReview = format => {
    const data = buildExport(result, scenarios, capacity, familiarity);
    const date = new Date().toISOString().slice(0, 10);
    if (format === 'json') downloadFile(`passage-review-${date}.json`, JSON.stringify(data, null, 2), 'application/json');
    else downloadFile(`passage-review-${date}.txt`, readableReport(data), 'text/plain;charset=utf-8');
  };
  const jumpToSentence = id => {
    setShowSentences(true);
    setOpenSentences(current => new Set([...current, id]));
    requestAnimationFrame(() => document.getElementById(`review-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }));
  };
  const firstCrossing = overview.sentences.find(sentence => sentence.id === overview.firstCrossingSentenceId);
  const reviewedCrossings = overview.sentences.filter(sentence => sentence.crossed).every(sentence => sentence.confirmed);
  const incomplete = overview.sentences.some(sentence => sentence.incomplete);
  const slotLabel = `${capacity} ${capacity === 1 ? 'slot' : 'slots'}`;
  const title = overview.status === 'over_budget'
    ? `${reviewedCrossings ? 'Reviewed grouping exceeds' : 'May exceed'} ${slotLabel}`
    : overview.status === 'clear' ? 'No overload flagged' : 'Needs review';
  const detail = overview.status === 'over_budget'
    ? `First crossing: sentence ${firstCrossing.index + 1}.`
    : incomplete ? 'Some groupings could not be assessed.'
    : overview.status === 'clear' ? `${overview.preliminary ? 'Suggested' : 'Reviewed'} groupings fit ${slotLabel}.`
    : overview.coverageLimited ? 'Context or connections could not be fully assessed.' : 'Some groupings or connections need review.';
  return <section className="passage-results" aria-labelledby="whole-passage-heading">
    <h2 id="whole-passage-heading" className="sr-only">Whole passage</h2>
    <ScoreStrip estimates={overview.estimates} />
    <div className={`whole-summary ${overview.status}`} role="status"><h3>{title}</h3><p>{detail}{(overview.coverageLimited || overview.estimates?.peak?.partial) && overview.status === 'over_budget' && <span> Partial analysis.</span>}</p></div>
    <PassageHeatmap key={result.id} analysis={result} scenarios={scenarios} capacity={capacity} onInspectSentence={jumpToSentence} />
    <div className="summary-bottom"><button type="button" className="text-button show-sentences" aria-expanded={showSentences} aria-controls="sentence-reviews" onClick={() => setShowSentences(!showSentences)}>Sentences ({countToShow})<ChevronDown size={13} className={showSentences ? 'turned' : ''} /></button><button type="button" className="text-button more-button" aria-expanded={showTools} aria-controls="review-tools" onClick={() => setShowTools(!showTools)}>More<ChevronDown size={13} className={showTools ? 'turned' : ''} /></button></div>
    {showTools && <div className="result-tools" id="review-tools"><div className="export-actions"><button type="button" className="text-button" onClick={() => exportReview('text')}>Download review</button><button type="button" className="text-button" onClick={() => exportReview('json')}>JSON</button></div><AnalysisDetails analysis={result} estimates={overview.estimates} /></div>}
    {showSentences && <section className="sentence-reviews" id="sentence-reviews" aria-labelledby="sentences-heading"><h2 id="sentences-heading" className="sr-only">{showAll || !reviewSentences.length ? 'All sentences' : 'Sentences to review'}</h2><div className="sentence-list">{shown.map(sentence => <SentenceReview key={`${result.id}-${sentence.id}`} sentence={sentence} analysis={result} open={openSentences.has(sentence.id)} setOpen={open => setOpenSentences(current => { const next = new Set(current); if (open) next.add(sentence.id); else next.delete(sentence.id); return next; })} onSourceSentence={jumpToSentence} scenarios={scenarios} updateScenario={updateScenario} capacity={capacity} familiarity={familiarity} setFamiliarity={setFamiliarity} />)}</div></section>}
    {showSentences && reviewSentences.length > 0 && reviewSentences.length < overview.sentences.length && <div className="review-footer"><button type="button" className="text-button" onClick={() => { if (showAll) setOpenSentences(current => new Set([...current].filter(id => reviewSentences.some(sentence => sentence.id === id)))); setShowAll(!showAll); }}>{showAll ? 'Flagged only' : 'Show all'}</button></div>}
  </section>;
}
