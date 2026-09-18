import test from 'node:test';
import assert from 'node:assert/strict';
import { buildMemoryTrace, loadTone, sourceParts } from '../src/lib/memory-trace.js';
import { mergeUnits, splitUnit } from '../src/lib/scenarios.js';

function fixture() {
  const passage = '🪴 Maya waters flowers; then reads.\nBirds sing.';
  const span = (text) => ({start: passage.indexOf(text), end: passage.indexOf(text) + text.length});
  const concepts = ['Maya', 'waters', 'flowers', 'reads', 'Birds', 'sing'].map((text, i) => ({id:`c${i}`, label:text, ...span(text), kind: i % 2 ? 'relation' : 'concept', segment_id: i < 3 ? 's1' : i < 4 ? 's2' : 's3'}));
  const segments = ['🪴 Maya waters flowers;', 'then reads.', 'Birds sing.'].map((text, i) => ({id:`s${i+1}`, index:i, text, ...span(text), sentence_id:i<2?'a':'b', memory:{decisions:[]}}));
  segments[0].memory.decisions = [{concept_id:'c1', role:'grouped', anchor_id:'c0', certainty:'uncertain'}];
  segments[0].judgments = {memory_c1:{type:'choice',choice:'with_c0'}};
  segments[0].suggested_unit_ids=['c0','c1','c2'];
  segments[0].concept_ids=['c0','c1','c2'];
  segments[0].semantic_connections={version:'semantic-connections-v1',proposals:[{id:'connection_c0_c1',from_concept_id:'c0',to_concept_id:'c1',basis:['syntax']}],connections:[{from_concept_id:'c0',to_concept_id:'c1',relation:'predicate_argument',certainty:'supported',judgment_key:'connection_c0_c1',verification_key:'verify_connection_c0_c1'}],unresolved_count:0};
  segments[0].judgments.connection_c0_c1={type:'choice',choice:'predicate_argument',confidence:.8,probabilities:{same_referent:0,predicate_argument:.9,property:0,condition:0,comparison:0,cause:0,none:.1,unknown:0}};
  segments[0].judgments.verify_connection_c0_c1={type:'choice',choice:'confirmed',confidence:.8,probabilities:{confirmed:.9,contradicted:.1,unknown:0}};
  segments[1].memory.decisions = [{concept_id:'c0', role:'background'}, {concept_id:'c1', role:'background'}, {concept_id:'c2', role:'background'}];
  const unit = (id, ids) => ({id,label:ids.join(' + '),children:ids.map(conceptId=>({id:conceptId,conceptId}))});
  return {analysis:{passage,concepts,segments,sentences:[{id:'a',index:0,start:0,end:passage.indexOf('\n'),segment_ids:['s1','s2']},{id:'b',index:1,...span('Birds sing.'),segment_ids:['s3']}]}, scenarios:{s1:{segmentId:'s1',units:[unit('u1',['c0','c1']),unit('u2',['c2'])]},s2:{segmentId:'s2',units:[unit('u3',['c3'])]},s3:{segmentId:'s3',units:[unit('u4',['c4','c5'])]}}};
}

test('reading map preserves all text including Unicode and whitespace', () => {
  const {analysis,scenarios}=fixture();
  const trace=buildMemoryTrace(analysis,scenarios,1);
  assert.equal(trace.parts.map(p=>p.text).join(''),analysis.passage);
  assert.deepEqual(trace.steps.map(s=>s.count),[2,1,1]);
  assert.equal(trace.sentences[0].peak,2);
  assert.equal(trace.parts.find(p=>p.text==='\n').stepId,null);
});

test('counts cool after explicit release and do not accumulate earlier words', () => {
  const {analysis,scenarios}=fixture();
  const trace=buildMemoryTrace(analysis,scenarios,1);
  assert.equal(loadTone(trace.steps[0].count,1),'over');
  assert.equal(loadTone(trace.steps[1].count,1),'high');
  assert.equal(trace.steps[1].released.length,2);
  assert.equal(trace.steps[2].released.length,0);
  assert.equal(trace.steps[2].untracked.length,1);
});

