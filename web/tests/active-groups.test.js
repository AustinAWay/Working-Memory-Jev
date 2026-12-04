import test from 'node:test';
import assert from 'node:assert/strict';
import { createScenario, confirmScenario, splitUnit, allConceptIds, scenarioCount } from '../src/lib/scenarios.js';
import { validateActiveGroups } from '../src/lib/active-groups.js';
import { validateAnalysis } from '../src/lib/evidence.js';
import { buildLoadEstimates } from '../src/lib/load-estimates.js';
import { buildOverview } from '../src/lib/overview.js';
import { buildExport, readableReport } from '../src/lib/export.js';

const choice = value => ({ type: 'choice', choice: value, confidence: 0.9, probabilities: { [value]: 0.9, unknown: 0.1 } });
function fixture() {
  const passage = 'Water moves. Water flows.';
  const concepts = [
    { id: 'water1', label: 'Water', segment_id: 's1', start: 0, end: 5, familiarity: 'known' },
    { id: 'moves', label: 'moves', segment_id: 's1', start: 6, end: 11, familiarity: 'known' },
    { id: 'water2', label: 'Water', segment_id: 's2', start: 13, end: 18, familiarity: 'known' },
    { id: 'flows', label: 'flows', segment_id: 's2', start: 19, end: 24, familiarity: 'known' },
  ];
  const segment = (id, index, start, end) => ({ id, index, sentence_id: `sentence-${index + 1}`, start, end,
    text: passage.slice(start, end), status: 'clear', flags: [], dependencies: [],
    concept_ids: concepts.filter(c => c.segment_id === id).map(c => c.id),
    judgments: { ...Object.fromEntries(['terminology', 'prerequisite', 'reference', 'condition', 'integration'].map(key => [key, choice('none')])),
      ...Object.fromEntries(concepts.filter(c => c.segment_id === id).map(c => [`familiarity_${c.id}`, choice('known')])) },
  });
  const segments = [segment('s1', 0, 0, 12), segment('s2', 1, 13, 25)];
  segments[0].suggested_units = [
    { id: 's1-memory-water1', label: 'Water', concept_ids: ['water1'] },
    { id: 's1-memory-moves', label: 'moves', concept_ids: ['moves'] },
  ];
  segments[0].suggested_unit_ids = ['water1', 'moves'];
  segments[0].memory = { version: 'active-groups-v1', uncertain: false, assessable: true, notes: [], decisions: [
    { concept_id: 'water1', role: 'separate', anchor_id: null, confidence: 0.9 },
    { concept_id: 'moves', role: 'separate', anchor_id: null, confidence: 0.9 },
  ] };
  segments[1].suggested_units = [
    { id: 's2-memory-water2', label: 'Water', concept_ids: ['water2', 'water1'] },
    { id: 's2-memory-flows', label: 'flows', concept_ids: ['flows'] },
  ];
  segments[1].suggested_unit_ids = ['water2', 'water1', 'flows'];
  segments[1].memory = { version: 'active-groups-v1', uncertain: false, assessable: true, notes: [], decisions: [
    { concept_id: 'water2', role: 'separate', anchor_id: null, confidence: 0.9 },
    { concept_id: 'flows', role: 'separate', anchor_id: null, confidence: 0.9 },
    { concept_id: 'water1', role: 'grouped', anchor_id: 'water2', confidence: 0.9 },
    { concept_id: 'moves', role: 'background', anchor_id: null, confidence: 0.9 },
  ] };
  segments[1].judgments.dependency_water1 = choice('none');
  segments[1].judgments.dependency_moves = choice('needed');
  segments[1].dependencies = [{ concept_id: 'moves', source_segment_id: 's1', label: 'moves', decision: 'needed', confidence: 0.9 }];
  return { id: 'active-test', passage, concepts, segments,
    sentences: segments.map(s => ({ id: s.sentence_id, index: s.index, start: s.start, end: s.end, text: s.text, segment_ids: [s.id] })),
    profile: { reading_grade: 6, goal: 'Describe movement.', known_concepts: 'water and movement', presentation: 'visible' },
    usage: {}, warnings: [], meta: { coverage_limited: false, coverage_notes: [] },
  };
}

