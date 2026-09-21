import test from 'node:test';
import assert from 'node:assert/strict';
import { validateAnalysis } from '../src/lib/evidence.js';
import { SUPPORT_GATE, acceptedRelationalUnits, validateRelationalMemory } from '../src/lib/relational-memory.js';
import { allConceptIds, allEvidenceConceptIds, createScenario, scenarioCount, confirmScenario, mergeUnits, removeUnit, splitUnit } from '../src/lib/scenarios.js';
import { buildOverview } from '../src/lib/overview.js';
import { buildMemoryTrace, sourceParts } from '../src/lib/memory-trace.js';
import { buildExport, readableReport } from '../src/lib/export.js';

const answer=(choice,options=[choice],confidence=.9)=>({type:'choice',choice,confidence,probabilities:Object.fromEntries(options.map(key=>[key,key===choice?1:0]))});
const unavailable=()=>({type:'unavailable',choice:'unknown',confidence:0,probabilities:{},reason:'choice_not_maximal'});
const semanticOptions=['same_referent','predicate_argument','property','condition','comparison','cause','none','unknown'];

function fixture(mode='separate') {
  const passage='Maya carries a cup.';
  const concepts=[['c0','Maya','concept'],['c1','carries','relation'],['c2','a cup','concept']].map(([id,label,kind])=>({id,label,kind,start:passage.indexOf(label),end:passage.indexOf(label)+label.length,segment_id:'s1',familiarity:'known'}));
  const judgments=Object.fromEntries(['terminology','prerequisite','reference','condition','integration'].map(key=>[key,answer('clear')]));
  for(const source of concepts) judgments[`familiarity_${source.id}`]=answer('known');
  const memoryDecisions=concepts.map((source,index)=>({concept_id:source.id,role:index?'background':'separate',anchor_id:null,confidence:.9,certainty:'supported'}));
  for(const decision of memoryDecisions) judgments[`memory_${decision.concept_id}`]=answer(decision.role);
  const links=[['c1','c0'],['c1','c2']].map(([from,to])=>({from_concept_id:from,to_concept_id:to,relation:'predicate_argument',certainty:'supported',judgment_key:`connection_${from}_${to}`,verification_key:`verify_connection_${from}_${to}`}));
  for(const edge of links) { judgments[edge.judgment_key]=answer(edge.relation,semanticOptions); judgments[edge.verification_key]=answer('confirmed',['confirmed','contradicted','unknown']); }
  const family={id:'r_s1_c1',label:'Maya · carries · a cup',evidence_concept_ids:['c0','c1','c2'],connection_keys:links.map(edge=>edge.judgment_key),basis:['predicate','predicate_argument'],group_option_ids:['g1'],relation_option_ids:[]};
  const coverage={id:'r_s1_coverage',label:passage,evidence_concept_ids:['c0','c1','c2'],connection_keys:[],basis:['coverage'],group_option_ids:['g1'],relation_option_ids:['r_s1_c1']};
  const firstChoice=mode==='represented'?'with_group_g1':mode;
  const secondChoice=['separate','represented'].includes(mode)?'with_relation_r_s1_c1':mode==='background'?'background':'unknown';
  for(const [proposal,choice] of [[family,firstChoice],[coverage,secondChoice]]) {
    const options=['separate','background','unknown',...proposal.group_option_ids.map(id=>`with_group_${id}`),...proposal.relation_option_ids.map(id=>`with_relation_${id}`)];
    judgments[`relational_${proposal.id}`]=answer(choice,options);
  }
  const decision=(proposal,role,group=null,relation=null)=>({proposal_id:proposal.id,role,represented_by_group_id:group,represented_by_relation_id:relation,confidence:.9,certainty:role==='unknown'?'uncertain':'supported',judgment_key:`relational_${proposal.id}`});
  const relational={version:'relational-memory-v1',proposals:[family,coverage],decisions:[decision(family,mode,mode==='represented'?'g1':null),decision(coverage,['separate','represented'].includes(mode)?'represented':mode,null,['separate','represented'].includes(mode)?family.id:null)],units:mode==='separate'?[{id:'relunit_r_s1_c1',label:family.label,evidence_concept_ids:['c0','c1','c2'],connection_keys:family.connection_keys,proposal_ids:[family.id,coverage.id]}]:[],assessable:mode!=='unknown',uncertain:mode==='unknown',notes:mode==='unknown'?['Relationship accounting unresolved.']:[]};
  const segment={id:'s1',sentence_id:'sentence',index:0,start:0,end:passage.length,text:passage,status:'clear',flags:[],dependencies:[],concept_ids:concepts.map(source=>source.id),suggested_unit_ids:['c0'],suggested_units:[{id:'g1',label:'Maya',concept_ids:['c0']}],memory:{version:'active-groups-v1',assessable:true,uncertain:false,decisions:memoryDecisions,notes:[]},judgments,semantic_connections:{version:'semantic-connections-v1',proposals:links.map(edge=>({id:edge.judgment_key,from_concept_id:edge.from_concept_id,to_concept_id:edge.to_concept_id,basis:['syntax']})),connections:links,unresolved_count:0},relational_memory:relational};
  return {passage,segment,concepts,analysis:{id:'relational-example',passage,segments:[segment],concepts,sentences:[{id:'sentence',index:0,start:0,end:passage.length,text:passage,segment_ids:['s1']}],warnings:[],profile:{reading_grade:6,goal:'Understand the action.',known_concepts:'Maya, cups',presentation:'visible'},meta:{prompt_version:'passage-2026-09-17.11',coverage_limited:false,coverage_notes:[]},usage:{}}};
}

