import { allConceptIds, allEvidenceConceptIds, allRelationalUnits, createScenario, scenarioCount, scenarioIsProvisional } from './scenarios.js';
import { connectionsForGroups, validateSemanticConnections } from './semantic-connections.js';

const validSpan = (source, passage) => source && Number.isInteger(source.start)
  && Number.isInteger(source.end) && source.start >= 0 && source.end > source.start && source.end <= passage.length;
const customLeaves = unit => Array.isArray(unit.children) ? unit.children.flatMap(customLeaves)
  : !unit.conceptId && !unit.relational && typeof unit.label === 'string' ? [unit.label] : [];

export function loadTone(count, capacity) {
  if (!Number.isFinite(count) || count < 0) return 'unknown';
  if (count > capacity) return 'over';
  if (count === capacity) return 'high';
  return count / capacity <= 0.4 ? 'light' : 'medium';
}

/** Source membership, not word-by-word occupancy. Offsets are UTF-16. */
export function sourceParts(passage, start, end, groups = [], selectedGroupId = null) {
  const spans = groups.flatMap(group => (group.sources || []).filter(source => validSpan(source, passage)
    && source.start < end && source.end > start).map(source => ({...source, group})));
  const boundaries = [...new Set([start, end, ...spans.flatMap(source => [Math.max(start, source.start), Math.min(end, source.end)])])].sort((a,b) => a-b);
  const parts = boundaries.slice(0,-1).map((left,i) => {
    const right = boundaries[i+1];
    const members = [...new Map(spans.filter(source => source.start <= left && source.end >= right).map(source => [source.group.id,source.group])).values()];
    return {start:left,end:right,text:passage.slice(left,right),groupIds:members.map(group=>group.id),
      groupNumbers:members.map(group=>group.number),selected:members.some(group=>group.id===selectedGroupId)};
  });
  // Overlapping parser mentions in one group should not repeat the same badge
  // halfway through a phrase. This merges display spans, never source identities.
  return parts.reduce((merged,part)=>{
    const previous=merged.at(-1);
    if (previous && previous.end===part.start && previous.selected===part.selected
      && previous.groupIds.join('\0')===part.groupIds.join('\0')) {
      previous.end=part.end; previous.text+=part.text;
    } else merged.push({...part});
    return merged;
  },[]);
}

// Evidence can support multiple independent relationships. It is not ownership
// and cannot establish continuity; only the audited relationship's provenance can.
function relationIdentities(segment, concepts) {
  let connections;
  try { connections=validateSemanticConnections(segment,concepts); } catch { connections=[]; }
  const verified=new Map(connections.map(edge=>[edge.judgment_key,edge]));
  const byId=new Map(concepts.map(source=>[source.id,source]));
  return new Map((segment.relational_memory?.proposals || []).map(proposal=>{
    if (proposal.basis.includes('coverage')) return [proposal.id,`coverage:${segment.id}:${proposal.id}`];
    const prefix=`r_${segment.id}_`;
    const anchor=proposal.id.startsWith(prefix)?proposal.id.slice(prefix.length):null;
    if (proposal.basis.includes('predicate') && byId.get(anchor)?.kind==='relation'
      && proposal.evidence_concept_ids.includes(anchor)) return [proposal.id,`predicate:${anchor}`];
    const links=proposal.connection_keys.map(key=>verified.get(key));
    if (links.length && links.every(Boolean)) {
      const signature=links.map(edge=>[edge.judgment_key,edge.relation]).sort((a,b)=>a[0].localeCompare(b[0]));
      return [proposal.id,`binding:${JSON.stringify(signature)}`];
    }
    return [proposal.id,`local:${segment.id}:${proposal.id}`];
  }));
}

function unitRelationIdentities(relationalUnits, identities) {
  return [...new Set(relationalUnits.flatMap(unit=>{
    const keys=(unit.proposalIds || []).map(id=>identities.get(id)).filter(Boolean);
    const stable=keys.filter(key=>key.startsWith('predicate:') || key.startsWith('binding:'));
    // A coverage alias is another audit of this same unit, not an additional
    // relationship that must remain active after its own reading step ends.
    return stable.length?stable:keys;
  }))];
}

function relationshipStates(segment, scenario, groups, identities) {
  const decisions=new Map((segment.relational_memory?.decisions || []).map(decision=>[decision.proposal_id,decision]));
  const activeProposals=new Set(groups.flatMap(group=>group.relationProposalIds));
  const nodeIds=new Set();
  const visit=unit=>{nodeIds.add(unit.id);(unit.children || []).forEach(visit);};
  (scenario?.units || []).forEach(visit);
  const resolve=(id,seen=new Set())=>{
    if (seen.has(id)) return 'untracked';
    seen.add(id);
    const decision=decisions.get(id);
    if (decision?.role==='background') return 'background';
    if (decision?.role==='separate') return activeProposals.has(id)?'active':'untracked';
    if (decision?.role!=='represented') return 'untracked';
    if (decision.represented_by_group_id) return nodeIds.has(decision.represented_by_group_id)?'active':'untracked';
    const target=resolve(decision.represented_by_relation_id,seen);
    return target==='active'?'active':'untracked';
  };
  return new Map([...identities].map(([id,key])=>[key,resolve(id)]));
}

