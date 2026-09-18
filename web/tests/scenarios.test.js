import test from 'node:test';
import assert from 'node:assert/strict';
import {
  createScenario, addConcept, addCustomUnit, availableSourceConcepts, removeUnit, mergeUnits, splitUnit,
  confirmScenario, invalidateScenario, scenarioVerdict, setFamiliarity,
} from '../src/lib/scenarios.js';

const concepts = [
  { id: 'water-1', label: 'water', familiarity: 'known' },
  { id: 'water-2', label: 'water', familiarity: 'new' },
  { id: 'membrane', label: 'membrane', familiarity: 'unknown' },
];
const segment = { id: 'segment-1', suggested_unit_ids: ['water-1', 'water-1', 'membrane'] };

test('selection is unique by source occurrence, not label', () => {
  const draft = createScenario(segment, concepts);
  assert.deepEqual(draft.units.map(u => u.id), ['water-1', 'membrane']);
  assert.equal(addConcept(draft, concepts[0]).units.length, 2);
  assert.equal(addConcept(draft, concepts[1]).units.length, 3);
});

test('a draft has no numerical verdict until it is explicitly confirmed', () => {
  const draft = createScenario(segment, concepts);
  assert.equal(scenarioVerdict(draft, 1), null);
  assert.deepEqual(scenarioVerdict(confirmScenario(draft), 1), {
    count: 2, budget: 1, crossed: true, label: 'Budget crossed',
  });
});

test('merging replaces children, preserves order, and prevents double counting', () => {
  const draft = addConcept(createScenario(segment, concepts), concepts[1]);
  const merged = mergeUnits(confirmScenario(draft), ['water-1', 'membrane'], 'Water movement', 'group-1');
  assert.equal(merged.confirmed, false);
  assert.deepEqual(merged.units.map(u => u.id), ['group-1', 'water-2']);
  assert.deepEqual(merged.units[0].children.map(u => u.id), ['water-1', 'membrane']);
  assert.equal(addConcept(merged, concepts[0]).units.length, 2);
  assert.equal(scenarioVerdict(confirmScenario(merged), 1).count, 2);
});

test('splitting restores exact children and invalidates confirmation', () => {
  const original = createScenario(segment, concepts);
  const grouped = mergeUnits(original, ['water-1', 'membrane'], 'Water movement', 'group-1');
  const split = splitUnit(confirmScenario(grouped), 'group-1');
  assert.deepEqual(split.units, original.units);
  assert.equal(split.confirmed, false);
});

test('custom units are explicit assumptions, and membership changes invalidate', () => {
  const draft = confirmScenario(createScenario(segment, concepts));
  const custom = addCustomUnit(draft, '  direction of movement  ', 'custom-1');
  assert.equal(custom.units[2].label, 'direction of movement');
  assert.equal(custom.units[2].assumption, true);
  assert.equal(custom.confirmed, false);
  assert.equal(removeUnit(confirmScenario(custom), 'custom-1').confirmed, false);
  assert.equal(addCustomUnit(draft, ' ', 'empty').units.length, 2);
});

test('budget changes are local and monotonically reduce the crossed verdict', () => {
  const confirmed = confirmScenario(createScenario(segment, concepts));
  const results = Array.from({ length: 5 }, (_, i) => scenarioVerdict(confirmed, i + 1));
  assert.deepEqual(results.map(r => r.crossed), [true, false, false, false, false]);
  assert.ok(results.every(r => r.count === 2));
  assert.equal(confirmed.confirmed, true);
});

test('scenario budgets reject values outside the five supported choices', () => {
  const scenario = confirmScenario(createScenario(segment, concepts));
  for (const budget of [0, 6, 12, 1.5, NaN, '4']) {
    assert.throws(() => scenarioVerdict(scenario, budget), /1 through 5/);
  }
});

test('knowledge edits and source invalidation require a new review', () => {
  const confirmed = confirmScenario(createScenario(segment, concepts));
  const changed = setFamiliarity(confirmed, 'membrane', 'known');
  assert.equal(changed.confirmed, false);
  assert.equal(changed.units[1].familiarity, 'known');
  assert.equal(invalidateScenario(confirmed).confirmed, false);
});

test('a nested group can be split without losing a source instance', () => {
  const original = addConcept(createScenario(segment, concepts), concepts[1]);
  const first = mergeUnits(original, ['water-1', 'membrane'], 'a', 'group-a');
  const second = mergeUnits(first, ['group-a', 'water-2'], 'b', 'group-b');
  const split = splitUnit(splitUnit(second, 'group-b'), 'group-a');
  assert.deepEqual(split.units, original.units);
});

test('source additions include only current or earlier occurrences, never future concepts', () => {
  const source = [
    { ...concepts[0], end: 5 },
    { ...concepts[1], end: 20 },
    { ...concepts[2], end: 30 },
  ];
  const scenario = createScenario({ id: 'point-2', suggested_unit_ids: ['water-1'] }, source);
  assert.deepEqual(availableSourceConcepts(scenario, source, 25).map(item => item.id), ['water-2']);
});