test('one complete relationship adds one unit even when several verified lines support it',()=>{
  const {analysis,segment,concepts}=fixture();
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  const scenario=createScenario(segment,concepts);
  assert.equal(scenario.units.length,2);
  assert.equal(scenarioCount(scenario,segment),2);
  assert.equal(scenario.units[1].relational,true);
  assert.equal(scenario.units[1].connectionKeys.length,2);
  const overview=buildOverview(analysis,{s1:scenario},1);
  assert.equal(overview.estimates.average.value,2);
  assert.equal(overview.estimates.peak.value,2);
  assert.equal(overview.status,'over_budget');
  assert.equal(overview.estimates.method.version,'relational-provisional-counts-v2');
  assert.equal(overview.estimates.provisional,false);
  assert.equal(overview.estimates.relationalComplete,true);
});

test('represented relationships and background coverage add no duplicate unit',()=>{
  for(const mode of ['represented','background']) {
    const {analysis,segment,concepts}=fixture(mode);
    assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
    assert.equal(createScenario(segment,concepts).units.length,1);
    assert.equal(buildOverview(analysis,{},2).estimates.average.value,1);
  }
});

test('unknown relationship accounting preserves provisional primary counts and remains unresolved after review',()=>{
  const {analysis,segment,concepts}=fixture('unknown');
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  const scenario=createScenario(segment,concepts);
  assert.equal(scenarioCount(scenario,segment),1);
  const overview=buildOverview(analysis,{s1:scenario},3);
  assert.equal(overview.estimates.average.value,1);
  assert.equal(overview.estimates.peak.value,1);
  assert.equal(overview.estimates.provisional,true);
  assert.equal(overview.estimates.relationalComplete,false);
  assert.equal(overview.estimates.average.confidence.level,'low');
  assert.equal(overview.status,'review');
  assert.equal(overview.sentences[0].incomplete,false);
  assert.equal(buildMemoryTrace(analysis,{s1:scenario},3).steps[0].count,1);
  const reviewed=confirmScenario(scenario);
  assert.equal(scenarioCount(reviewed,segment),1);
  assert.equal(buildOverview(analysis,{s1:reviewed},3).estimates.average.confidence.level,'low');
});

