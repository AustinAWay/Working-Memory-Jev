import { isRecord as record, validateChoiceSupport } from './decisions.js';

export const SEMANTIC_CONNECTIONS_VERSION = 'semantic-connections-v1';
export const RELATION_LABELS = Object.freeze({same_referent:'Same referent', predicate_argument:'Participant',
  property:'Property', condition:'Condition', comparison:'Comparison', cause:'Cause'});
const relations = new Set(Object.keys(RELATION_LABELS));
const options = new Set([...relations, 'none', 'unknown']);
const verificationOptions = new Set(['confirmed', 'contradicted', 'unknown']);
const bases = new Set(['grouping', 'syntax', 'reference']);
const fail = () => { throw new Error('The semantic connections could not be verified against their evidence. Please try again.'); };

/** Group membership never constitutes evidence of a semantic relationship. */
export function validateSemanticConnections(segment, concepts) {
  if (!Object.hasOwn(segment, 'semantic_connections')) {
    const orphanJudgments = Object.keys(segment.judgments || {}).some(key=>key.startsWith('connection_') || key.startsWith('verify_connection_'));
    const traceEdges = segment.reading_trace?.connections;
    const semanticTrace = Array.isArray(traceEdges) && traceEdges.some(edge=>record(edge)
      && ['relation','judgment_key','verification_key'].some(key=>Object.hasOwn(edge,key)));
    if (orphanJudgments || semanticTrace) fail();
    return [];
  }
  const data = segment.semantic_connections;
  if (!record(data) || data.version !== SEMANTIC_CONNECTIONS_VERSION || !Array.isArray(data.proposals)
    || !Array.isArray(data.connections) || !Number.isInteger(data.unresolved_count) || data.unresolved_count < 0) fail();
  const byId = new Map(concepts.map(concept=>[concept.id,concept]));
  const activeIds = new Set([...(segment.concept_ids || []), ...(segment.suggested_unit_ids || []),
    ...(segment.memory?.decisions || []).map(decision=>decision.concept_id)]);
  const currentIds = new Set(segment.concept_ids || []);
  const sourceValid = id => {
    const source=byId.get(id);
    return typeof id === 'string' && activeIds.has(id) && source && Number.isInteger(source.start) && Number.isInteger(source.end)
      && source.start >= 0 && source.end > source.start && source.end <= segment.end
      && (source.segment_id === segment.id ? currentIds.has(id) && source.start >= segment.start : source.end <= segment.start);
  };
  const proposals = new Map();
  const expected = new Map();
  const verificationKeys = new Set();
  let unresolved = 0;
  for (const proposal of data.proposals) {
    if (!record(proposal) || !sourceValid(proposal.from_concept_id) || !sourceValid(proposal.to_concept_id)
      || proposal.from_concept_id === proposal.to_concept_id
      || proposal.id !== `connection_${proposal.from_concept_id}_${proposal.to_concept_id}` || proposals.has(proposal.id)
      || (!currentIds.has(proposal.from_concept_id) && !currentIds.has(proposal.to_concept_id))
      || !Array.isArray(proposal.basis) || !proposal.basis.length || new Set(proposal.basis).size !== proposal.basis.length
      || proposal.basis.some(basis=>!bases.has(basis))) fail();
    proposals.set(proposal.id,proposal);
    const answer = segment.judgments?.[proposal.id];
    const supported = validateChoiceSupport(answer, options, fail);
    if (!supported || answer.choice === 'unknown') unresolved++;
    if (supported && relations.has(answer.choice)) {
      const verificationKey = `verify_${proposal.id}`;
      verificationKeys.add(verificationKey);
      const verification = segment.judgments?.[verificationKey];
      const verified = validateChoiceSupport(verification, verificationOptions, fail);
      if (!verified || verification.choice === 'unknown') unresolved++;
      else if (verification.choice === 'confirmed') expected.set(proposal.id,{proposal,relation:answer.choice,verificationKey});
    }
  }
  if (Object.keys(segment.judgments || {}).some(key=>(key.startsWith('connection_') && !proposals.has(key))
    || (key.startsWith('verify_connection_') && !verificationKeys.has(key)))) fail();
  if (data.unresolved_count !== unresolved || data.connections.length !== expected.size) fail();
  const seen = new Set();
  for (const edge of data.connections) {
    const accepted = expected.get(edge?.judgment_key);
    if (!record(edge) || !accepted || seen.has(edge.judgment_key) || edge.certainty !== 'supported'
      || edge.relation !== accepted.relation || edge.from_concept_id !== accepted.proposal.from_concept_id
      || edge.to_concept_id !== accepted.proposal.to_concept_id || edge.verification_key !== accepted.verificationKey) fail();
    seen.add(edge.judgment_key);
  }
  if (segment.reading_trace) {
    const traceEdges = segment.reading_trace.connections;
    if (!Array.isArray(traceEdges) || traceEdges.length !== data.connections.length) fail();
    const traceSeen = new Set();
    for (const edge of traceEdges) {
      const accepted = data.connections.find(item=>item.judgment_key===edge?.judgment_key);
      if (!record(edge) || !accepted || traceSeen.has(edge.judgment_key)
        || ['from_concept_id','to_concept_id','relation','certainty','verification_key'].some(key=>edge[key]!==accepted[key])) fail();
      const prior = [edge.from_concept_id,edge.to_concept_id].some(id=>byId.get(id).segment_id!==segment.id);
      if (edge.kind !== (prior?'prior':'grouping')) fail();
      traceSeen.add(edge.judgment_key);
    }
  }
  return data.connections;
}

/** Educator edits may remove endpoints, but cannot create semantic evidence. */
export function connectionsForGroups(segment, concepts, groups) {
  let accepted;
  try { accepted=validateSemanticConnections(segment,concepts); } catch { return []; }
  return accepted.flatMap(edge=>{
    const fromGroups=groups.filter(group=>group.sources.some(source=>source.id===edge.from_concept_id));
    const toGroups=groups.filter(group=>group.sources.some(source=>source.id===edge.to_concept_id));
    if (!fromGroups.length || !toGroups.length) return [];
    return [{fromId:edge.from_concept_id,toId:edge.to_concept_id,groupId:toGroups[0].id,
      groupIds:[...new Set([...fromGroups,...toGroups].map(group=>group.id))],relation:edge.relation,certainty:edge.certainty,
      judgmentKey:edge.judgment_key,verificationKey:edge.verification_key}];
  });
}