function numberGroups(groups, previous) {
  const used = new Set();
  // Shared lexical ownership or a specific audited relationship can continue a
  // group; equal labels and overlapping relationship evidence cannot.
  for (const group of groups) {
    const candidates = previous.filter(prior => prior.number <= groups.length && !used.has(prior.number))
      .map(prior => ({prior,overlap:prior.conceptIds.filter(id=>group.conceptIds.includes(id)).length
        + prior.relationIdentityKeys.filter(key=>group.relationIdentityKeys.includes(key)).length}))
      .filter(item=>item.overlap).sort((a,b)=>b.overlap-a.overlap || a.prior.number-b.prior.number);
    if (candidates.length) { group.number=candidates[0].prior.number; used.add(group.number); }
  }
  for (const group of groups) {
    if (group.number) continue;
    let number=1;
    while (used.has(number)) number++;
    group.number=number;
    used.add(number);
  }
  return groups;
}

export function buildMemoryTrace(analysis, scenarios = {}, capacity) {
  if (!Number.isInteger(capacity) || capacity < 1 || capacity > 5) throw new RangeError('Choose a slot budget from 1 through 5.');
  const passage = analysis.passage || '';
  const concepts = analysis.concepts || [];
  const byId = new Map(concepts.map(source=>[source.id,source]));
  const segments = (analysis.segments || []).filter(segment=>validSpan(segment,passage)).toSorted((a,b)=>a.start-b.start);
  const steps = [];
  for (const segment of segments) {
    let scenario = scenarios[segment.id];
    if (!Object.hasOwn(scenarios,segment.id)) {
      try { scenario=createScenario(segment,concepts); } catch { scenario=null; }
    }
    const count = scenarioCount(scenario,segment);
    const previous = steps.at(-1);
    const identities=relationIdentities(segment,concepts);
    const groups = numberGroups((scenario?.units || []).map(unit => {
      const conceptIds=[...new Set(allConceptIds([unit]))];
      const evidenceConceptIds=allEvidenceConceptIds([unit]);
      const relationalUnits=allRelationalUnits([unit]);
      const sources=evidenceConceptIds.map(id=>byId.get(id)).filter(source=>validSpan(source,passage) && source.end<=segment.end)
        .toSorted((a,b)=>a.start-b.start).map(source=>({id:source.id,start:source.start,end:source.end,
          text:passage.slice(source.start,source.end),kind:source.kind,earlier:source.end<=segment.start}));
      return {id:unit.id,label:unit.label,conceptIds,evidenceConceptIds,sources,
        relational:relationalUnits.length>0,relationProposalIds:relationalUnits.flatMap(item=>item.proposalIds || []),
        relationIdentityKeys:unitRelationIdentities(relationalUnits,identities),
        custom:!sources.length&&!relationalUnits.length,customLabels:customLeaves(unit)};
    }),previous?.groups || []);
    const activeIds=new Set(groups.flatMap(group=>group.conceptIds));
    const activeRelationships=new Set(groups.flatMap(group=>group.relationIdentityKeys));
    const relationshipStatus=relationshipStates(segment,scenario,groups,identities);
    const decisions=segment.memory?.decisions || [];
    const background=new Set(decisions.filter(decision=>decision.role==='background').map(decision=>decision.concept_id));
    const released=[];
    const untracked=[];
    if (previous?.count !== null && count !== null) {
      for (const prior of previous?.groups || []) {
        if (prior.conceptIds.some(id=>activeIds.has(id))) continue;
        if (prior.relationIdentityKeys.some(key=>activeRelationships.has(key) || relationshipStatus.get(key)==='active')) continue;
        const explicitRelease=(prior.conceptIds.length || prior.relationIdentityKeys.length) && !prior.customLabels.length
          && (!prior.relational || prior.relationIdentityKeys.length)
          && prior.conceptIds.every(id=>background.has(id))
          && prior.relationIdentityKeys.every(key=>relationshipStatus.get(key)==='background');
        (explicitRelease?released:untracked).push(prior);
      }
    }
    const connections=connectionsForGroups(segment, concepts, groups);
    steps.push({id:segment.id,index:steps.length,sentenceId:segment.sentence_id,start:segment.start,end:segment.end,
      text:passage.slice(segment.start,segment.end),count,confirmed:scenario?.confirmed===true,
      provisional:scenarioIsProvisional(scenario,segment),
      uncertain:count===null || scenario?.confirmed!==true || segment.memory?.uncertain===true || segment.relational_memory?.uncertain===true,
      groups,connections,released,untracked});
  }
  const sentences=(analysis.sentences || []).filter(sentence=>validSpan(sentence,passage)).map(sentence=>{
    const members=steps.filter(step=>step.sentenceId===sentence.id);
    const counts=members.map(step=>step.count).filter(count=>count!==null);
    return {...sentence,text:passage.slice(sentence.start,sentence.end),peak:counts.length?Math.max(...counts):null,
      incomplete:!members.length || counts.length!==members.length,stepIds:members.map(step=>step.id)};
  });
  const boundaries=[...new Set([0,passage.length,...sentences.flatMap(sentence=>[sentence.start,sentence.end]),...steps.flatMap(step=>[step.start,step.end])])].sort((a,b)=>a-b);
  const parts=boundaries.slice(0,-1).map((start,i)=>{
    const end=boundaries[i+1];
    return {start,end,text:passage.slice(start,end),sentenceId:sentences.find(sentence=>sentence.start<=start && sentence.end>=end)?.id || null,
      stepId:steps.find(step=>step.start<=start && step.end>=end)?.id || null};
  });
  return {steps,sentences,parts};
}
