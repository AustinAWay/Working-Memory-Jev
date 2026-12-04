import test from 'node:test';
import assert from 'node:assert/strict';
import { buildOverview } from '../src/lib/overview.js';
import { buildMemoryTrace } from '../src/lib/memory-trace.js';

function fixture(counts, sentenceGroups = counts.map((_, i) => [i])) {
  const segments = counts.map((count, index) => ({
    id: `s${index}`, index, status: 'clear', flags: [], dependencies: [],
    concept_ids: [], suggested_unit_ids: [], text: `Clause ${index}.`,
  }));
  const sentences = sentenceGroups.map((indices, index) => ({
    id: `sentence-${index + 1}`, index, text: indices.map(i => segments[i].text).join(' '),
    segment_ids: indices.map(i => segments[i].id),
  }));
  const scenarios = Object.fromEntries(counts.map((count, index) => [`s${index}`, {
    segmentId: `s${index}`, confirmed: false,
    units: Array.from({length: count}, (_, j) => ({id: `s${index}-u${j}`})),
  }]));
  return {analysis: {segments, sentences, concepts: [], warnings: [], meta: {coverage_limited: false, coverage_notes: []}}, scenarios};
}

test('one dense point controls the passage result rather than an average or total', () => {
  const {analysis, scenarios} = fixture([1, 1, 1, 6, 1]);
  const result = buildOverview(analysis, scenarios, 5);
  assert.equal(result.peak, 6);
  assert.equal(result.status, 'over_budget');
  assert.equal(result.firstCrossingSentenceId, 'sentence-4');
  assert.deepEqual(result.sentences.filter(s => s.needsReview).map(s => s.id), ['sentence-4']);
});

test('separate clauses of one sentence form one sentence result and use their maximum', () => {
  const {analysis, scenarios} = fixture([2, 4, 2], [[0, 1], [2]]);
  const result = buildOverview(analysis, scenarios, 3);
  assert.equal(result.sentences.length, 2);
  assert.equal(result.sentences[0].peak, 4);
  assert.equal(result.sentences[0].peakSegmentId, 's1');
  assert.deepEqual(result.sentences[0].segmentIds, ['s0', 's1']);
  assert.equal(result.sentences[0].text, 'Clause 0. Clause 1.');
});

test('first crossing is the earliest sentence, even when a later peak is larger', () => {
  const {analysis, scenarios} = fixture([4, 1, 7]);
  const result = buildOverview(analysis, scenarios, 3);
  assert.equal(result.peak, 7);
  assert.equal(result.firstCrossingSentenceId, 'sentence-1');
});

test('changing slots changes only the comparison and supports exactly one through five', () => {
  const {analysis, scenarios} = fixture([2, 4]);
  const before = JSON.stringify({analysis, scenarios});
  assert.equal(buildOverview(analysis, scenarios, 1).status, 'over_budget');
  assert.equal(buildOverview(analysis, scenarios, 5).status, 'clear');
  assert.equal(JSON.stringify({analysis, scenarios}), before);
  for (const invalid of [0, 6, 12, -1, 2.5, '4', NaN]) {
    assert.throws(() => buildOverview(analysis, scenarios, invalid), RangeError);
  }
});

test('edited grouping replaces members and confirmed wording is conditional on review', () => {
  const {analysis, scenarios} = fixture([4]);
  assert.equal(buildOverview(analysis, scenarios, 3).preliminary, true);
  assert.match(buildOverview(analysis, scenarios, 3).title, /May exceed/);
  scenarios.s0.confirmed = true;
  assert.match(buildOverview(analysis, scenarios, 3).title, /reviewed grouping/);
  scenarios.s0.units = [{id: 'group', children: [{id:'a'}, {id:'b'}]}, {id:'c'}, {id:'d'}];
  scenarios.s0.confirmed = false;
  const grouped = buildOverview(analysis, scenarios, 3);
  assert.equal(grouped.peak, 3);
  assert.equal(grouped.status, 'clear');
  assert.equal(grouped.preliminary, true);
});

