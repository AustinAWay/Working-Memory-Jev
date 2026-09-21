import { RELATION_LABELS, validateSemanticConnections } from './semantic-connections.js';

export const RELATIONAL_MEMORY_VERSION = 'relational-memory-v1';
/** Mirrors the backend support gate: a decision, and any extra unit it proposes, counts only past all three. */
export const SUPPORT_GATE = Object.freeze({confidence:.55,top:.6,margin:.15});
const bases = new Set(['predicate','coverage',...Object.keys(RELATION_LABELS)]);
const verificationOptions = new Set(['confirmed','contradicted','unknown']);
const record = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const strings = value => Array.isArray(value) && value.every(item=>typeof item==='string'&&item.length>0) && new Set(value).size===value.length;
const equalSet = (a,b) => strings(a) && strings(b) && a.length===b.length && a.every(item=>b.includes(item));
const probability = value => typeof value==='number' && Number.isFinite(value) && value>=0 && value<=1;
const reasons = new Set(['answer_keys','answer_type','choice_invalid','probability_keys','probability_value','probability_sum','choice_not_maximal','confidence_invalid']);
const fail = () => { throw new Error('The connection load could not be verified against its source evidence. Please try again.'); };

function auditAnswer(answer, options) {
  if (!record(answer)) fail();
  if (answer.type==='unavailable') {
    if (Object.keys(answer).length!==5 || answer.choice!=='unknown' || answer.confidence!==0
      || !record(answer.probabilities) || Object.keys(answer.probabilities).length || !reasons.has(answer.reason)) fail();
    return {choice:'unknown',confidence:0,supported:false};
  }
  if (answer.type!=='choice' || !options.has(answer.choice) || !probability(answer.confidence)
    || !record(answer.probabilities) || !equalSet(Object.keys(answer.probabilities),[...options])) fail();
  const values=Object.values(answer.probabilities);
  if (!values.every(probability)) fail();
  const rounded=values.every(value=>Math.abs(value*100-Math.round(value*100))<1e-8);
  if (Math.abs(values.reduce((sum,value)=>sum+value,0)-1)>(rounded?Math.min(.03,values.length*.005)+1e-8:1e-4)) fail();
  values.sort((a,b)=>b-a);
  if (answer.probabilities[answer.choice]+1e-7<values[0]) fail();
  return {choice:answer.choice,confidence:answer.confidence,supported:passesGate(answer)};
}

function passesGate(answer) {
  if (answer?.type!=='choice') return false;
  const values=Object.values(answer.probabilities).toSorted((a,b)=>b-a);
  return answer.confidence>=SUPPORT_GATE.confidence && answer.probabilities[answer.choice]>=SUPPORT_GATE.top
    && values[0]-(values[1] ?? 0)>=SUPPORT_GATE.margin;
}

/** A listed unit counts only when the separate decision that proposed it passes the gate; older responses without an `accepted` flag are judged the same way. */
export function acceptedRelationalUnits(segment, data) {
  return (data?.units || []).filter(unit=>passesGate(segment.judgments?.[`relational_${unit.id.slice('relunit_'.length)}`]));
}

