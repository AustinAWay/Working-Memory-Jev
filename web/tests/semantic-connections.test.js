import test from 'node:test';
import assert from 'node:assert/strict';
import { validateAnalysis } from '../src/lib/evidence.js';
import { buildMemoryTrace, sourceParts } from '../src/lib/memory-trace.js';
import { mostConnectedGroup } from '../src/lib/connection-layout.js';
import { validateSemanticConnections } from '../src/lib/semantic-connections.js';
import { mergeUnits, removeUnit, splitUnit } from '../src/lib/scenarios.js';

const choices=['same_referent','predicate_argument','property','condition','comparison','cause','none','unknown'];
const answer=(choice,confidence=.85)=>({type:'choice',choice,confidence,probabilities:Object.fromEntries(choices.map(key=>[key,key===choice?.9:.1/7]))});
const verification=(choice='confirmed',confidence=.85)=>({type:'choice',choice,confidence,probabilities:Object.fromEntries(['confirmed','contradicted','unknown'].map(key=>[key,key===choice?.9:.05]))});
const unavailable=()=>({type:'unavailable',choice:'unknown',confidence:0,probabilities:{},reason:'choice_not_maximal'});

function fixture(choice='predicate_argument',confidence=.85) {
  const passage='🪴 dissolved particles block other dissolved particles.';
  const first=passage.indexOf('dissolved particles'), second=passage.lastIndexOf('dissolved particles'), verb=passage.indexOf('block');
  const concepts=[{id:'a',start:first,end:first+19},{id:'b',start:verb,end:verb+5},{id:'c',start:second,end:second+19}]
    .map(source=>({...source,label:passage.slice(source.start,source.end),segment_id:'s1'}));
  const proposal={id:'connection_b_a',from_concept_id:'b',to_concept_id:'a',basis:['syntax']};
  const edge={from_concept_id:'b',to_concept_id:'a',relation:choice,certainty:'supported',judgment_key:proposal.id,verification_key:`verify_${proposal.id}`};
  const supported=confidence>=.55;
  const segment={id:'s1',index:0,start:0,end:passage.length,text:passage,sentence_id:'sentence',status:'review',flags:[],dependencies:[],concept_ids:['a','b','c'],suggested_unit_ids:['a','b','c'],judgments:{[proposal.id]:answer(choice,confidence)},semantic_connections:{version:'semantic-connections-v1',proposals:[proposal],connections:supported&&!['none','unknown'].includes(choice)?[edge]:[],unresolved_count:!supported||choice==='unknown'?1:0}};
  if (supported&&!['none','unknown'].includes(choice)) segment.judgments[`verify_${proposal.id}`]=verification();
  const analysis={id:'test',passage,concepts,segments:[segment],sentences:[{id:'sentence',index:0,start:0,end:passage.length,text:passage,segment_ids:['s1']}],warnings:[],meta:{},usage:{},profile:{}};
  const scenarios={s1:{segmentId:'s1',units:concepts.map(source=>({id:`g-${source.id}`,conceptId:source.id,label:source.label}))}};
  return {analysis,segment,concepts,scenarios};
}

test('supported semantic relationships render across groups and preserve exact source occurrences',()=>{
  const {analysis,segment,scenarios}=fixture();
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  const step=buildMemoryTrace(analysis,scenarios,3).steps[0];
  assert.equal(step.count,3);
  assert.equal(step.connections.length,1);
  assert.deepEqual(step.connections[0].groupIds,['g-b','g-a']);
  assert.equal(step.connections[0].relation,'predicate_argument');
  assert.equal(mostConnectedGroup(step),'g-a');
  assert.equal(step.groups[0].sources[0].start,3);
  const pieces=sourceParts(analysis.passage,0,analysis.passage.length,step.groups,'g-a');
  assert.deepEqual(pieces.filter(part=>part.selected).map(part=>part.text),['dissolved particles']);
  assert.equal(pieces.map(part=>part.text).join(''),analysis.passage);
  assert.equal(segment.semantic_connections.connections[0].judgment_key,step.connections[0].judgmentKey);
  assert.equal(segment.semantic_connections.connections[0].verification_key,step.connections[0].verificationKey);
});

test('identical wording and raw with_ grouping never establish a semantic connection',()=>{
  const {analysis,segment,scenarios}=fixture();
  delete segment.semantic_connections;
  segment.memory={decisions:[{concept_id:'c',role:'grouped',anchor_id:'a',certainty:'supported'}]};
  segment.judgments.memory_c={type:'choice',choice:'with_a',confidence:1};
  segment.reading_trace={connections:[{from_concept_id:'a',to_concept_id:'c',kind:'grouping',certainty:'supported'}]};
  assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
});