test('an unavailable audit remains unresolved without deleting other evidence',()=>{
  const {analysis,segment}=fixture('unknown');
  segment.judgments.relational_r_s1_c1=unavailable();
  segment.relational_memory.decisions[0].confidence=0;
  analysis.meta.unavailable_decision_count=1;
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  assert.equal(buildOverview(analysis,{},3).estimates.average.value,1);
  assert.equal(buildOverview(analysis,{},3).estimates.provisional,true);
});

test('background lexical evidence can be highlighted by a connection without gaining lexical ownership',()=>{
  const {analysis,segment,concepts}=fixture();
  const scenario=createScenario(segment,concepts);
  assert.deepEqual(allConceptIds(scenario.units),['c0']);
  assert.deepEqual(allEvidenceConceptIds(scenario.units),['c0','c1','c2']);
  const step=buildMemoryTrace(analysis,{s1:scenario},3).steps[0];
  const relation=step.groups[1];
  assert.equal(relation.relational,true);
  assert.deepEqual(relation.conceptIds,[]);
  assert.deepEqual(relation.customLabels,[]);
  assert.equal(step.connections.length,2);
  assert(step.connections.every(edge=>edge.groupIds.includes(relation.id)));
  const marked=sourceParts(analysis.passage,0,analysis.passage.length,step.groups,relation.id);
  assert.deepEqual(marked.filter(part=>part.selected).map(part=>part.text),['Maya','carries','a cup']);
});

test('merge, split and removal preserve relation evidence without duplicating word ownership',()=>{
  const {analysis,segment,concepts}=fixture();
  const scenario=createScenario(segment,concepts), relationId=scenario.units[1].id;
  const merged=mergeUnits(scenario,['g1',relationId],'A familiar action','merged');
  assert.equal(scenarioCount(merged,segment),1);
  assert.deepEqual(allConceptIds(merged.units),['c0']);
  assert.deepEqual(allEvidenceConceptIds(merged.units),['c0','c1','c2']);
  assert.deepEqual(splitUnit(merged,'merged').units,scenario.units);
  const removed=removeUnit(scenario,relationId);
  assert.equal(scenarioCount(removed,segment),1);
  assert.equal(buildMemoryTrace(analysis,{s1:removed},3).steps[0].connections.length,0);
});

test('uncertainty inherited from a represented group lowers confidence without adding units',()=>{
  const {analysis,segment,concepts}=fixture('represented');
  segment.memory.uncertain=true;
  segment.memory.decisions[0].certainty='uncertain';
  segment.relational_memory.uncertain=true;
  segment.relational_memory.notes=['Referenced grouping is uncertain.'];
  segment.relational_memory.decisions.forEach(decision=>{decision.certainty='uncertain';});
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  const reviewed=confirmScenario(createScenario(segment,concepts));
  const overview=buildOverview(analysis,{s1:reviewed},3);
  assert.equal(overview.estimates.average.value,1);
  assert.equal(overview.estimates.average.confidence.level,'low');
  assert.equal(overview.sentences[0].needsReview,true);
});

test('reviewed complete relational evidence is not mistaken for a custom or source-less unit',()=>{
  const {analysis,segment,concepts}=fixture();
  const reviewed=confirmScenario(createScenario(segment,concepts));
  const overview=buildOverview(analysis,{s1:reviewed},3);
  assert.equal(overview.estimates.average.confidence.level,'moderate');
  const report=readableReport(buildExport(analysis,{s1:reviewed},3,{}));
  assert.match(report,/\[Connection\]/);
  assert.match(report,/Connection-load model: relational-memory-v1/);
  assert.match(report,/relational|r_s1_c1/);
  assert.doesNotMatch(report,/\[undefined\]/);
});

