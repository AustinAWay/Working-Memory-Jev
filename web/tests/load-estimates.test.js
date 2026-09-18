import test from 'node:test';
import assert from 'node:assert/strict';
import { buildLoadEstimates } from '../src/lib/load-estimates.js';

const features = ['terminology', 'prerequisite', 'reference', 'condition', 'integration'];
const decision = (choice = 'none') => ({ type: 'choice', choice, confidence: 0.9,
  probabilities: { [choice]: 0.9, ...(choice === 'unknown' ? { none: 0.1 } : { unknown: 0.1 }) } });

function fixture(counts) {
  const concepts = [];
  let offset = 0;
  const segments = counts.map((count, index) => {
    const id = `s${index}`;
    const text = Array.from({ length: Math.max(count, 1) }, (_, j) => `item${j}`).join(' ');
    const start = offset;
    offset += text.length + 1;
    const current = Array.from({ length: count }, (_, j) => ({
      id: `${id}-c${j}`, label: `item${j}`, kind: 'concept', segment_id: id,
      start: start + j * 6, end: start + j * 6 + 5, familiarity: 'known', origin: 'parser',
    }));
    concepts.push(...current);
    return { id, index, text, start, end: start + text.length, status: 'clear',
      concept_ids: current.map(c => c.id), suggested_unit_ids: current.map(c => c.id),
      flags: [], dependencies: [], judgments: {
        ...Object.fromEntries(features.map(key => [key, decision()])),
        ...Object.fromEntries(current.map(c => [`familiarity_${c.id}`, decision('known')])),
      } };
  });
  const analysis = { segments, concepts, passage: segments.map(s => s.text).join(' '),
    profile: { goal: 'Follow the described procedure.', known_concepts: 'These item names and operations.', presentation: 'visible' },
    meta: { coverage_limited: false, coverage_notes: [], unvalidated: true } };
  const scenarios = Object.fromEntries(segments.map(segment => [segment.id, {
    segmentId: segment.id, confirmed: true, units: concepts.filter(c => c.segment_id === segment.id)
      .map(c => ({ id: c.id, conceptId: c.id, label: c.label, familiarity: c.familiarity, assumption: false })),
  }]));
  return { analysis, scenarios };
}

test('the mean counts clauses equally, retains raw precision, and never clamps a peak to five', () => {
  const { analysis, scenarios } = fixture([1, 1, 8]);
  const before = JSON.stringify({ analysis, scenarios });
  const result = buildLoadEstimates(analysis, scenarios);
  assert.equal(result.average.value, 10 / 3);
  assert.equal(result.peak.value, 8);
  assert.deepEqual(result.peak.segmentIds, ['s2']);
  assert.equal(result.peak.partial, false);
  assert.equal(result.clauseCount, 3);
  assert.equal(result.assessedClauseCount, 3);
  assert.equal(JSON.stringify({ analysis, scenarios }), before);
});

test('a nested group replaces its children and duplicate clause entries are counted once', () => {
  const { analysis, scenarios } = fixture([3, 1]);
  scenarios.s0.units = [{ id: 'group', assumption: true, children: [
    { id: 'inner', assumption: true, children: scenarios.s0.units.slice(0, 2) }, scenarios.s0.units[2],
  ] }];
  analysis.segments.push(analysis.segments[0]);
  const result = buildLoadEstimates(analysis, scenarios);
  assert.equal(result.average.value, 1);
  assert.equal(result.clauseCount, 2);
  assert.deepEqual(result.peak.segmentIds, ['s0', 's1']);
});

test('missing scenarios use suggested units but remain unconfirmed', () => {
  const { analysis } = fixture([2, 4]);
  const result = buildLoadEstimates(analysis);
  assert.equal(result.average.value, 3);
  assert.equal(result.peak.value, 4);
  assert.equal(result.average.confidence.level, 'low');
  assert.ok(result.average.confidence.reasons.length);
});

test('a missing count does not become zero or disappear from the denominator', () => {
  const { analysis, scenarios } = fixture([2, 4]);
  scenarios.s1 = null;
  const result = buildLoadEstimates(analysis, scenarios);
  assert.equal(result.average.value, null);
  assert.equal(result.average.confidence.level, 'unavailable');
  assert.equal(result.peak.value, 2);
  assert.equal(result.peak.partial, true);
  assert.equal(result.peak.confidence.level, 'low');
  assert.equal(result.assessedClauseCount, 1);
});

test('an external incomplete-coverage signal suppresses the full mean', () => {
  const { analysis, scenarios } = fixture([2, 4]);
  const result = buildLoadEstimates(analysis, scenarios, { incomplete: true });
  assert.equal(result.average.value, null);
  assert.equal(result.peak.value, 4);
  assert.equal(result.peak.partial, true);
});

test('reviewed empty grouping is zero, while an absent passage has unavailable scores', () => {
  const reviewed = fixture([2]);
  reviewed.scenarios.s0.units = [];
  assert.equal(buildLoadEstimates(reviewed.analysis, reviewed.scenarios).average.value, 0);
  const empty = buildLoadEstimates({ segments: [], concepts: [] });
  assert.equal(empty.average.value, null);
  assert.equal(empty.peak.value, null);
  assert.equal(empty.peak.confidence.level, 'unavailable');
  assert.deepEqual(empty.peak.segmentIds, []);
});