for(const [choice,confidence,unresolved] of [['none',.85,0],['unknown',.85,1],['none',.2,1],['same_referent',.2,1]]) {
  test(`${choice} at confidence ${confidence} yields no semantic edge`,()=>{
    const {analysis,segment,scenarios}=fixture(choice,confidence);
    assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
    assert.equal(segment.semantic_connections.unresolved_count,unresolved);
    assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
  });
}

test('unavailable semantic judgments remain unresolved and never draw links',()=>{
  const {analysis,segment,scenarios}=fixture('unknown');
  segment.judgments.connection_b_a=unavailable();
  analysis.meta.unavailable_decision_count=1;
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
});

test('weak selected probability or margin cannot be promoted to an edge',()=>{
  for(const probabilities of [
    {same_referent:.09,predicate_argument:.59,property:.08,condition:.05,comparison:.05,cause:.04,none:.05,unknown:.05},
    {same_referent:0,predicate_argument:.5,property:0,condition:0,comparison:0,cause:0,none:.4,unknown:.1},
  ]) {
    const {analysis,segment,scenarios}=fixture();
    segment.judgments.connection_b_a.probabilities=probabilities;
    delete segment.judgments.verify_connection_b_a;
    segment.semantic_connections.connections=[];
    segment.semantic_connections.unresolved_count=1;
    assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
    assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
  }
});

test('split/merge edits preserve independently verified relations, removal suppresses missing endpoints',()=>{
  const {analysis,scenarios}=fixture();
  scenarios.s1=mergeUnits(scenarios.s1,['g-a','g-b'],'combined','merged');
  let step=buildMemoryTrace(analysis,scenarios,3).steps[0];
  assert.deepEqual(step.connections[0].groupIds,['merged']);
  scenarios.s1=splitUnit(scenarios.s1,'merged');
  step=buildMemoryTrace(analysis,scenarios,3).steps[0];
  assert.deepEqual(step.connections[0].groupIds,['g-b','g-a']);
  scenarios.s1=removeUnit(scenarios.s1,'g-b');
  assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
});

test('reading trace must mirror semantic evidence when both are supplied',()=>{
  const {analysis,segment}=fixture();
  segment.reading_trace={connections:segment.semantic_connections.connections.map(edge=>({...edge,kind:'grouping'}))};
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  segment.reading_trace.connections[0].kind='prior';
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/semantic connections/);
});

for(const [name,change] of [
  ['unknown version',s=>{s.semantic_connections.version='v99';}],
  ['unknown basis',s=>{s.semantic_connections.proposals[0].basis=['same spelling'];}],
  ['missing proposal judgment',s=>{delete s.judgments.connection_b_a;}],
  ['missing semantic envelope',s=>{delete s.semantic_connections;}],
  ['missing verification',s=>{delete s.judgments.verify_connection_b_a;}],
  ['missing verification reference',s=>{delete s.semantic_connections.connections[0].verification_key;}],
  ['wrong verification reference',s=>{s.semantic_connections.connections[0].verification_key='verify_connection_b_c';}],
  ['unreported verification',s=>{s.judgments.verify_connection_b_c=verification();}],
  ['contradicted verification promoted to edge',s=>{s.judgments.verify_connection_b_a=verification('contradicted');}],
  ['weak verification promoted to edge',s=>{s.judgments.verify_connection_b_a=verification('confirmed',.2);}],
  ['invalid verification criteria',s=>{s.judgments.verify_connection_b_a=answer('same_referent');}],
  ['unreported semantic judgment',s=>{s.judgments.connection_b_c=answer('same_referent');}],
  ['fabricated relation',s=>{s.semantic_connections.connections[0].relation='same_referent';}],
  ['unproposed endpoint',s=>{s.semantic_connections.connections[0].to_concept_id='c';}],
  ['endpoint outside the assessed source pool',s=>{s.suggested_unit_ids=['a','c'];s.concept_ids=['a','c'];}],
  ['unsupported certainty',s=>{s.semantic_connections.connections[0].certainty='uncertain';}],
  ['mismatched unresolved count',s=>{s.semantic_connections.unresolved_count=1;}],
  ['missing accepted edge',s=>{s.semantic_connections.connections=[];}],
  ['duplicate accepted edge',s=>{s.semantic_connections.connections.push({...s.semantic_connections.connections[0]});}],
  ['wrong probability keys',s=>{delete s.judgments.connection_b_a.probabilities.unknown;}],
  ['invalid probability sum',s=>{s.judgments.connection_b_a.probabilities.predicate_argument=.95;}],
  ['chosen relation is not maximal',s=>{s.judgments.connection_b_a.probabilities={same_referent:.9,predicate_argument:.1,property:0,condition:0,comparison:0,cause:0,none:0,unknown:0};}],
]) {
  test(`inconsistent semantic data fails closed: ${name}`,()=>{
    const {analysis,segment,scenarios}=fixture(); change(segment);
    assert.throws(()=>validateAnalysis(analysis,analysis.passage),/semantic connections/);
    assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
  });
}