test('weak separate decisions stay listed for review, leave the count, and propagate uncertainty to aliases',()=>{
  const {analysis,segment,concepts}=fixture();
  segment.judgments.relational_r_s1_c1.confidence=.3;
  segment.relational_memory.decisions[0].confidence=.3;
  segment.relational_memory.decisions.forEach(decision=>{decision.certainty='uncertain';});
  segment.relational_memory.uncertain=true;segment.relational_memory.notes=['Tentative relation.'];
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  assert.equal(segment.relational_memory.units.length,1);
  assert.deepEqual(acceptedRelationalUnits(segment,segment.relational_memory),[]);
  const scenario=createScenario(segment,concepts);
  assert.equal(scenarioCount(scenario,segment),1);
  assert(!scenario.units.some(unit=>unit.relational));
  assert.equal(buildOverview(analysis,{s1:confirmScenario(scenario)},3).estimates.average.confidence.level,'low');
});

test('a flagged weak unit must carry a reason and match the gate the frontend recomputes',()=>{
  const {analysis,segment}=fixture();
  segment.judgments.relational_r_s1_c1.confidence=.3;
  segment.relational_memory.decisions[0].confidence=.3;
  segment.relational_memory.decisions.forEach(decision=>{decision.certainty='uncertain';});
  segment.relational_memory.uncertain=true;segment.relational_memory.notes=['Tentative relation.'];
  const unit=segment.relational_memory.units[0];
  unit.accepted=false;unit.reason='The separate decision proposing this unit did not pass the support gate.';
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  for(const change of [u=>{u.accepted=true;},u=>{delete u.reason;},u=>{u.reason='';},u=>{u.reason=null;}]) {
    const copy=structuredClone(analysis);change(copy.segments[0].relational_memory.units[0]);
    assert.throws(()=>validateAnalysis(copy,copy.passage),/connection load/i);
  }
  const strong=fixture();
  strong.segment.relational_memory.units[0].accepted=true;
  assert.equal(validateAnalysis(strong.analysis,strong.analysis.passage),strong.analysis);
  assert.equal(acceptedRelationalUnits(strong.segment,strong.segment.relational_memory).length,1);
  for(const change of [u=>{u.accepted=false;u.reason='Wrongly excluded.';},u=>{u.reason='Accepted units carry no reason.';}]) {
    const copy=structuredClone(strong.analysis);change(copy.segments[0].relational_memory.units[0]);
    assert.throws(()=>validateAnalysis(copy,copy.passage),/connection load/i);
  }
});

test('a unit exactly at the support threshold counts and one just below it does not',()=>{
  assert.deepEqual(SUPPORT_GATE,{confidence:.55,top:.6,margin:.15});
  const cases=[[.55,.6,true],[.54,.6,false],[.55,.59,false]];
  for(const [confidence,top,accepted] of cases) {
    const {analysis,segment,concepts}=fixture();
    const judgment=segment.judgments.relational_r_s1_c1;
    judgment.confidence=confidence;
    judgment.probabilities={separate:top,background:Math.round((1-top)*100)/100,unknown:0,with_group_g1:0};
    segment.relational_memory.decisions[0].confidence=confidence;
    if(!accepted) {
      segment.relational_memory.decisions.forEach(decision=>{decision.certainty='uncertain';});
      segment.relational_memory.uncertain=true;segment.relational_memory.notes=['Tentative relation.'];
    }
    assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
    assert.equal(acceptedRelationalUnits(segment,segment.relational_memory).length,accepted?1:0);
    assert.equal(scenarioCount(createScenario(segment,concepts),segment),accepted?2:1);
  }
});

test('independent relations may reuse evidence without duplicate lexical ownership',()=>{
  const {analysis,segment,concepts}=fixture();
  const audit=segment.relational_memory.proposals[1];
  segment.judgments.relational_r_s1_coverage=answer('separate',Object.keys(segment.judgments.relational_r_s1_coverage.probabilities));
  segment.relational_memory.decisions[1].role='separate';segment.relational_memory.decisions[1].represented_by_relation_id=null;
  segment.relational_memory.units[0].proposal_ids=['r_s1_c1'];
  segment.relational_memory.units.push({id:'relunit_r_s1_coverage',label:audit.label,evidence_concept_ids:audit.evidence_concept_ids,connection_keys:[],proposal_ids:[audit.id]});
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  const scenario=createScenario(segment,concepts);
  assert.equal(scenarioCount(scenario,segment),3);
  assert.deepEqual(allConceptIds(scenario.units),['c0']);
});

