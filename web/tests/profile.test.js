import test from 'node:test';
import assert from 'node:assert/strict';
import { buildAnalysisPayload, needsNewAnalysis } from '../src/lib/profile.js';
import { initialForm, applySample, updateFormValue } from '../src/lib/samples.js';

test('reading grade defaults to six and is retained in the actual request payload', () => {
  assert.equal(initialForm.reading_grade, 6);
  const edited = updateFormValue(initialForm, 'reading_grade', 9);
  assert.equal(buildAnalysisPayload(edited).reading_grade, 9);
  assert.equal(needsNewAnalysis('reading_grade'), true);
  assert.equal(needsNewAnalysis('capacity'), false);
});

test('switching examples preserves the chosen grade and slot budget', () => {
  const selected = applySample({ ...initialForm, reading_grade: 3, capacity: 2 }, 'familiar');
  assert.equal(selected.reading_grade, 3);
  assert.equal(selected.capacity, 2);
  assert.equal(updateFormValue(selected, 'passage', 'A new topic.').reading_grade, 3);
});

test('reading grade rejects values outside the integer grade range', () => {
  for (const reading_grade of [0, 13, 6.5, '6', NaN]) assert.throws(() => buildAnalysisPayload({ ...initialForm, reading_grade }), /grade/i);
});
