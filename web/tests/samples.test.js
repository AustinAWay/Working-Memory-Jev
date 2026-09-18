import test from 'node:test';
import assert from 'node:assert/strict';
import { initialForm, updateFormValue } from '../src/lib/samples.js';

test('editing example text clears its unchanged context instead of applying it to a new subject', () => {
  const form = { ...initialForm, sampleId: initialForm.id };
  const edited = updateFormValue(form, 'passage', 'Fold the paper.');
  assert.equal(edited.goal, '');
  assert.equal(edited.known_concepts, '');
  assert.equal(edited.sampleId, null);
  assert.equal(edited.capacity, 4);
});

test('source edits preserve independently edited learner assumptions', () => {
  const form = { ...initialForm, sampleId: initialForm.id, goal: 'Make a paper shape.' };
  const edited = updateFormValue(form, 'passage', 'Fold the paper.');
  assert.equal(edited.goal, 'Make a paper shape.');
  assert.equal(edited.known_concepts, '');
  const custom = { ...edited, known_concepts: 'paper, folding' };
  assert.equal(updateFormValue(custom, 'passage', 'Fold the paper in half.').known_concepts, 'paper, folding');
});
