import test from 'node:test';
import assert from 'node:assert/strict';
import { buildMemoryTrace } from '../src/lib/memory-trace.js';
import { mergeUnits, removeUnit, splitUnit } from '../src/lib/scenarios.js';

function fixture() {
  const passage='Maya carries a cup. Then turns away.';
  const concepts=[['c0','Maya','concept','s1'],['c1','carries','relation','s1'],['c2','a cup','concept','s1'],['c3','turns','relation','s2']]
    .map(([id,label,kind,segment_id])=>({id,label,kind,segment_id,start:passage.indexOf(label),end:passage.indexOf(label)+label.length}));
  const segments=[['s1',0,19],['s2',20,passage.length]].map(([id,start,end])=>({id,start,end,text:passage.slice(start,end),sentence_id:id,
    concept_ids:concepts.filter(source=>source.segment_id===id).map(source=>source.id),
    memory:{decisions:concepts.filter(source=>source.end<=end).map(source=>({concept_id:source.id,role:source.segment_id===id?'separate':'background'}))},
    relational_memory:{proposals:[],decisions:[],assessable:true,uncertain:false}}));
  const lexical=(id,conceptId)=>({id,conceptId,label:conceptId});
  const scenarios={s1:{segmentId:'s1',units:[lexical('old-word','c0')]},s2:{segmentId:'s2',units:[lexical('new-word','c3')]}};
  return {analysis:{passage,concepts,segments,sentences:segments.map(segment=>({...segment,segment_ids:[segment.id]}))},scenarios};
}

function audit(f,index,{anchor='c1',role='separate',group=null,alias=null,basis=['predicate'],id,evidence=['c0','c1','c2'],keys=[]}={}) {
  const segment=f.analysis.segments[index];
  const proposal={id:id||`r_${segment.id}_${anchor}`,basis,evidence_concept_ids:evidence,connection_keys:keys,label:'The same words'};
  segment.relational_memory.proposals.push(proposal);
  segment.relational_memory.decisions.push({proposal_id:proposal.id,role,represented_by_group_id:group,represented_by_relation_id:alias,certainty:'supported'});
  if(role==='separate') f.scenarios[segment.id].units.push({id:`relunit_${proposal.id}`,relational:true,label:proposal.label,evidenceConceptIds:evidence,proposalIds:[proposal.id],connectionKeys:keys});
  return proposal;
}

const trace=f=>buildMemoryTrace(f.analysis,f.scenarios,3);

test('a continuing predicate relationship keeps its slot despite new proposal IDs and reordered units',()=>{
  const f=fixture();audit(f,0);audit(f,1);
  f.scenarios.s2.units.reverse();
  const steps=trace(f).steps;
  assert.equal(steps[0].groups[1].number,2);
  assert.equal(steps[1].groups[0].number,2);
  assert.deepEqual(steps[1].groups[0].conceptIds,[]);
  assert.deepEqual(steps[1].groups[0].relationIdentityKeys,['predicate:c1']);
  assert.equal(steps[1].untracked.length,0);
  assert.deepEqual(steps[1].released.map(group=>group.id),['old-word']);
});

test('an explicit background audit releases the earlier relationship, including a local coverage alias',()=>{
  const f=fixture(),first=audit(f,0);audit(f,1,{role:'background'});
  const coverage=audit(f,0,{basis:['coverage'],id:'r_s1_coverage',role:'represented',alias:first.id});
  f.scenarios.s1.units[1].proposalIds.push(coverage.id);
  const next=trace(f).steps[1];
  assert.deepEqual(next.released.map(group=>group.id),['old-word',`relunit_${first.id}`]);
  assert.equal(next.untracked.length,0);
});

test('an absent relationship audit is not falsely labelled released',()=>{
  const f=fixture(),first=audit(f,0);
  const next=trace(f).steps[1];
  assert.deepEqual(next.untracked.map(group=>group.id),[`relunit_${first.id}`]);
  assert.deepEqual(next.released.map(group=>group.id),['old-word']);
});

test('representation in a surviving lexical group is accounted elsewhere without adding a slot',()=>{
  const f=fixture();audit(f,0);audit(f,1,{role:'represented',group:'new-word'});
  const next=trace(f).steps[1];
  assert.equal(next.count,1);
  assert.equal(next.untracked.length,0);
  assert.deepEqual(next.released.map(group=>group.id),['old-word']);
});

