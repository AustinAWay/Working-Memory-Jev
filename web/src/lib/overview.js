import { createScenario, scenarioCount } from './scenarios.js';
import { buildLoadEstimates } from './load-estimates.js';

/** A broad screen of explicit scenario assumptions, never a capacity measurement.
 * The budget comparison uses the maximum; the mean is a separate descriptive score.
 */
export function buildOverview(analysis, scenarios = {}, capacity) {
  if (!Number.isInteger(capacity) || capacity < 1 || capacity > 5) {
    throw new RangeError('Choose a slot budget from 1 through 5.');
  }
  const segments = analysis.segments || [];
  const byId = new Map(segments.map(segment => [segment.id, segment]));
  const coverageNotes = [...(analysis.meta?.coverage_notes || [])];
  let coverageLimited = analysis.meta?.coverage_limited !== false;
  const sourceSentences = (analysis.sentences || []).map(sentence => ({ ...sentence }));
  const groupedIds = new Set(sourceSentences.flatMap(sentence => sentence.segment_ids || []));
  const ungrouped = segments.filter(segment => !groupedIds.has(segment.id));
  if (ungrouped.length || !sourceSentences.length) {
    coverageLimited = true;
    coverageNotes.push('Sentence grouping is incomplete. Unmatched text still appears in the review.');
    for (const segment of ungrouped) {
      sourceSentences.push({ id: `unmatched-${segment.id}`, index: sourceSentences.length,
        text: segment.text, start: segment.start, end: segment.end, segment_ids: [segment.id] });
    }
  }
  sourceSentences.sort((a, b) => (a.start ?? a.index) - (b.start ?? b.index));

  const sentences = sourceSentences.map(sentence => {
    const segmentIds = [...new Set(sentence.segment_ids || [])];
    const clauses = segmentIds.map(id => byId.get(id)).filter(Boolean);
    const counts = clauses.map(segment => {
      let scenario = Object.hasOwn(scenarios, segment.id) ? scenarios[segment.id] : null;
      if (!Object.hasOwn(scenarios, segment.id)) {
        try { scenario = createScenario(segment, analysis.concepts || []); } catch { /* Invalid proposals remain unassessed. */ }
      }
      return { id: segment.id, count: scenarioCount(scenario, segment),
        confirmed: scenario?.confirmed === true };
    });
    const knownCounts = counts.filter(item => item.count !== null);
    const peakItem = knownCounts.reduce((highest, item) => !highest || item.count > highest.count ? item : highest, null);
    const incomplete = clauses.length !== segmentIds.length || !clauses.length || knownCounts.length !== counts.length;
    const flags = clauses.flatMap(segment => (segment.flags || []).map(flag => ({ ...flag, segmentId: segment.id })));
    const supportedFlags = flags.filter(flag => flag.certainty === 'supported');
    const uncertainFlags = flags.filter(flag => flag.certainty !== 'supported');
    const semanticReview = flags.length > 0 || clauses.some(segment => segment.status !== 'clear'
      || segment.memory?.uncertain || segment.memory?.assessable === false
      || segment.relational_memory?.uncertain || segment.relational_memory?.assessable === false
      || (segment.dependencies || []).some(dependency => dependency.decision === 'uncertain'));
    const crossed = peakItem !== null && peakItem.count > capacity;
    const needsReview = crossed || semanticReview || incomplete;
    return { ...sentence, peak: peakItem?.count ?? null, peakSegmentId: peakItem?.id ?? null,
      segmentIds, crossed, needsReview, incomplete, confirmed: !incomplete && counts.every(item => item.confirmed),
      supportedFlags, uncertainFlags, status: crossed ? 'over_budget' : needsReview ? 'review' : 'clear' };
  });

  const knownPeaks = sentences.map(sentence => sentence.peak).filter(peak => peak !== null);
  const peak = knownPeaks.length ? Math.max(...knownPeaks) : null;
  const crossings = sentences.filter(sentence => sentence.crossed);
  const firstCrossing = crossings[0];
  const preliminary = !sentences.length || sentences.some(sentence => !sentence.confirmed);
  const incomplete = !sentences.length || sentences.some(sentence => sentence.incomplete);
  const needsReview = sentences.filter(sentence => sentence.needsReview);
  const status = crossings.length ? 'over_budget'
    : coverageLimited || needsReview.length || !sentences.length ? 'review' : 'clear';
  let title;
  let description;
  if (status === 'over_budget') {
    const reviewed = crossings.every(sentence => sentence.confirmed);
    title = reviewed ? `Your reviewed grouping exceeds ${capacity} ${capacity === 1 ? 'slot' : 'slots'}`
      : `May exceed your ${capacity}-slot budget`;
    description = `Largest ${preliminary ? 'suggested' : 'reviewed'} grouping: ${peak} elements. First crossing: sentence ${firstCrossing.index + 1}.`;
  } else if (status === 'review') {
    title = coverageLimited ? 'This passage needs a closer look' : 'Some sentences need a closer look';
    description = incomplete ? `Some groupings could not be assessed.${peak === null ? '' : ` Largest available grouping: ${peak} elements.`}`
      : `Suggested groupings fit ${capacity} ${capacity === 1 ? 'slot' : 'slots'}, but ${coverageLimited ? 'coverage is limited' : 'some connections need review'}.`;
  } else {
    title = 'No overload flagged';
    description = `All ${preliminary ? 'suggested' : 'reviewed'} groupings fit within ${capacity} ${capacity === 1 ? 'slot' : 'slots'}. No issues were flagged for the stated learner.`;
  }
  const estimates = buildLoadEstimates(analysis, scenarios, { coverageLimited, incomplete });
  return { capacity, peak, estimates, firstCrossingSentenceId: firstCrossing?.id ?? null, status, title, description,
    preliminary, coverageLimited, coverageNotes: [...new Set(coverageNotes)], sentences };
}
