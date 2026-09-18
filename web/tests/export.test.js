import test from 'node:test';
import assert from 'node:assert/strict';
import { buildExport, readableReport } from '../src/lib/export.js';

// An export must preserve the scores and their uncertainty, including a
// fractional mean and a peak beyond the selectable learner budget.
test('readable and JSON exports carry both scores, confidence, and the counting method', () => {
  const analysis = {
    passage: 'One step. Another step.',
    profile: {goal: 'Learn the steps.', known_concepts: '', presentation: 'visible'},
    concepts: [],
    segments: [0, 1].map(i => ({id: `s${i}`, index: i, text: 'A step.', status: 'clear',
      concept_ids: [], suggested_unit_ids: [], flags: [], dependencies: []})),
    sentences: [0, 1].map(i => ({id: `sentence-${i}`, index: i, text: 'A step.', segment_ids: [`s${i}`]})),
    meta: {coverage_limited: true, coverage_notes: ['Learner knowledge is unknown.']},
    warnings: [], usage: {},
  };
  const scenarios = Object.fromEntries([2, 7].map((count, i) => [`s${i}`, {
    segmentId: `s${i}`, confirmed: false,
    units: Array.from({length: count}, (_, j) => ({id: `u${i}-${j}`, label: 'A unit', assumption: true, familiarity: 'unknown'})),
  }]));
  const exported = buildExport(analysis, scenarios, 4, {});
  assert.equal(exported.overview.estimates?.average.value, 4.5);
  assert.equal(exported.overview.estimates?.peak.value, 7);
  assert.equal(exported.overview.estimates?.average.confidence.level, 'low');
  assert.equal(exported.overview.estimates?.peak.confidence.level, 'low');
  const report = readableReport(exported);
  assert.match(report, /Average: 4\.5 estimated slots; Low confidence/);
  assert.match(report, /Peak: 7 estimated slots; Low confidence/);
  assert.match(report, /clause/i);
  assert.match(report, /unvalidated/i);
});
