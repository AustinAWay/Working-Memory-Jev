export const ACTIVE_GROUPS_VERSION = 'active-groups-v1';
const roles = new Set(['separate', 'grouped', 'background', 'unknown']);
const fail = () => { throw new Error('The active memory groups could not be verified against their source. Please try again.'); };

export function isKnownEmptyActiveGrouping(segment) {
  return segment?.memory?.assessable === true && Array.isArray(segment.suggested_units) && !segment.suggested_units.length
    && Array.isArray(segment.concept_ids) && segment.concept_ids.length > 0 && segment.concept_ids.every(id => {
      const answer = segment.judgments?.[`familiarity_${id}`];
      if (answer?.type !== 'choice' || answer.choice !== 'none' || typeof answer.confidence !== 'number' || !Number.isFinite(answer.confidence)
        || answer.confidence < 0.55 || answer.confidence > 1 || !answer.probabilities) return false;
      const values = Object.values(answer.probabilities);
      if (!values.length || values.some(value => typeof value !== 'number' || !Number.isFinite(value) || value < 0 || value > 1)) return false;
      values.sort((a, b) => b - a);
      return answer.probabilities.none === values[0] && values[0] >= 0.6 && values[0] - (values[1] ?? 0) >= 0.15;
    });
}

/** Reject malformed proposals instead of silently replacing them with phrase counts. */
export function validateActiveGroups(segment, concepts) {
  if (!Object.hasOwn(segment, 'suggested_units') && !Object.hasOwn(segment, 'memory')) return null;
  const { memory, suggested_units: groups } = segment;
  if (!memory || memory.version !== ACTIVE_GROUPS_VERSION || typeof memory.uncertain !== 'boolean'
    || typeof memory.assessable !== 'boolean' || !Array.isArray(memory.notes) || memory.notes.some(note => typeof note !== 'string')
    || !Array.isArray(memory.decisions) || !Array.isArray(groups) || !Array.isArray(segment.suggested_unit_ids)
    || !Array.isArray(segment.concept_ids) || new Set(segment.concept_ids).size !== segment.concept_ids.length) fail();
  if (Object.entries(segment.judgments || {}).some(([key, answer]) => key.startsWith('memory_') && answer?.type === 'unavailable')
    && (memory.assessable || !memory.uncertain)) fail();
  const currentIds = new Set(segment.concept_ids);
  const byId = new Map(concepts.map(concept => [concept.id, concept]));
  const validSource = id => {
    const concept = byId.get(id);
    return concept && Number.isInteger(concept.start) && Number.isInteger(concept.end)
      && concept.start >= 0 && concept.end > concept.start && concept.end <= segment.end
      && (concept.segment_id === segment.id
        ? currentIds.has(id) && concept.start >= segment.start
        : concept.end <= segment.start && Object.hasOwn(segment.judgments || {}, `dependency_${id}`));
  };
  const decisions = new Map();
  let priorCount = 0;
  for (const [index, decision] of memory.decisions.entries()) {
    if (!decision || !validSource(decision.concept_id) || decisions.has(decision.concept_id) || !roles.has(decision.role)
      || typeof decision.confidence !== 'number' || !Number.isFinite(decision.confidence) || decision.confidence < 0 || decision.confidence > 1) fail();
    if (decision.certainty !== undefined && !['supported', 'uncertain'].includes(decision.certainty)) fail();
    const anchor = decisions.get(decision.anchor_id);
    if (decision.role === 'grouped') {
      if (typeof decision.anchor_id !== 'string' || !['separate', 'grouped', 'unknown'].includes(anchor?.role)) fail();
    } else if (decision.anchor_id !== null) fail();
    // A coherent join can retain an unresolved root without claiming certainty
    // or splitting every descendant into a separate counted group.
    const unknownRoot = decision.role === 'unknown' || anchor?.unknownRoot === true;
    if (unknownRoot && (!memory.uncertain || decision.certainty === 'supported')) fail();
    if (byId.get(decision.concept_id).segment_id !== segment.id) priorCount += 1;
    decisions.set(decision.concept_id, { ...decision, index, unknownRoot });
  }
  if (priorCount > 12 || segment.concept_ids.some(id => !decisions.has(id) || byId.get(id)?.segment_id !== segment.id)) fail();
  const groupIds = new Set();
  const membership = new Map();
  for (const group of groups) {
    if (!group || typeof group.id !== 'string' || !group.id || groupIds.has(group.id)
      || typeof group.label !== 'string' || !group.label.trim() || !Array.isArray(group.concept_ids) || !group.concept_ids.length) fail();
    groupIds.add(group.id);
    let roots = 0;
    for (const id of group.concept_ids) {
      const decision = decisions.get(id);
      if (!validSource(id) || !decision || membership.has(id) || decision.role === 'background') fail();
      if (decision.role !== 'grouped') roots += 1;
      membership.set(id, group.id);
    }
    if (roots !== 1) fail();
  }
  for (const decision of decisions.values()) {
    if (decision.role === 'background') {
      if (membership.has(decision.concept_id)) fail();
    } else if (!membership.has(decision.concept_id)
      || (decision.role === 'grouped' && membership.get(decision.anchor_id) !== membership.get(decision.concept_id))) fail();
  }
  if (new Set(segment.suggested_unit_ids).size !== segment.suggested_unit_ids.length
    || segment.suggested_unit_ids.length !== membership.size || segment.suggested_unit_ids.some(id => !membership.has(id))
    || (memory.assessable && groups.length === 0 && !isKnownEmptyActiveGrouping(segment))) fail();
  return groups;
}