test('within-budget text still needs review when semantic decisions are uncertain', () => {
  const {analysis, scenarios} = fixture([2]);
  analysis.segments[0].status = 'review';
  analysis.segments[0].flags = [{id:'f1', certainty:'uncertain', label:'Reference uncertain'}];
  const result = buildOverview(analysis, scenarios, 4);
  assert.equal(result.status, 'review');
  assert.equal(result.sentences[0].needsReview, true);
  assert.equal(result.sentences[0].uncertainFlags[0].id, 'f1');
});

test('limited coverage cannot become a reassuring clear result', () => {
  const {analysis, scenarios} = fixture([1]);
  analysis.meta.coverage_limited = true;
  analysis.meta.coverage_notes = ['Mathematical notation is not fully covered.'];
  const result = buildOverview(analysis, scenarios, 5);
  assert.equal(result.status, 'review');
  assert.equal(result.coverageLimited, true);
  assert.deepEqual(result.coverageNotes, analysis.meta.coverage_notes);
  assert.doesNotMatch(result.title, /No overload/);
});

test('unavailable or invalid counts stay unknown rather than becoming zero and clear', () => {
  const {analysis, scenarios} = fixture([1]);
  scenarios.s0.units = null;
  const result = buildOverview(analysis, scenarios, 5);
  assert.equal(result.status, 'review');
  assert.equal(result.peak, null);
  assert.equal(result.sentences[0].needsReview, true);
});

test('an empty legacy suggestion agrees across the overview, estimates, and reading map', () => {
  const {analysis, scenarios} = fixture([0]);
  analysis.passage = analysis.segments[0].text;
  Object.assign(analysis.segments[0], {start: 0, end: analysis.passage.length, sentence_id: 'sentence-1'});
  Object.assign(analysis.sentences[0], {start: 0, end: analysis.passage.length});
  for (const [confirmed, expected] of [[false, null], [true, 0]]) {
    scenarios.s0.confirmed = confirmed;
    const overview = buildOverview(analysis, scenarios, 4);
    assert.equal(overview.sentences[0].peak, expected);
    assert.equal(overview.estimates.average.value, expected);
    assert.equal(overview.estimates.peak.value, expected);
    assert.equal(buildMemoryTrace(analysis, scenarios, 4).steps[0].count, expected);
  }
});

test('an ungrouped clause cannot silently disappear from the whole-passage review', () => {
  const {analysis, scenarios} = fixture([1, 7], [[0]]);
  const result = buildOverview(analysis, scenarios, 5);
  assert.equal(result.peak, 7);
  assert.equal(result.coverageLimited, true);
  assert.equal(result.status, 'over_budget');
});

test('a mixture of known and missing counts never claims all groupings fit', () => {
  const {analysis, scenarios} = fixture([1, 2]);
  scenarios.s1.units = null;
  const result = buildOverview(analysis, scenarios, 5);
  assert.equal(result.peak, 1);
  assert.equal(result.status, 'review');
  assert.match(result.description, /could not be assessed/);
  assert.doesNotMatch(result.description, /groupings fit/);
});

test('initial suggestions are available while editable scenario state initializes', () => {
  const {analysis} = fixture([1]);
  analysis.concepts = [{id:'c1',label:'the paper', familiarity:'known'}];
  analysis.segments[0].suggested_unit_ids = ['c1'];
  const result = buildOverview(analysis, {}, 1);
  assert.equal(result.peak, 1);
  assert.equal(result.preliminary, true);
});

test('whole-passage scores average clauses and retain a peak above the slot selector', () => {
  const {analysis, scenarios} = fixture([2, 4, 9], [[0, 1], [2]]);
  const result = buildOverview(analysis, scenarios, 5);
  assert.equal(result.estimates?.average.value, 5);
  assert.equal(result.estimates?.peak.value, 9);
  assert.equal(result.estimates?.clauseCount, 3);
  assert.deepEqual(buildOverview(analysis, scenarios, 1).estimates, result.estimates);
});

test('a missing sentence clause makes the average unavailable and labels the known peak partial', () => {
  const {analysis, scenarios} = fixture([4]);
  analysis.sentences[0].segment_ids.push('missing');
  const result = buildOverview(analysis, scenarios, 5);
  assert.equal(result.estimates?.average.value, null);
  assert.equal(result.estimates?.peak.value, 4);
  assert.equal(result.estimates?.peak.partial, true);
  assert.equal(result.estimates?.peak.confidence.level, 'low');
});