test('connections require supported semantic decisions and never add slots', () => {
  const {analysis,scenarios}=fixture();
  const step=buildMemoryTrace(analysis,scenarios,3).steps[0];
  assert.equal(step.count,2);
  assert.deepEqual(step.connections,[{fromId:'c0',toId:'c1',groupId:'u1',groupIds:['u1'],relation:'predicate_argument',certainty:'supported',judgmentKey:'connection_c0_c1',verificationKey:'verify_connection_c0_c1'}]);
  const parts=sourceParts(analysis.passage,0,step.end,step.groups,'u1');
  assert.equal(parts.map(p=>p.text).join(''),step.text);
  assert.deepEqual(parts.filter(p=>p.selected).map(p=>p.text),['Maya','waters']);
});

test('group edits immediately change colors, words and counts', () => {
  const {analysis,scenarios}=fixture();
  scenarios.s1=mergeUnits(scenarios.s1,['u1','u2'],'watering','merged');
  let step=buildMemoryTrace(analysis,scenarios,1).steps[0];
  assert.equal(step.count,1);
  assert.equal(step.groups[0].sources.length,3);
  scenarios.s1=splitUnit(scenarios.s1,'merged');
  step=buildMemoryTrace(analysis,scenarios,1).steps[0];
  assert.equal(step.count,2);
});

test('raw and repaired grouping anchors cannot fabricate semantic connections', () => {
  const {analysis,scenarios}=fixture();
  analysis.segments[0].judgments.memory_c1.choice='with_c2';
  delete analysis.segments[0].semantic_connections;
  const step=buildMemoryTrace(analysis,scenarios,3).steps[0];
  assert.equal(step.count,2);
  assert.deepEqual(step.connections,[]);
});

test('missing primary decisions stay gray with no invented release', () => {
  const {analysis,scenarios}=fixture();
  analysis.segments[1].memory.assessable=false;
  const trace=buildMemoryTrace(analysis,scenarios,3);
  assert.equal(trace.steps[1].count,null);
  assert.equal(loadTone(null,3),'unknown');
  assert.equal(trace.steps[1].released.length,0);
  assert.equal(trace.sentences[0].incomplete,true);
});

test('earlier membership follows exact source IDs, not repeated words', () => {
  const {analysis,scenarios}=fixture();
  scenarios.s2.units[0].children.push({id:'c0',conceptId:'c0'});
  const trace=buildMemoryTrace(analysis,scenarios,3);
  assert.equal(trace.steps[1].groups[0].sources.find(s=>s.id==='c0').earlier,true);
  assert.equal(trace.steps[1].groups[0].number,trace.steps[0].groups[0].number);
  assert.equal(trace.steps[1].released.some(g=>g.id==='u1'),false);
});

test('released slots leave compact slot numbers for the remaining groups', () => {
  const {analysis,scenarios}=fixture();
  scenarios.s2.units[0].children.push({id:'c2',conceptId:'c2'});
  const step=buildMemoryTrace(analysis,scenarios,1).steps[1];
  assert.equal(step.count,1);
  assert.deepEqual(step.groups.map(g=>g.number),[1]);
});

test('custom units count but have no fabricated source words', () => {
  const {analysis,scenarios}=fixture();
  scenarios.s1.units.push({id:'custom',label:'Remember the instruction',assumption:true});
  const step=buildMemoryTrace(analysis,scenarios,2).steps[0];
  assert.equal(step.count,3);
  assert.equal(step.groups[2].custom,true);
  assert.deepEqual(step.groups[2].sources,[]);
  scenarios.s1=mergeUnits(scenarios.s1,['u1','custom'],'combined','combined');
  const mixed=buildMemoryTrace(analysis,scenarios,2).steps[0].groups[0];
  assert.deepEqual(mixed.customLabels,['Remember the instruction']);
  assert.equal(mixed.sources.length,2);
});

test('tones respect exact slot budget and reject invalid budgets', () => {
  assert.equal(loadTone(0,5),'light');
  assert.equal(loadTone(1,5),'light');
  assert.equal(loadTone(3,5),'medium');
  assert.equal(loadTone(5,5),'high');
  assert.equal(loadTone(6,5),'over');
  for(const capacity of [0,6,1.5,'3']) assert.throws(()=>buildMemoryTrace(fixture().analysis,{},capacity),RangeError);
});

test('overlapping members of one group render one phrase badge', () => {
  const passage='more dissolved particles';
  const parts=sourceParts(passage,0,passage.length,[{id:'g',number:1,sources:[{start:0,end:24},{start:5,end:14}]}],'g');
  assert.equal(parts.length,1);
  assert.equal(parts[0].text,passage);
  assert.deepEqual(parts[0].groupNumbers,[1]);
});