test('representation follows aliases to surviving relation units',()=>{
  const f=fixture();audit(f,0);
  const current=audit(f,1,{anchor:'c3',evidence:['c3']});
  const alias=audit(f,1,{role:'represented',alias:current.id});
  f.scenarios.s2.units[1].proposalIds.push(alias.id);
  assert.equal(trace(f).steps[1].untracked.length,0);
  f.scenarios.s2=removeUnit(f.scenarios.s2,`relunit_${current.id}`);
  assert.equal(trace(f).steps[1].untracked.length,1);
});

test('representation survives a merge but does not survive removal or splitting of its claimed target',()=>{
  const f=fixture();audit(f,0);
  f.scenarios.s2.units=[{id:'target',children:[{id:'a',conceptId:'c0'},{id:'b',conceptId:'c3'}]},{id:'extra',conceptId:'c2'}];
  audit(f,1,{role:'represented',group:'target'});
  const original=f.scenarios.s2;
  f.scenarios.s2=mergeUnits(original,['target','extra'],'merged','merged');
  assert.equal(trace(f).steps[1].untracked.length,0);
  f.scenarios.s2=removeUnit(original,'target');
  assert.equal(trace(f).steps[1].untracked.length,1);
  f.scenarios.s2=splitUnit(original,'target');
  assert.equal(trace(f).steps[1].untracked.length,1);
});

test('equal labels and shared source evidence do not identify distinct predicate relationships',()=>{
  const f=fixture(),first=audit(f,0);audit(f,1,{anchor:'c3',evidence:['c0','c1','c2','c3']});
  const next=trace(f).steps[1];
  assert.deepEqual(next.untracked.map(group=>group.id),[`relunit_${first.id}`]);
  assert.deepEqual(next.groups[1].relationIdentityKeys,['predicate:c3']);
});

test('whole-step coverage identities do not carry into another reading step',()=>{
  const f=fixture(),first=audit(f,0,{id:'r_s1_coverage',basis:['coverage']});
  audit(f,1,{id:'r_s2_coverage',basis:['coverage'],evidence:['c3']});
  const next=trace(f).steps[1];
  assert.deepEqual(next.untracked.map(group=>group.id),[`relunit_${first.id}`]);
  assert.notDeepEqual(trace(f).steps[0].groups[1].relationIdentityKeys,next.groups[1].relationIdentityKeys);
});

test('distinct verified bindings with shared evidence are not treated as the same held relationship',()=>{
  const f=fixture();
  const semanticOptions=['same_referent','predicate_argument','property','condition','comparison','cause','none','unknown'];
  const answer=(choice,options)=>({type:'choice',choice,confidence:.9,probabilities:Object.fromEntries(options.map(option=>[option,option===choice?1:0]))});
  for(const [index,to] of [[0,'c2'],[1,'c3']]) {
    const segment=f.analysis.segments[index],key=`connection_c0_${to}`;
    segment.judgments={[key]:answer('condition',semanticOptions),[`verify_${key}`]:answer('confirmed',['confirmed','contradicted','unknown'])};
    segment.semantic_connections={version:'semantic-connections-v1',proposals:[{id:key,from_concept_id:'c0',to_concept_id:to,basis:['syntax']}],
      connections:[{judgment_key:key,verification_key:`verify_${key}`,from_concept_id:'c0',to_concept_id:to,relation:'condition',certainty:'supported'}],unresolved_count:0};
    audit(f,index,{id:`r_${segment.id}_${key}`,basis:['condition'],evidence:['c0',to],keys:[key]});
  }
  const steps=trace(f).steps;
  assert.match(steps[0].groups[1].relationIdentityKeys[0],/^binding:/);
  assert.match(steps[1].groups[1].relationIdentityKeys[0],/^binding:/);
  assert.notDeepEqual(steps[0].groups[1].relationIdentityKeys,steps[1].groups[1].relationIdentityKeys);
  assert.deepEqual(steps[1].untracked.map(group=>group.id),['relunit_r_s1_connection_c0_c2']);
});

test('a mixed lexical and relational unit is released only when both components are explicitly background',()=>{
  const f=fixture(),first=audit(f,0);
  f.scenarios.s1=mergeUnits(f.scenarios.s1,['old-word',`relunit_${first.id}`],'combined','combined');
  assert.deepEqual(trace(f).steps[1].untracked.map(group=>group.id),['combined']);
  audit(f,1,{role:'background'});
  assert.deepEqual(trace(f).steps[1].released.map(group=>group.id),['combined']);
});