test('relation evidence does not make a released lexical group appear carried forward',()=>{
  const passage='Maya waits. Rain falls.';
  const analysis={passage,concepts:[{id:'c0',label:'Maya',start:0,end:4,segment_id:'s1'},{id:'c1',label:'Rain',start:12,end:16,segment_id:'s2'}],sentences:[{id:'t1',start:0,end:11,index:0},{id:'t2',start:12,end:23,index:1}],segments:[{id:'s1',sentence_id:'t1',start:0,end:11,memory:{decisions:[]}},{id:'s2',sentence_id:'t2',start:12,end:23,memory:{decisions:[{concept_id:'c0',role:'background'}]}}]};
  const scenarios={s1:{segmentId:'s1',units:[{id:'old-word',conceptId:'c0',label:'Maya'}]},s2:{segmentId:'s2',units:[{id:'new-connection',relational:true,label:'Connection',evidenceConceptIds:['c0','c1'],proposalIds:['new'],connectionKeys:[]}]}};
  const next=buildMemoryTrace(analysis,scenarios,3).steps[1];
  assert.deepEqual(next.groups[0].conceptIds,[]);
  assert.equal(next.groups[0].sources.find(source=>source.id==='c0').earlier,true);
  assert.deepEqual(next.released.map(group=>group.id),['old-word']);
});

test('new prompt revisions require the complete relational envelope, while legacy analyses remain readable',()=>{
  const {analysis,segment}=fixture();
  delete segment.relational_memory;
  for(const key of Object.keys(segment.judgments)) if(key.startsWith('relational_')) delete segment.judgments[key];
  for(const revision of [11,12,13]) {
    analysis.meta.prompt_version=`passage-2026-09-17.${revision}`;
    assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
  }
  analysis.meta.prompt_version='passage-2026-09-17.10';
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
});

for(const [name,change] of [
  ['missing audit envelope',s=>{delete s.relational_memory;}],
  ['missing final coverage audit',s=>{s.relational_memory.proposals.pop();s.relational_memory.decisions.pop();delete s.judgments.relational_r_s1_coverage;s.relational_memory.units[0].proposal_ids.pop();}],
  ['forward alias option',s=>{s.relational_memory.proposals[0].relation_option_ids=['r_s1_coverage'];}],
  ['self alias',s=>{s.relational_memory.proposals[0].relation_option_ids=['r_s1_c1'];}],
  ['invented group option',s=>{s.relational_memory.proposals[0].group_option_ids=['fake'];}],
  ['missing evidence',s=>{s.relational_memory.units[0].evidence_concept_ids=['c1'];}],
  ['duplicated root unit',s=>{s.relational_memory.units.push({...s.relational_memory.units[0]});}],
  ['invented source label',s=>{s.relational_memory.proposals[0].label='unrelated text';}],
  ['unsupported source',s=>{s.relational_memory.proposals[0].evidence_concept_ids.push('missing');}],
  ['invented semantic key',s=>{s.relational_memory.proposals[0].connection_keys.push('fake');}],
  ['selected role mismatch',s=>{s.relational_memory.decisions[0].role='background';}],
  ['both represented references',s=>{s.relational_memory.decisions[1].represented_by_group_id='g1';}],
  ['invented confidence',s=>{s.relational_memory.decisions[0].confidence=.1;}],
  ['assessability contradiction',s=>{s.relational_memory.assessable=false;}],
  ['undisclosed uncertainty',s=>{s.relational_memory.notes=['Tentative'];}],
  ['missing probability criterion',s=>{delete s.judgments.relational_r_s1_c1.probabilities.background;}],
]) {
  test(`relational tampering fails closed: ${name}`,()=>{
    const {analysis,segment}=fixture();change(segment);
    assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
  });
}