test('active groups count once even when a prior mention belongs to the current group', () => {
  const analysis = fixture();
  const scenario = createScenario(analysis.segments[1], analysis.concepts);
  assert.equal(scenario.units.length, 2);
  assert.deepEqual(scenario.units[0].children.map(unit => unit.conceptId), ['water2', 'water1']);
  assert.ok(scenario.units[0].children.every(unit => unit.familiarity === 'known'));
  assert.deepEqual(allConceptIds(scenario.units), ['water2', 'water1', 'flows']);
  assert.equal(scenarioCount(scenario), 2);
  assert.equal(splitUnit(scenario, scenario.units[0].id).units.length, 3);
  assert.equal(buildLoadEstimates(analysis).average.value, 2);
  assert.equal(buildLoadEstimates(analysis).peak.value, 2);
  assert.equal(buildLoadEstimates(analysis).method.version, 'active-groups-v1');
});

test('earlier connections and released phrases do not automatically add active units', () => {
  const analysis = fixture();
  const scenario = createScenario(analysis.segments[1], analysis.concepts);
  assert.equal(analysis.segments[1].dependencies[0].concept_id, 'moves');
  assert.ok(!allConceptIds(scenario.units).includes('moves'));
  assert.equal(validateAnalysis(analysis, analysis.passage), analysis);
});

test('unassessable active memory remains unknown until an educator explicitly reviews a scenario', () => {
  const analysis = fixture();
  const segment = analysis.segments[0];
  segment.suggested_units = []; segment.suggested_unit_ids = [];
  segment.memory.assessable = false;
  segment.memory.decisions.forEach(decision => { decision.role = 'background'; });
  const scenario = createScenario(segment, analysis.concepts);
  assert.equal(scenarioCount(scenario), null);
  const result = buildOverview(analysis, { s1: scenario }, 5);
  assert.equal(result.status, 'review');
  assert.equal(result.estimates.average.value, null);
  assert.equal(result.estimates.peak.partial, true);
  assert.equal(scenarioCount(confirmScenario(scenario)), 0);
});

test('uncertain active grouping keeps a within-budget result in review and lowers confidence', () => {
  const analysis = fixture();
  const scenarios = Object.fromEntries(analysis.segments.map(s => [s.id, confirmScenario(createScenario(s, analysis.concepts))]));
  analysis.segments[1].memory.uncertain = true;
  const result = buildOverview(analysis, scenarios, 5);
  assert.equal(result.status, 'review');
  assert.equal(result.estimates.peak.confidence.level, 'low');
  assert.ok(result.estimates.peak.confidence.reasons.some(reason => /active|memory|grouping/i.test(reason)));
});

test('weak grouped and background choices stay in the proposed count without reactivating phrases', () => {
  const analysis = fixture();
  const segment = analysis.segments[1];
  segment.memory.uncertain = true;
  segment.memory.decisions.slice(2).forEach(decision => { decision.confidence = 0.1; decision.certainty = 'uncertain'; });
  const scenario = createScenario(segment, analysis.concepts);
  assert.equal(scenarioCount(scenario), 2);
  assert.ok(!allConceptIds(scenario.units).includes('moves'));
  assert.equal(buildOverview(analysis, { s2: scenario }, 4).status, 'review');
  assert.equal(buildLoadEstimates(analysis, { s2: scenario }).peak.value, 2);
  assert.equal(buildLoadEstimates(analysis, { s2: scenario }).peak.confidence.level, 'low');
});