test('no extracted candidates cannot imply a draft zero, but reviewed empty remains zero', () => {
  const { analysis, scenarios } = fixture([0]);
  analysis.segments[0].text = '2 + 2.';
  analysis.meta.coverage_limited = true;
  analysis.meta.coverage_notes = ['No reliable lexical candidates were extracted.'];
  scenarios.s0.confirmed = false;
  for (const supplied of [{}, scenarios]) {
    const result = buildLoadEstimates(analysis, supplied);
    assert.equal(result.average.value, null);
    assert.equal(result.peak.value, null);
    assert.equal(result.peak.partial, true);
    assert.equal(result.assessedClauseCount, 0);
  }
  scenarios.s0.confirmed = true;
  assert.equal(buildLoadEstimates(analysis, scenarios).average.value, 0);
});

test('fully reviewed groupings and supported evidence can reach Moderate, never High', () => {
  const { analysis, scenarios } = fixture([1, 2]);
  analysis.segments[1].flags = [{ certainty: 'supported', kind: 'integration' }];
  analysis.segments[1].judgments.integration = decision('clause');
  const result = buildLoadEstimates(analysis, scenarios);
  assert.equal(result.average.confidence.level, 'moderate');
  assert.equal(result.peak.confidence.level, 'moderate');
  assert.equal(result.average.confidence.label, 'Moderate');
  assert.equal(result.method.version, 'scenario-counts-v1');
  assert.match(result.method.confidence, /unvalidated/i);
});

for (const [name, alter] of [
  ['unconfirmed grouping', ({ scenarios }) => { scenarios.s0.confirmed = false; }],
  ['missing learning goal', ({ analysis }) => { analysis.profile.goal = ''; }],
  ['unknown learner knowledge', ({ analysis }) => { analysis.profile.known_concepts = 'Not sure'; }],
  ['spoken presentation', ({ analysis }) => { analysis.profile.presentation = 'spoken'; }],
  ['limited source coverage', ({ analysis }) => { analysis.meta.coverage_limited = true; }],
  ['missing coverage metadata', ({ analysis }) => { delete analysis.meta; }],
  ['uncertain flag despite confirmation', ({ analysis }) => { analysis.segments[0].flags = [{ certainty: 'uncertain', kind: 'learner_assumption' }]; }],
  ['uncertain dependency despite confirmation', ({ analysis }) => { analysis.segments[0].dependencies = [{ decision: 'uncertain', concept_id: 'missing' }]; }],
  ['missing feature decision', ({ analysis }) => { delete analysis.segments[0].judgments.reference; }],
  ['malformed confidence', ({ analysis }) => { analysis.segments[0].judgments.reference.confidence = NaN; }],
  ['malformed selected probability', ({ analysis }) => { analysis.segments[0].judgments.reference.probabilities.none = '0.9'; }],
  ['decision confidence below threshold', ({ analysis }) => { analysis.segments[0].judgments.reference.confidence = 0.54; }],
  ['top probability below threshold', ({ analysis }) => { analysis.segments[0].judgments.reference.probabilities = { none: 0.59, unknown: 0.41 }; }],
  ['confident unknown answer', ({ analysis }) => { analysis.segments[0].judgments.reference = decision('unknown'); }],
  ['missing familiarity decision', ({ analysis }) => { delete analysis.segments[0].judgments['familiarity_s0-c0']; }],
  ['unknown raw familiarity after a user override', ({ analysis }) => { analysis.segments[0].judgments['familiarity_s0-c0'] = decision('unknown'); analysis.concepts[0].familiarity = 'unknown'; }],
  ['unknown effective familiarity', ({ scenarios }) => { scenarios.s0.units[0].familiarity = 'unknown'; }],
  ['wrong scenario reference', ({ scenarios }) => { scenarios.s0.segmentId = 'missing'; }],
  ['missing source concept', ({ scenarios }) => { scenarios.s0.units[0].conceptId = 'missing'; }],
  ['source-less custom unit', ({ scenarios }) => { scenarios.s0.units = [{ id: 'custom', assumption: true, familiarity: 'known' }]; }],
]) {
  test(`${name} prevents Moderate without changing an available count`, () => {
    const data = fixture([1, 3]);
    alter(data);
    const result = buildLoadEstimates(data.analysis, data.scenarios);
    assert.equal(result.average.value, 2);
    assert.equal(result.peak.value, 3);
    assert.equal(result.average.confidence.level, 'low');
    assert.equal(result.peak.confidence.level, 'low');
    assert.ok(result.peak.confidence.reasons.length);
  });
}

test('explicit coverage limits downgrade both grades even when metadata is complete', () => {
  const { analysis, scenarios } = fixture([1]);
  const result = buildLoadEstimates(analysis, scenarios, { coverageLimited: true });
  assert.equal(result.average.confidence.level, 'low');
  assert.equal(result.peak.confidence.level, 'low');
});

test('a missing suggested source cannot silently create a trustworthy fallback zero', () => {
  const { analysis } = fixture([1]);
  analysis.concepts = [];
  const result = buildLoadEstimates(analysis);
  assert.notEqual(result.average.confidence.level, 'moderate');
  assert.ok(result.average.confidence.reasons.length);
});

test('threshold boundary and reliable no-content answers do not invent uncertainty', () => {
  const { analysis, scenarios } = fixture([1]);
  analysis.segments[0].judgments.reference = { type: 'choice', choice: 'none', confidence: 0.55,
    probabilities: { none: 0.6, unknown: 0.4 } };
  analysis.segments[0].judgments['familiarity_s0-c0'] = decision('none');
  analysis.segments[0].suggested_unit_ids = [];
  analysis.concepts[0].familiarity = 'unknown';
  scenarios.s0.units = [];
  const result = buildLoadEstimates(analysis, scenarios);
  assert.equal(result.average.value, 0);
  assert.equal(result.average.confidence.level, 'moderate');
  assert.equal(buildLoadEstimates(analysis).average.value, 0);
});