test('two earlier endpoints and future source spans cannot be proposed',()=>{
  const {segment,concepts}=fixture();
  segment.start=30;
  segment.concept_ids=['c'];
  concepts[0].segment_id='prior'; concepts[1].segment_id='prior';
  assert.throws(()=>validateSemanticConnections(segment,concepts),/semantic connections/);
  const fresh=fixture(); fresh.concepts[1].end=fresh.segment.end+1;
  assert.throws(()=>validateSemanticConnections(fresh.segment,fresh.concepts),/semantic connections/);
});

for (const [choice,confidence,unresolved] of [['contradicted',.85,0],['unknown',.85,1],['confirmed',.2,1],['contradicted',.2,1]]) {
  test(`verification ${choice} at confidence ${confidence} cannot draw a semantic edge`,()=>{
    const {analysis,segment,scenarios}=fixture();
    segment.judgments.verify_connection_b_a=verification(choice,confidence);
    segment.semantic_connections.connections=[];
    segment.semantic_connections.unresolved_count=unresolved;
    assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
    assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
  });
}

test('unavailable or weak-probability verification leaves the proposed relation unresolved',()=>{
  for (const confirmation of [unavailable(),{...verification(),probabilities:{confirmed:.55,contradicted:.4,unknown:.05}}]) {
    const {analysis,segment,scenarios}=fixture();
    segment.judgments.verify_connection_b_a=confirmation;
    segment.semantic_connections.connections=[];
    segment.semantic_connections.unresolved_count=1;
    assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
    assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
  }
});

test('confirmation accepts two-decimal wire rounding and checks high-precision distributions more strictly', () => {
  const {analysis, segment} = fixture();
  const decision = segment.judgments.verify_connection_b_a;
  decision.probabilities = {confirmed: .89, contradicted: .06, unknown: .06};
  assert.equal(validateAnalysis(analysis, analysis.passage), analysis);
  decision.probabilities = {confirmed: .891, contradicted: .06, unknown: .06};
  assert.throws(() => validateAnalysis(analysis, analysis.passage), /semantic connections/);
});

test('verification cannot be attached to a rejected or unresolved initial relation',()=>{
  for (const [choice,confidence] of [['none',.85],['unknown',.85],['predicate_argument',.2]]) {
    const {analysis,segment}=fixture(choice,confidence);
    segment.judgments.verify_connection_b_a=verification();
    assert.throws(()=>validateAnalysis(analysis,analysis.passage),/semantic connections/);
  }
});

test('enriched semantic trace cannot survive removal of its semantic envelope',()=>{
  const {analysis,segment}=fixture();
  segment.reading_trace={connections:segment.semantic_connections.connections.map(edge=>({...edge,kind:'grouping'}))};
  delete segment.semantic_connections;
  segment.judgments={};
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/semantic connections/);
});

test('reading trace cannot substitute a different verification reference',()=>{
  const {analysis,segment}=fixture();
  segment.reading_trace={connections:segment.semantic_connections.connections.map(edge=>({...edge,kind:'grouping',verification_key:'verify_connection_a_c'}))};
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/semantic connections/);
});

test('legacy raw trace without semantic decisions remains accepted but cannot draw lines',()=>{
  const {analysis,segment,scenarios}=fixture();
  delete segment.semantic_connections;
  segment.judgments={};
  segment.reading_trace={connections:[{from_concept_id:'a',to_concept_id:'c',kind:'grouping',certainty:'supported'}]};
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  assert.deepEqual(buildMemoryTrace(analysis,scenarios,3).steps[0].connections,[]);
});
