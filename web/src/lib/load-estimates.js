import { createScenario, scenarioCount, scenarioIsProvisional } from './scenarios.js';
import { ACTIVE_GROUPS_VERSION, validateActiveGroups } from './active-groups.js';
import { validateRelationalMemory } from './relational-memory.js';

const FEATURES = ['terminology', 'prerequisite', 'reference', 'condition', 'integration'];
const UNKNOWN_PROFILE = new Set(['', 'unknown', 'not sure', 'unsure']);
const METHOD = {
  version: 'scenario-counts-v1',
  average: 'Arithmetic mean of the current top-level element counts across distinct clauses; each clause has equal weight. Groups replace their members. Missing counts leave the average unavailable.',
  peak: 'Largest current top-level element count across distinct clauses. A partial peak covers only assessed clauses. Counts depend on the stated grouping assumptions, not measured working-memory demand.',
  confidence: 'Unvalidated evidence-confidence heuristic, not a probability of correctness or a learner outcome. Moderate requires complete coverage, reviewed groupings, specified learner context, and supported source judgments. Otherwise confidence is Low or unavailable. Both grades conservatively consider the whole passage.',
};
const ACTIVE_METHOD = {
  version: ACTIVE_GROUPS_VERSION,
  average: 'Arithmetic mean of the currently active group counts across distinct clauses, with equal clause weights. Integrated source mentions count as one group; background or released concepts and earlier connections do not add units. Missing active-group assessments leave the average unavailable.',
  peak: 'Largest currently active group count across distinct clauses. A partial peak covers only assessed clauses. Educator grouping edits replace the proposals; these are assumptions about current activity, not measured memory demand.',
  confidence: 'Unvalidated heuristic conditional on the current active grouping and reading-grade baseline, not a numeric probability or learner outcome. Uncertain memory decisions, incomplete coverage, unresolved context, or unreviewed groupings lower confidence. Reviewed empty groups or reliably identified noncontent can be zero; unassessable automatic groupings cannot.',
};
const RELATIONAL_METHOD = {
  version: 'relational-provisional-counts-v2',
  average: 'Arithmetic mean of current primary Jev groups plus accepted extra connection units across reading steps, with equal step weights. Educator edits replace the current grouping. Unresolved connections may change the estimate; it is not a lower bound. Missing primary grouping keeps the complete average unavailable.',
  peak: 'Largest current grouping count, including accepted extra connection units. A represented connection adds no duplicate unit; multiple verified lines may support one connection unit. With unresolved connection coverage this is a provisional peak. A partial peak covers only steps with available primary groupings. These are estimates, not measured memory demand.',
  confidence: 'Unvalidated heuristic conditional on primary grouping and relational accounting. Unresolved optional accounting preserves a provisional Jev estimate with Low confidence. Unavailable primary grouping is not counted as zero. Educator review cannot erase unresolved model evidence or turn the estimate into a measured probability.',
};
const isRecord = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const isProbability = value => typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 1;
const specified = value => typeof value === 'string' && !UNKNOWN_PROFILE.has(value.trim().toLowerCase());

// The backend validates the wire schema. These checks also protect older exports
// or partial client state; they do not turn model probabilities into score odds.
function supported(answer) {
  if (!isRecord(answer) || answer.type !== 'choice' || !isProbability(answer.confidence)
    || answer.confidence < 0.55 || answer.choice === 'unknown' || !isRecord(answer.probabilities)) return false;
  const values = Object.values(answer.probabilities);
  if (!values.length || !values.every(isProbability) || !Object.hasOwn(answer.probabilities, answer.choice)) return false;
  values.sort((a, b) => b - a);
  return answer.probabilities[answer.choice] === values[0] && values[0] >= 0.6
    && values[0] - (values[1] ?? 0) >= 0.15;
}