test('trace relational units and combined assessability must mirror accounting',()=>{
  const {analysis,segment}=fixture();
  segment.reading_trace={assessable:true,uncertain:false,connections:segment.semantic_connections.connections.map(edge=>({...edge,kind:'grouping'})),relational_groups:segment.relational_memory.units.map(unit=>({unit_id:unit.id,evidence_concept_ids:unit.evidence_concept_ids,proposal_ids:unit.proposal_ids,connection_keys:unit.connection_keys}))};
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  segment.reading_trace.relational_groups=[];
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
});

test('aliasing a background relationship is unresolved, never silently represented',()=>{
  const {analysis,segment}=fixture('background');
  segment.judgments.relational_r_s1_coverage=answer('with_relation_r_s1_c1',Object.keys(segment.judgments.relational_r_s1_coverage.probabilities));
  const decision=segment.relational_memory.decisions[1]; decision.role='unknown';decision.certainty='uncertain';
  segment.relational_memory.assessable=false;segment.relational_memory.uncertain=true;segment.relational_memory.notes=['Alias target is background.'];
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  assert.equal(buildOverview(analysis,{},3).estimates.average.value,1);
  assert.equal(buildOverview(analysis,{},3).estimates.provisional,true);
});

function guardedFixture(mode='separate') {
  const result=fixture(mode),{analysis,segment}=result;
  analysis.meta.prompt_version='passage-2026-09-17.13';
  segment.relational_memory.confirmation_required=true;
  for(const decision of segment.relational_memory.decisions) {
    decision.verification_key=segment.judgments[decision.judgment_key].choice==='unknown'?null:`verify_relational_${decision.proposal_id}`;
    if(decision.verification_key) segment.judgments[decision.verification_key]=answer('confirmed',['confirmed','contradicted','unknown']);
  }
  return result;
}

function rejectFirst(f,verification) {
  const data=f.segment.relational_memory;
  f.segment.judgments[data.decisions[0].verification_key]=verification;
  data.units=[];data.assessable=false;data.uncertain=true;data.notes=['The relationship decision was not confirmed.'];
  for(const decision of data.decisions) {
    if(decision===data.decisions[0] || decision.represented_by_relation_id) {
      decision.role='unknown';decision.represented_by_group_id=null;decision.represented_by_relation_id=null;decision.certainty='uncertain';
    }
  }
}

test('confirmed relational accounting preserves separate, represented and background decisions',()=>{
  for(const mode of ['separate','represented','background','unknown']) {
    const {analysis,segment,concepts}=guardedFixture(mode);
    assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
    assert.equal(scenarioCount(createScenario(segment,concepts),segment),mode==='separate'?2:1);
    assert.equal(buildOverview(analysis,{},3).estimates.provisional,mode==='unknown');
  }
});

for(const [label,verification] of [
  ['contradicted',answer('contradicted',['confirmed','contradicted','unknown'])],
  ['unknown',answer('unknown',['confirmed','contradicted','unknown'])],
  ['weak confirmation',answer('confirmed',['confirmed','contradicted','unknown'],.3)],
  ['unavailable',unavailable()],
]) test(`a ${label} accounting check excludes rejected extras while preserving provisional primary counts`,()=>{
  for(const mode of ['separate','represented','background']) {
    const f=guardedFixture(mode);rejectFirst(f,verification);
    assert.equal(validateAnalysis(f.analysis,f.analysis.passage),f.analysis);
    assert.equal(buildOverview(f.analysis,{},3).estimates.average.value,1);
    assert.equal(buildOverview(f.analysis,{},3).estimates.provisional,true);
    assert.equal(buildOverview(f.analysis,{},3).estimates.average.confidence.level,'low');
    assert.equal(buildMemoryTrace(f.analysis,{},3).steps[0].count,1);
    assert.equal(buildMemoryTrace(f.analysis,{},3).steps[0].provisional,true);
  }
});