test('a tentative unknown root and its coherent descendants count as one uncertain group', () => {
  const analysis = fixture();
  const segment = analysis.segments[1];
  segment.memory.uncertain = true;
  Object.assign(segment.memory.decisions[0], { role: 'unknown', certainty: 'uncertain' });
  Object.assign(segment.memory.decisions[1], { role: 'grouped', anchor_id: 'water2', certainty: 'uncertain' });
  Object.assign(segment.memory.decisions[2], { anchor_id: 'flows', certainty: 'uncertain' });
  segment.suggested_units = [{ id: 's2-memory-water2', label: 'Water · flows', concept_ids: ['water2', 'flows', 'water1'] }];
  segment.suggested_unit_ids = ['water2', 'flows', 'water1'];
  assert.equal(validateAnalysis(analysis, analysis.passage), analysis);
  const scenario = createScenario(segment, analysis.concepts);
  assert.equal(scenarioCount(scenario), 1);
  assert.deepEqual(allConceptIds(scenario.units), ['water2', 'flows', 'water1']);
  assert.equal(splitUnit(scenario, scenario.units[0].id).units.length, 3);
  const scenarios = Object.fromEntries(analysis.segments.map(item => [item.id, confirmScenario(createScenario(item, analysis.concepts))]));
  const overview = buildOverview(analysis, scenarios, 4);
  assert.equal(overview.sentences[1].peak, 1);
  assert.equal(overview.sentences[1].status, 'review');
  assert.equal(overview.estimates.peak.confidence.level, 'low');
});

test('reliably identified noncontent may have an automatic zero count', () => {
  const analysis = fixture();
  const segment = analysis.segments[0];
  segment.suggested_units = []; segment.suggested_unit_ids = [];
  segment.memory.decisions.forEach(decision => { decision.role = 'background'; });
  segment.concept_ids.forEach(id => { segment.judgments[`familiarity_${id}`] = choice('none'); });
  assert.equal(validateAnalysis(analysis, analysis.passage), analysis);
  const scenario = createScenario(segment, analysis.concepts);
  assert.equal(scenarioCount(scenario), 0);
  assert.equal(buildLoadEstimates(analysis).average.value, 1);
});

test('empty active suggestions cannot claim an automatic zero for substantive content', () => {
  const analysis = fixture();
  const segment = analysis.segments[0];
  segment.suggested_units = []; segment.suggested_unit_ids = [];
  segment.memory.decisions.forEach(decision => { decision.role = 'background'; });
  assert.throws(() => validateActiveGroups(segment, analysis.concepts));
  assert.equal(buildLoadEstimates(analysis).average.value, null);
});

test('grade, active-group method, role evidence and draft status survive exports', () => {
  const analysis = fixture();
  analysis.profile.reading_grade = 8;
  const scenarios = Object.fromEntries(analysis.segments.map(segment => [segment.id, createScenario(segment, analysis.concepts)]));
  const exported = buildExport(analysis, scenarios, 4, {});
  assert.equal(exported.analysis.profile.reading_grade, 8);
  assert.equal(exported.overview.estimates.method.version, 'active-groups-v1');
  assert.equal(exported.educator_assumptions.scenarios[1].verdict, null);
  const report = readableReport(exported);
  assert.match(report, /Reading grade: 8/);
  assert.match(report, /moves: background/);
  assert.match(report, /Water: grouped with Water/);
  assert.match(report, /active group counts/);
});

for (const [name, mutate] of [
  ['duplicate group membership', (s) => { s.suggested_units[1].concept_ids.push('water2'); }],
  ['missing source', (s) => { s.suggested_units[0].concept_ids[0] = 'missing'; }],
  ['unbounded prior source', (s) => { delete s.judgments.dependency_water1; }],
  ['grouped source outside its anchor group', (s) => { s.memory.decisions[2].anchor_id = 'flows'; }],
  ['background source counted as active', (s) => { s.suggested_units[1].concept_ids.push('moves'); s.suggested_unit_ids.push('moves'); }],
  ['unreported uncertainty in an unknown-root group', (s) => { s.memory.decisions[0].role = 'unknown'; }],
  ['a supported child of an unknown root', (s) => {
    s.memory.uncertain = true;
    Object.assign(s.memory.decisions[0], { role: 'unknown', certainty: 'uncertain' });
    s.memory.decisions[2].certainty = 'supported';
  }],
  ['missing active model metadata', (s) => { delete s.memory; }],
  ['removed active model envelope with surviving role judgments', (s) => {
    delete s.memory; delete s.suggested_units;
    s.judgments.memory_water2 = choice('separate');
  }],
]) {
  test(`malformed active groups are rejected: ${name}`, () => {
    const analysis = fixture(); mutate(analysis.segments[1]);
    assert.throws(() => validateActiveGroups(analysis.segments[1], analysis.concepts), /active|memory|group|source/i);
    assert.throws(() => createScenario(analysis.segments[1], analysis.concepts));
    assert.throws(() => validateAnalysis(analysis, analysis.passage));
  });
}

