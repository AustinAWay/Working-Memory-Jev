import test from 'node:test';
import assert from 'node:assert/strict';
import { evidenceParts, reviewHeading, validateAnalysis } from '../src/lib/evidence.js';
import { buildExport, displayNumber, readableReport } from '../src/lib/export.js';
import { createScenario, confirmScenario } from '../src/lib/scenarios.js';

test('highlighting uses UTF-16 offsets and preserves repeated text and emoji', () => {
  const passage = '🌱 Water moves. Water stays.';
  const start = passage.lastIndexOf('Water');
  const parts = evidenceParts(passage, { start: 0, end: passage.length }, [{ text: 'Water', start, end: start + 5 }]);
  assert.equal(parts.map(part => part.text).join(''), passage);
  assert.deepEqual(parts.filter(part => part.marked), [{ text: 'Water', marked: true }]);
  assert.equal(parts[0].text, '🌱 Water moves. ');
});

test('invented quotations are never highlighted; overlapping true spans merge', () => {
  const passage = 'cell membrane';
  const segment = { start: 0, end: passage.length };
  const parts = evidenceParts(passage, segment, [
    { text: 'invented', start: 0, end: 4 },
    { text: 'cell', start: 0, end: 4 },
    { text: 'cell membrane', start: 0, end: 13 },
  ]);
  assert.deepEqual(parts, [{ text: 'cell membrane', marked: true }]);
});

const passage = 'Water moves.';
const concept = { id: 'water', label: 'Water', start: 0, end: 5, segment_id: 'segment-1', familiarity: 'known' };
const segment = { id: 'segment-1', sentence_id: 'sentence-1', index: 0, text: passage, start: 0, end: passage.length, status: 'clear', flags: [], dependencies: [], concept_ids: ['water'], suggested_unit_ids: ['water'] };
const analysis = {
  passage, id: 'example', segments: [segment], concepts: [concept], warnings: [],
  sentences: [{ id: 'sentence-1', index: 0, text: passage, start: 0, end: passage.length, segment_ids: ['segment-1'] }],
  profile: { goal: '', known_concepts: 'water', presentation: 'visible' },
  meta: { model: 'test-model', prompt_version: 'test-prompt', parser: 'test-parser', unvalidated: true },
  usage: { input_tokens: 1, output_tokens: 1, request_count: 1, estimated_cost_usd: 0, seconds: 0.1 },
};

test('response validation rejects stale text and source mismatch', () => {
  assert.equal(validateAnalysis(analysis, passage), analysis);
  assert.throws(() => validateAnalysis(analysis, 'Another passage.'), /incomplete/);
  assert.throws(() => validateAnalysis({ ...analysis, segments: [{ ...segment, text: 'Water stops.' }] }, passage), /original text/);
});

test('response validation rejects invented concept labels and broken sentence memberships', () => {
  assert.throws(() => validateAnalysis({ ...analysis, concepts: [{ ...concept, label: 'A different word' }] }, passage), /source concepts/);
  assert.throws(() => validateAnalysis({ ...analysis, sentences: undefined }, passage), /incomplete/);
  assert.throws(() => validateAnalysis({ ...analysis, segments: [{ ...segment, sentence_id: 'missing' }] }, passage), /sentence connections/);
  assert.throws(() => validateAnalysis({ ...analysis, sentences: [{ ...analysis.sentences[0], text: 'Invented text' }] }, passage), /sentences/);
  assert.throws(() => validateAnalysis({ ...analysis, sentences: [{ ...analysis.sentences[0], segment_ids: ['segment-1', 'segment-1'] }] }, passage), /sentence connections/);
});

test('exported drafts contain no count verdict; confirmed reports state the assumptions', () => {
  const draft = createScenario(segment, [concept]);
  const exported = buildExport(analysis, { [segment.id]: draft }, 4, {});
  assert.equal(exported.educator_assumptions.scenarios[0].verdict, null);
  assert.doesNotMatch(readableReport(exported), /Within this scenario:|Budget crossed:/);
  const accepted = buildExport(analysis, { [segment.id]: confirmScenario(draft) }, 4, {});
  assert.match(readableReport(accepted), /Within this scenario: 1 assumed elements; selected budget 4/);
  assert.match(readableReport(accepted), /not a measurement of learner working-memory capacity/);
});

test('missing usage stays unavailable rather than appearing as zero cost', () => {
  assert.equal(displayNumber(null), 'Unavailable');
  assert.equal(displayNumber(undefined, 6), 'Unavailable');
  assert.equal(displayNumber(0, 6), '0.000000');
  const partial = { ...analysis, usage: { ...analysis.usage, input_tokens: null, output_tokens: null, estimated_cost_usd: null } };
  const report = readableReport(buildExport(partial, {}, 4, {}));
  assert.match(report, /input tokens: Unavailable/);
  assert.match(report, /Estimated API cost \(USD\): Unavailable/);
});

test('uncertain-only results ask for judgment without claiming a bottleneck', () => {
  const uncertain = { ...analysis, segments: [{ ...segment, status: 'review', flags: [{ certainty: 'uncertain' }] }] };
  assert.equal(reviewHeading(uncertain), 'Some points need your judgment.');
  const supported = { ...analysis, segments: [{ ...segment, status: 'attention', flags: [{ certainty: 'supported' }] }] };
  assert.equal(reviewHeading(supported), 'A few connections need more room');
  assert.equal(reviewHeading(analysis), 'A little room to think');
});

const unavailable = () => ({ type: 'unavailable', choice: 'unknown', confidence: 0, probabilities: {}, reason: 'choice_not_maximal' });

test('explicit unavailable judgments preserve valid evidence without pretending to be a model choice', () => {
  const partial = structuredClone(analysis);
  partial.segments[0].judgments = { reference: unavailable() };
  partial.meta.unavailable_decision_count = 1;
  assert.equal(validateAnalysis(partial, passage), partial);
  const exported = buildExport(partial, {}, 4, {});
  assert.deepEqual(exported.analysis.segments[0].judgments.reference, unavailable());
  assert.equal(exported.overview.estimates.average.value, 1);
  assert.equal(exported.overview.estimates.average.confidence.level, 'low');
});

for (const [name, change] of [
  ['invented choice', answer => { answer.choice = 'none'; }],
  ['invented confidence', answer => { answer.confidence = 0.9; }],
  ['invented probabilities', answer => { answer.probabilities = { unknown: 1 }; }],
  ['missing reason', answer => { delete answer.reason; }],
  ['unrecognized reason', answer => { answer.reason = 'arbitrary_reason'; }],
]) {
  test(`unavailable judgments reject ${name}`, () => {
    const partial = structuredClone(analysis);
    const answer = unavailable(); change(answer);
    partial.segments[0].judgments = { reference: answer };
    assert.throws(() => validateAnalysis(partial, passage), /unavailable|decision/i);
  });
}

test('reported unavailable-decision totals must match the preserved judgments', () => {
  for (const count of [-1, 0, 2, 1.5, '1']) {
    const partial = structuredClone(analysis);
    partial.segments[0].judgments = { reference: unavailable() };
    partial.meta.unavailable_decision_count = count;
    assert.throws(() => validateAnalysis(partial, passage), /unavailable|decision/i);
  }
});