test('initially weak choices require verification and a confirmed weak unit still stays out of the count',()=>{
  const {analysis,segment}=guardedFixture();
  segment.judgments.relational_r_s1_c1.confidence=.3;
  segment.relational_memory.decisions[0].confidence=.3;
  segment.relational_memory.decisions.forEach(decision=>{decision.certainty='uncertain';});
  segment.relational_memory.uncertain=true;segment.relational_memory.notes=['Initial accounting is tentative.'];
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  assert.equal(buildOverview(analysis,{},3).estimates.average.value,1);
  assert.equal(buildOverview(analysis,{},3).estimates.average.confidence.level,'low');
  delete segment.judgments.verify_relational_r_s1_c1;
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
});

test('revision 13 and later require confirmation while older optional envelopes still work',()=>{
  const {analysis,segment}=fixture();
  segment.relational_memory.decisions.forEach(decision=>{decision.verification_key=null;});
  analysis.meta.prompt_version='passage-2026-09-17.12';
  assert.equal(validateAnalysis(analysis,analysis.passage),analysis);
  for(const revision of [13,14]) {
    analysis.meta.prompt_version=`passage-2026-09-17.${revision}`;
    assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load confirmation/i);
  }
  const guarded=guardedFixture();
  guarded.analysis.meta.prompt_version='passage-2026-09-17.12';
  assert.equal(validateAnalysis(guarded.analysis,guarded.analysis.passage),guarded.analysis);
});

for(const [label,change] of [
  ['missing confirmation judgment',s=>{delete s.judgments.verify_relational_r_s1_c1;}],
  ['missing verification reference',s=>{delete s.relational_memory.decisions[0].verification_key;}],
  ['wrong verification reference',s=>{s.relational_memory.decisions[0].verification_key='verify_relational_r_s1_coverage';}],
  ['orphan confirmation',s=>{s.judgments.verify_relational_missing=answer('confirmed',['confirmed','contradicted','unknown']);}],
  ['omitted confirmation choice',s=>{delete s.judgments.verify_relational_r_s1_c1.probabilities.unknown;}],
  ['retaining a contradicted decision',s=>{s.judgments.verify_relational_r_s1_c1=answer('contradicted',['confirmed','contradicted','unknown']);}],
]) test(`accounting confirmation tampering fails closed: ${label}`,()=>{
  const {analysis,segment}=guardedFixture();change(segment);
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
});

test('an initially unknown answer cannot smuggle in a confirmation or lose its null reference',()=>{
  const {analysis,segment}=guardedFixture('unknown');
  segment.judgments.verify_relational_r_s1_c1=answer('confirmed',['confirmed','contradicted','unknown']);
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
  delete segment.judgments.verify_relational_r_s1_c1;
  delete segment.relational_memory.decisions[0].verification_key;
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
});

test('later dated prompt families keep requiring the relational envelope and confirmation',()=>{
  for(const version of ['passage-2026-09-21.1','passage-2026-10-02.3']) {
    const stripped=fixture();
    stripped.analysis.meta.prompt_version=version;
    delete stripped.segment.relational_memory;
    for(const key of Object.keys(stripped.segment.judgments)) if(key.startsWith('relational_')) delete stripped.segment.judgments[key];
    assert.throws(()=>validateAnalysis(stripped.analysis,stripped.analysis.passage),/connection load/i);
    const unconfirmed=fixture();
    unconfirmed.analysis.meta.prompt_version=version;
    unconfirmed.segment.relational_memory.decisions.forEach(decision=>{decision.verification_key=null;});
    assert.throws(()=>validateAnalysis(unconfirmed.analysis,unconfirmed.analysis.passage),/connection load confirmation/i);
    const guarded=guardedFixture();
    guarded.analysis.meta.prompt_version=version;
    assert.equal(validateAnalysis(guarded.analysis,guarded.analysis.passage),guarded.analysis);
  }
});

test('orphan relational confirmation without its audit envelope cannot masquerade as legacy data',()=>{
  const {analysis,segment}=guardedFixture();
  analysis.meta.prompt_version='passage-2026-09-17.10';
  delete segment.relational_memory;
  for(const key of Object.keys(segment.judgments)) if(key.startsWith('relational_')) delete segment.judgments[key];
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
});
