import { ACTIVE_GROUPS_VERSION, isKnownEmptyActiveGrouping, validateActiveGroups } from './active-groups.js';
import { acceptedRelationalUnits, validateRelationalMemory } from './relational-memory.js';

/** A unit is an educator's counting assumption, never a measured cognitive chunk. */
const changed = (scenario, units) => ({ ...scenario, units, confirmed: false });
const fromConcept = (concept) => ({
  id: concept.id,
  label: concept.label,
  conceptId: concept.id,
  familiarity: concept.familiarity,
  assumption: false,
});

export function allConceptIds(units) {
  return units.flatMap(unit => unit.children ? allConceptIds(unit.children) : unit.conceptId ? [unit.conceptId] : []);
}

export function allRelationalUnits(units) {
  return units.flatMap(unit => unit.children ? allRelationalUnits(unit.children) : unit.relational === true ? [unit] : []);
}

export function allEvidenceConceptIds(units) {
  return [...new Set([...allConceptIds(units), ...allRelationalUnits(units).flatMap(unit=>unit.evidenceConceptIds || [])])];
}

export function availableSourceConcepts(scenario, concepts, segmentEnd) {
  const included = new Set(allConceptIds(scenario.units));
  return concepts.filter(concept => concept.end <= segmentEnd && !included.has(concept.id));
}

export function createScenario(segment, concepts) {
  const byId = new Map(concepts.map(concept => [concept.id, concept]));
  const activeGroups = validateActiveGroups(segment, concepts);
  const relational = validateRelationalMemory(segment, concepts);
  // Weak extra units stay in relational_memory for review; only accepted ones enter the count.
  const relationalUnits = acceptedRelationalUnits(segment, relational).map(unit=>({id:unit.id,label:unit.label,relational:true,
    evidenceConceptIds:[...unit.evidence_concept_ids],connectionKeys:[...unit.connection_keys],proposalIds:[...unit.proposal_ids],assumption:false}));
  const relationalFields = relational ? {relationalVersion:relational.version, relationalAssessable:relational.assessable} : {};
  if (activeGroups) {
    return {
      segmentId: segment.id, confirmed: false, memoryVersion: ACTIVE_GROUPS_VERSION,
      assessable: segment.memory.assessable,
      ...relationalFields,
      nonContentEmpty: isKnownEmptyActiveGrouping(segment),
      units: [...activeGroups.map(group => {
        const children = group.concept_ids.map(id => fromConcept(byId.get(id)));
        return children.length === 1
          ? { ...children[0], id: group.id, label: group.label }
          : { id: group.id, label: group.label, children, assumption: false };
      }), ...relationalUnits],
    };
  }
  return {
    segmentId: segment.id,
    confirmed: false,
    ...relationalFields,
    units: [...new Set(segment.suggested_unit_ids)].filter(id => byId.has(id)).map(id => fromConcept(byId.get(id))).concat(relationalUnits),
  };
}

export function scenarioCount(scenario, segment) {
  if (!Array.isArray(scenario?.units)) return null;
  if (scenario.confirmed === true) return scenario.units.length;
  if (!scenario.units.length && segment && !segment.concept_ids?.length && !segment.suggested_unit_ids?.length) return null;
  if (scenario.assessable === false || segment?.memory?.assessable === false
    || ((scenario.memoryVersion === ACTIVE_GROUPS_VERSION || segment?.memory?.version === ACTIVE_GROUPS_VERSION)
      && !scenario.units.length && !scenario.nonContentEmpty && !isKnownEmptyActiveGrouping(segment))) return null;
  return scenario.units.length;
}

/** Unresolved optional accounting qualifies a count; it does not erase valid Jev groups. */
export function scenarioIsProvisional(scenario, segment) {
  return scenarioCount(scenario,segment)!==null
    && (scenario?.relationalAssessable===false || segment?.relational_memory?.assessable===false);
}

export function addConcept(scenario, concept) {
  if (!concept || allConceptIds(scenario.units).includes(concept.id)) return scenario;
  return changed(scenario, [...scenario.units, fromConcept(concept)]);
}

export function addCustomUnit(scenario, label, id) {
  const clean = label.trim();
  if (!clean || !id || scenario.units.some(unit => unit.id === id)) return scenario;
  return changed(scenario, [...scenario.units, { id, label: clean, assumption: true, familiarity: 'unknown' }]);
}

export function removeUnit(scenario, id) {
  return changed(scenario, scenario.units.filter(unit => unit.id !== id));
}

export function mergeUnits(scenario, ids, label, groupId) {
  const selected = new Set(ids);
  const children = scenario.units.filter(unit => selected.has(unit.id));
  if (children.length < 2 || !label.trim() || !groupId || scenario.units.some(unit => unit.id === groupId)) return scenario;
  const firstIndex = scenario.units.findIndex(unit => selected.has(unit.id));
  const group = { id: groupId, label: label.trim(), children, assumption: true };
  const units = scenario.units.flatMap((unit, index) => index === firstIndex ? [group] : selected.has(unit.id) ? [] : [unit]);
  return changed(scenario, units);
}

export function splitUnit(scenario, id) {
  return changed(scenario, scenario.units.flatMap(unit => unit.id === id && unit.children ? unit.children : [unit]));
}

export function confirmScenario(scenario) {
  return { ...scenario, confirmed: true };
}

export function invalidateScenario(scenario) {
  return { ...scenario, confirmed: false };
}

export function setFamiliarity(scenario, conceptId, familiarity) {
  const update = units => units.map(unit => unit.children
    ? { ...unit, children: update(unit.children) }
    : unit.conceptId === conceptId ? { ...unit, familiarity } : unit);
  return changed(scenario, update(scenario.units));
}

export function scenarioVerdict(scenario, budget) {
  if (!Number.isInteger(budget) || budget < 1 || budget > 5) throw new RangeError('Choose a slot budget from 1 through 5.');
  if (!scenario.confirmed) return null;
  const count = scenario.units.length;
  const crossed = count > budget;
  return { count, budget, crossed, label: crossed ? 'Budget crossed' : 'Within this scenario' };
}