/** Relation evidence can be reused; it never transfers lexical ownership. */
export function validateRelationalMemory(segment, concepts) {
  if (!Object.hasOwn(segment,'relational_memory')) {
    if (Object.keys(segment.judgments || {}).some(key=>key.startsWith('relational_') || key.startsWith('verify_relational_'))
      || Object.hasOwn(segment.reading_trace || {},'relational_groups')) fail();
    return null;
  }
  const data=segment.relational_memory;
  if (!record(data) || data.version!==RELATIONAL_MEMORY_VERSION || !Array.isArray(data.proposals)
    || !Array.isArray(data.decisions) || !Array.isArray(data.units) || typeof data.assessable!=='boolean'
    || typeof data.uncertain!=='boolean' || !Array.isArray(data.notes) || data.notes.some(note=>typeof note!=='string')
    || (Object.hasOwn(data,'confirmation_required') && data.confirmation_required!==true)) fail();
  const requiresConfirmation=data.confirmation_required===true;
  const verificationKeys=new Set();
  const byId=new Map(concepts.map(source=>[source.id,source]));
  const pool=new Set([...(segment.concept_ids || []),...(segment.memory?.decisions || []).map(decision=>decision.concept_id)]);
  const groups=new Map((segment.suggested_units || []).map(group=>[group.id,group]));
  const memoryDecisions=new Map((segment.memory?.decisions || []).map(decision=>[decision.concept_id,decision]));
  const semantic=new Map(validateSemanticConnections(segment,concepts).map(edge=>[edge.judgment_key,edge]));
  const validSource=id=>{
    const source=byId.get(id);
    return pool.has(id) && source && Number.isInteger(source.start) && Number.isInteger(source.end)
      && source.start>=0 && source.end>source.start && source.end<=segment.end
      && (source.segment_id===segment.id ? source.start>=segment.start : source.end<=segment.start);
  };
  const proposals=new Map(), decisions=new Map(), resolutions=new Map(), expectedUnits=new Map();
  if (data.decisions.length!==data.proposals.length) fail();
  let uncertain=data.notes.length>0, assessable=true;
  for (const [index,proposal] of data.proposals.entries()) {
    if (!record(proposal) || typeof proposal.id!=='string' || !proposal.id.startsWith(`r_${segment.id}_`)
      || proposals.has(proposal.id) || typeof proposal.label!=='string' || !proposal.label.trim()
      || !strings(proposal.evidence_concept_ids) || !proposal.evidence_concept_ids.length || proposal.evidence_concept_ids.some(id=>!validSource(id))
      || !strings(proposal.connection_keys) || !strings(proposal.basis) || !proposal.basis.length || proposal.basis.some(basis=>!bases.has(basis))
      || !strings(proposal.group_option_ids) || proposal.group_option_ids.length>32 || proposal.group_option_ids.some(id=>!groups.has(id))
      || !strings(proposal.relation_option_ids) || proposal.relation_option_ids.length>24 || proposal.relation_option_ids.some(id=>!proposals.has(id))) fail();
    if (proposal.connection_keys.some(key=>{
      const edge=semantic.get(key);
      return !edge || !proposal.evidence_concept_ids.includes(edge.from_concept_id) || !proposal.evidence_concept_ids.includes(edge.to_concept_id);
    })) fail();
    if (!proposal.basis.includes('coverage') && proposal.label!==proposal.evidence_concept_ids.map(id=>byId.get(id).label).join(' · ')) fail();
    if (proposal.basis.includes('coverage') && (index!==data.proposals.length-1 || proposal.id!==`r_${segment.id}_coverage`
      || proposal.label!==segment.text || !equalSet(proposal.evidence_concept_ids,segment.concept_ids || []))) fail();
    const options=new Set(['separate','background','unknown',...proposal.group_option_ids.map(id=>`with_group_${id}`),...proposal.relation_option_ids.map(id=>`with_relation_${id}`)]);
    if (proposal.group_option_ids.length<groups.size || proposal.relation_option_ids.length<index) {
      uncertain=true;
      if (!data.notes.length) fail();
    }
    const judgmentKey=`relational_${proposal.id}`;
    const answer=auditAnswer(segment.judgments?.[judgmentKey],options);
    const decision=data.decisions[index];
    if (!record(decision) || decision.proposal_id!==proposal.id || decisions.has(decision.proposal_id)
      || decision.judgment_key!==judgmentKey || decision.confidence!==answer.confidence
      || !['supported','uncertain'].includes(decision.certainty)) fail();
    let selectedChoice=answer.choice;
    if (requiresConfirmation) {
      const verificationKey=answer.choice==='unknown'?null:`verify_relational_${proposal.id}`;
      if (decision.verification_key!==verificationKey) fail();
      if (verificationKey) {
        verificationKeys.add(verificationKey);
        const verification=auditAnswer(segment.judgments?.[verificationKey],verificationOptions);
        if (!verification.supported || verification.choice!=='confirmed') selectedChoice='unknown';
      }
    } else if (Object.hasOwn(decision,'verification_key') && decision.verification_key!==null) fail();
    let role=selectedChoice, groupId=null, relationId=null, resolution=null, supported=answer.supported;
    if (selectedChoice==='separate') resolution={kind:'relation',id:proposal.id};
    else if (selectedChoice.startsWith('with_group_')) {
      groupId=selectedChoice.slice('with_group_'.length); role='represented'; resolution={kind:'group',id:groupId};
      supported=supported && segment.memory?.assessable===true && groups.get(groupId).concept_ids.every(id=>memoryDecisions.get(id)?.certainty==='supported');
    } else if (selectedChoice.startsWith('with_relation_')) {
      relationId=selectedChoice.slice('with_relation_'.length); resolution=resolutions.get(relationId);
      if (!resolution) { role='unknown'; relationId=null; supported=false; }
      else { role='represented'; supported=supported && decisions.get(relationId)?.certainty==='supported'; }
    }
    if (role==='unknown') { supported=false; assessable=false; }
    const certainty=supported?'supported':'uncertain';
    if (decision.role!==role || decision.represented_by_group_id!==groupId || decision.represented_by_relation_id!==relationId
      || decision.certainty!==certainty) fail();
    uncertain ||= !supported;
    proposals.set(proposal.id,proposal); decisions.set(proposal.id,decision); resolutions.set(proposal.id,resolution);
    if (resolution?.kind==='relation') {
      // Only the root separate decision decides acceptance; aliases add evidence, not support.
      if (!expectedUnits.has(resolution.id)) expectedUnits.set(resolution.id,{proposalIds:[],evidenceIds:new Set(),connectionKeys:new Set(),accepted:answer.supported});
      const unit=expectedUnits.get(resolution.id);
      unit.proposalIds.push(proposal.id);
      proposal.evidence_concept_ids.forEach(id=>unit.evidenceIds.add(id));
      proposal.connection_keys.forEach(key=>unit.connectionKeys.add(key));
    }
  }
  // The final audit cannot disappear while leaving an apparently complete count.
  if ((segment.concept_ids || []).length && !proposals.has(`r_${segment.id}_coverage`)) fail();
  for (const id of pool) {
    if (byId.get(id)?.kind!=='relation') continue;
    const proposal=proposals.get(`r_${segment.id}_${id}`);
    if (!proposal || !proposal.basis.includes('predicate') || !proposal.evidence_concept_ids.includes(id)) fail();
  }
  for (const edge of semantic.values()) {
    if (edge.relation==='same_referent') continue;
    const predicates=[edge.from_concept_id,edge.to_concept_id].filter(id=>byId.get(id)?.kind==='relation');
    const expectedIds=['predicate_argument','property'].includes(edge.relation) && predicates.length
      ? predicates.map(id=>`r_${segment.id}_${id}`) : [`r_${segment.id}_${edge.judgment_key}`];
    if (expectedIds.some(id=>!proposals.get(id)?.connection_keys.includes(edge.judgment_key))) fail();
  }
  if (Object.keys(segment.judgments || {}).some(key=>(key.startsWith('relational_') && !proposals.has(key.slice('relational_'.length)))
    || (key.startsWith('verify_relational_') && !verificationKeys.has(key)))) fail();
  if (data.assessable!==assessable || data.uncertain!==uncertain || (uncertain && !data.notes.length)
    || data.units.length!==expectedUnits.size) fail();
  const unitIds=new Set();
  for (const unit of data.units) {
    const root=typeof unit?.id==='string' ? unit.id.slice('relunit_'.length) : null;
    const expected=expectedUnits.get(root);
    if (!record(unit) || !expected || unit.id!==`relunit_${root}` || unitIds.has(unit.id)
      || groups.has(unit.id) || unit.label!==proposals.get(root).label || !equalSet(unit.proposal_ids,expected.proposalIds)
      || !equalSet(unit.evidence_concept_ids,[...expected.evidenceIds]) || !equalSet(unit.connection_keys,[...expected.connectionKeys])) fail();
    // Current responses flag acceptance and explain an excluded unit; older ones carry neither.
    const flagged=Object.hasOwn(unit,'accepted');
    if ((flagged && unit.accepted!==expected.accepted) || Object.hasOwn(unit,'reason')!==(flagged && !unit.accepted)
      || (Object.hasOwn(unit,'reason') && (typeof unit.reason!=='string' || !unit.reason.trim()))) fail();
    unitIds.add(unit.id);
  }
  if (segment.reading_trace) {
    const trace=segment.reading_trace;
    if (trace.assessable!==(segment.memory?.assessable===true && data.assessable)
      || trace.uncertain!==(segment.memory?.uncertain===true || data.uncertain)
      || !Array.isArray(trace.relational_groups) || trace.relational_groups.length!==data.units.length) fail();
    const traced=new Set();
    for (const item of trace.relational_groups) {
      const unit=data.units.find(unit=>unit.id===item?.unit_id);
      if (!unit || traced.has(item.unit_id) || !equalSet(item.evidence_concept_ids,unit.evidence_concept_ids)
        || !equalSet(item.proposal_ids,unit.proposal_ids) || !equalSet(item.connection_keys,unit.connection_keys)) fail();
      traced.add(item.unit_id);
    }
  }
  return data;
}