test('active groups cannot borrow a future source occurrence', () => {
  const analysis = fixture(); const segment = analysis.segments[0];
  segment.suggested_units[0].concept_ids.push('water2'); segment.suggested_unit_ids.push('water2');
  segment.memory.decisions.push({ concept_id: 'water2', role: 'grouped', anchor_id: 'water1', confidence: 0.9 });
  segment.judgments.dependency_water2 = choice('needed');
  assert.throws(() => validateActiveGroups(segment, analysis.concepts), /source|future|prior/i);
});

test('active source references must belong to their declared clause', () => {
  const analysis = fixture();
  analysis.concepts[0].segment_id = 's2';
  assert.throws(() => validateAnalysis(analysis, analysis.passage));
});

const unavailable = () => ({ type: 'unavailable', choice: 'unknown', confidence: 0, probabilities: {}, reason: 'choice_not_maximal' });

test('an unavailable memory judgment preserves other clauses and exports only their highest assessed count', () => {
  const analysis = fixture();
  const segment = analysis.segments[0];
  segment.judgments.memory_water1 = unavailable();
  segment.memory.assessable = false;
  segment.memory.uncertain = true;
  Object.assign(segment.memory.decisions[0], { role: 'unknown', confidence: 0, certainty: 'uncertain' });
  analysis.meta.unavailable_decision_count = 1;
  assert.equal(validateAnalysis(analysis, analysis.passage), analysis);
  const scenario = createScenario(segment, analysis.concepts);
  assert.equal(scenarioCount(scenario, segment), null);
  const overview = buildOverview(analysis, {}, 4);
  assert.equal(overview.status, 'review');
  assert.equal(overview.sentences[0].peak, null);
  assert.equal(overview.sentences[1].peak, 2);
  assert.equal(overview.estimates.average.value, null);
  assert.equal(overview.estimates.average.confidence.level, 'unavailable');
  assert.equal(overview.estimates.peak.value, 2);
  assert.equal(overview.estimates.peak.partial, true);
  assert.equal(overview.estimates.assessedClauseCount, 1);
  const exported = buildExport(analysis, {}, 4, {});
  assert.deepEqual(exported.analysis.segments[0].judgments.memory_water1, unavailable());
  const report = readableReport(exported);
  assert.match(report, /Average: Unavailable/);
  assert.match(report, /Highest assessed: 2 estimated slots; Low confidence/);
});

test('an unavailable primary memory decision cannot masquerade as an automatic count', () => {
  const analysis = fixture();
  analysis.segments[0].judgments.memory_water1 = unavailable();
  analysis.segments[0].memory.uncertain = true;
  assert.throws(() => validateAnalysis(analysis, analysis.passage), /active|memory|group/i);
  assert.equal(buildLoadEstimates(analysis).average.value, null);
});

test('unavailable optional judgments keep valid active counts but cannot receive Moderate confidence', () => {
  for (const question of ['reference', 'coordination_water1', 'familiarity_water1', 'dependency_water1']) {
    const analysis = fixture();
    analysis.segments[1].judgments[question] = unavailable();
    analysis.meta.unavailable_decision_count = 1;
    assert.equal(validateAnalysis(analysis, analysis.passage), analysis);
    const scenarios = Object.fromEntries(analysis.segments.map(s => [s.id, confirmScenario(createScenario(s, analysis.concepts))]));
    const result = buildLoadEstimates(analysis, scenarios);
    assert.equal(result.average.value, 2);
    assert.equal(result.peak.value, 2);
    assert.equal(result.peak.partial, false);
    assert.equal(result.average.confidence.level, 'low');
    assert.equal(result.peak.confidence.level, 'low');
  }
});