export function buildLoadEstimates(analysis, scenarios = {}, { coverageLimited = false, incomplete = false } = {}) {
  const reasons = new Set();
  const sourceReason = () => reasons.add('Some elements lack consistent source references.');
  const evidenceReason = () => reasons.add('Some source judgments are missing or uncertain.');
  const familiarityReason = () => reasons.add('Familiarity with some relevant elements is unresolved.');
  const segments = [...new Map((analysis?.segments || []).filter(Boolean).map(segment => [segment.id, segment])).values()];
  const activeMode = segments.some(segment => Object.hasOwn(segment, 'suggested_units') || Object.hasOwn(segment, 'memory'));
  const relationalMode = segments.some(segment => Object.hasOwn(segment,'relational_memory'));
  const segmentById = new Map(segments.map(segment => [segment.id, segment]));
  const concepts = Array.isArray(analysis?.concepts) ? analysis.concepts : [];
  const conceptById = new Map(concepts.map(concept => [concept.id, concept]));
  if (coverageLimited || analysis?.meta?.coverage_limited !== false || analysis?.meta?.coverage_notes?.length) {
    reasons.add('Source coverage is limited or unverified.');
  }
  if (!specified(analysis?.profile?.goal) || !specified(analysis?.profile?.known_concepts)
    || analysis?.profile?.presentation !== 'visible') {
    reasons.add('The learning goal, prior knowledge, or visible-text context is not established.');
  }
  if (activeMode && (!Number.isInteger(analysis?.profile?.reading_grade) || analysis.profile.reading_grade < 1 || analysis.profile.reading_grade > 12)) {
    reasons.add('The reading-grade baseline is not established.');
  }

  const validSource = (id, target) => {
    const concept = conceptById.get(id);
    const owner = segmentById.get(concept?.segment_id);
    return concept && owner && Number.isFinite(concept.start) && Number.isFinite(concept.end)
      && concept.start >= owner.start && concept.end > concept.start && concept.end <= owner.end
      && concept.end <= target.end;
  };
  const inspectUnits = (units, segment) => {
    for (const unit of units) {
      if (!isRecord(unit)) { sourceReason(); continue; }
      if (Array.isArray(unit.children) && unit.children.length) {
        inspectUnits(unit.children, segment);
      } else if (unit.relational === true) {
        if (!Array.isArray(unit.evidenceConceptIds) || !unit.evidenceConceptIds.length
          || unit.evidenceConceptIds.some(id=>!validSource(id,segment)) || !Array.isArray(unit.proposalIds)
          || !unit.proposalIds.length || unit.proposalIds.some(id=>!segment.relational_memory?.proposals?.some(proposal=>proposal.id===id))) sourceReason();
      } else {
        if (!unit.conceptId || !validSource(unit.conceptId, segment)) sourceReason();
        if (!['known', 'new'].includes(unit.familiarity)) familiarityReason();
      }
    }
  };

  const counts = segments.map(segment => {
    const current = Array.isArray(segment.concept_ids) ? segment.concept_ids : [];
    const suggested = Array.isArray(segment.suggested_unit_ids) ? segment.suggested_unit_ids : [];
    const explicit = Object.hasOwn(scenarios || {}, segment.id);
    const fallbackComplete = Array.isArray(segment.suggested_unit_ids) && suggested.every(id => conceptById.has(id));
    const hasActiveGroups = Object.hasOwn(segment, 'suggested_units') || Object.hasOwn(segment, 'memory');
    let activeValid = true;
    try { validateActiveGroups(segment, concepts); } catch { activeValid = false; sourceReason(); }
    try { validateRelationalMemory(segment, concepts); } catch { activeValid = false; sourceReason(); }
    let scenario = explicit ? scenarios[segment.id] : null;
    if (!explicit && fallbackComplete && activeValid) {
      try { scenario = createScenario(segment, concepts); } catch { sourceReason(); }
    }
    if (activeMode && !hasActiveGroups) reasons.add('Some clauses still use legacy source-phrase proposals.');
    if (hasActiveGroups && (segment.memory?.uncertain || segment.memory?.decisions?.some(decision => decision.role === 'unknown' || decision.certainty === 'uncertain' || decision.confidence < 0.55))) {
      reasons.add('Some active-group decisions are uncertain.');
    }
    if (hasActiveGroups && segment.memory?.assessable !== true) reasons.add('Some active groupings could not be assessed automatically.');
    if (segment.relational_memory?.uncertain) reasons.add('Some connection-load decisions are uncertain.');
    if (segment.relational_memory?.assessable === false) reasons.add('Unresolved connections may change this provisional estimate.');
    if (relationalMode && !Object.hasOwn(segment,'relational_memory')) reasons.add('Some steps lack connection-load accounting.');
    if (scenario?.confirmed !== true) reasons.add('Some groupings have not been reviewed.');
    if (!segment.id || scenario?.segmentId !== segment.id || !Array.isArray(segment.concept_ids)
      || !Array.isArray(segment.suggested_unit_ids)) sourceReason();
    if ([...current, ...suggested].some(id => !validSource(id, segment))
      || current.some(id => conceptById.get(id)?.segment_id !== segment.id)) sourceReason();
    if (suggested.some(id => !['known', 'new'].includes(conceptById.get(id)?.familiarity))) familiarityReason();

    const flags = segment.flags;
    const dependencies = segment.dependencies;
    if (!Array.isArray(flags) || !Array.isArray(dependencies)) evidenceReason();
    if ((flags || []).some(flag => flag?.certainty !== 'supported')
      || (dependencies || []).some(dependency => dependency?.decision !== 'needed')) {
      reasons.add('Some flags or earlier connections still need review.');
    }
    for (const dependency of dependencies || []) {
      if (!validSource(dependency?.concept_id, segment)
        || conceptById.get(dependency?.concept_id)?.segment_id !== dependency?.source_segment_id) sourceReason();
    }
    const judgments = isRecord(segment.judgments) ? segment.judgments : {};
    const required = [...FEATURES, ...current.map(id => `familiarity_${id}`),
      ...(dependencies || []).map(dependency => `dependency_${dependency?.concept_id}`)];
    if (required.some(key => !supported(judgments[key])) || Object.values(judgments).some(answer => !supported(answer))) evidenceReason();
    if (Array.isArray(scenario?.units)) inspectUnits(scenario.units, segment);
    const unassessedEmpty = scenario?.confirmed !== true && scenario?.units?.length === 0
      && current.length === 0 && suggested.length === 0;
    const value=activeValid && !unassessedEmpty ? scenarioCount(scenario, segment) : null;
    return { id: segment.id, value, provisional:value!==null && scenarioIsProvisional(scenario,segment) };
  });

  const assessed = counts.filter(item => item.value !== null);
  const partial = incomplete || !counts.length || assessed.length !== counts.length;
  if (partial) reasons.add('Some clause groupings could not be assessed.');
  const average = partial ? null : assessed.reduce((sum, item) => sum + item.value, 0) / counts.length;
  const peak = assessed.length ? Math.max(...assessed.map(item => item.value)) : null;
  const provisional=counts.some(item=>item.provisional);
  const relationalComplete=relationalMode ? segments.every(segment=>segment.relational_memory?.assessable===true) : null;
  const confidence = value => ({
    level: value === null ? 'unavailable' : reasons.size ? 'low' : 'moderate',
    label: value === null ? 'Unavailable' : reasons.size ? 'Low' : 'Moderate',
    reasons: value === null ? ['A complete count is not available.', ...reasons]
      : reasons.size ? [...reasons] : ['All groupings are reviewed and available source checks support the stated assumptions.'],
  });
  return {
    provisional, relationalComplete,
    average: { value: average, confidence: confidence(average), provisional:average!==null && provisional },
    peak: { value: peak, confidence: confidence(peak), partial, provisional:peak!==null && provisional,
      segmentIds: assessed.filter(item => item.value === peak).map(item => item.id) },
    clauseCount: counts.length, assessedClauseCount: assessed.length, method: { ...(relationalMode ? RELATIONAL_METHOD : activeMode ? ACTIVE_METHOD : METHOD) },
  };
}
