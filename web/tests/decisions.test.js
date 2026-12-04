import test from 'node:test';
import assert from 'node:assert/strict';
import { isSupportedChoice, validateChoiceSupport } from '../src/lib/decisions.js';

const options = new Set(['known', 'new', 'unknown']);
const answer = probabilities => ({ type: 'choice', choice: 'known', confidence: .9, probabilities });

for (const [name, probabilities] of [
  ['missing probability mass', { known: .8, new: .01, unknown: .01 }],
  ['extra probability mass', { known: .9, new: .3, unknown: .1 }],
  ['nonfinite probability', { known: 1, new: NaN, unknown: 0 }],
]) {
  test(`primary and relational support reject ${name}`, () => {
    assert.equal(isSupportedChoice(answer(probabilities)), false);
    assert.throws(() => validateChoiceSupport(answer(probabilities), options, () => { throw new Error('Invalid decision'); }));
  });
}

test('support preserves complete and provider-rounded distributions', () => {
  for (const probabilities of [{ known: .8, new: .1, unknown: .1 }, { known: .79, new: .1, unknown: .1 }]) {
    assert.equal(isSupportedChoice(answer(probabilities)), true);
    assert.equal(validateChoiceSupport(answer(probabilities), options, () => assert.fail('Valid decision rejected')), true);
  }
});
