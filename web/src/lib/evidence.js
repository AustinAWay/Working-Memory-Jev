import { validateActiveGroups } from './active-groups.js';
import { validateSemanticConnections } from './semantic-connections.js';
import { validateRelationalMemory } from './relational-memory.js';

const UNAVAILABLE_REASONS = new Set(['answer_keys', 'answer_type', 'choice_invalid', 'probability_keys',
  'probability_value', 'probability_sum', 'choice_not_maximal', 'confidence_invalid']);
const unavailableError = () => new Error('An unavailable analysis decision could not be verified. Please try again.');

/** Offsets are UTF-16 code units, so native slice preserves the original source. */
export function evidenceParts(passage, segment, evidence = []) {
  const intervals = evidence
    .filter(span => Number.isInteger(span.start) && Number.isInteger(span.end)
      && span.start >= segment.start && span.end <= segment.end && span.start < span.end
      && passage.slice(span.start, span.end) === span.text)
    .map(span => ({ start: span.start, end: span.end }))
    .sort((a, b) => a.start - b.start);
  const merged = [];
  for (const span of intervals) {
    const last = merged.at(-1);
    if (last && span.start <= last.end) last.end = Math.max(last.end, span.end);
    else merged.push({ ...span });
  }
  const result = [];
  let cursor = segment.start;
  for (const span of merged) {
    if (span.start > cursor) result.push({ text: passage.slice(cursor, span.start), marked: false });
    result.push({ text: passage.slice(span.start, span.end), marked: true });
    cursor = span.end;
  }
  if (cursor < segment.end) result.push({ text: passage.slice(cursor, segment.end), marked: false });
  return result;
}

export function reviewCount(analysis) {
  return analysis.segments.filter(segment => segment.status !== 'clear').length;
}

export function reviewHeading(analysis) {
  if (reviewCount(analysis) === 0) return 'A little room to think';
  const supported = analysis.segments.some(segment => segment.flags.some(flag => flag.certainty === 'supported'));
  return supported ? 'A few connections need more room' : 'Some points need your judgment.';
}

export function validateAnalysis(result, passage) {
  if (!result || result.passage !== passage || !Array.isArray(result.segments) || !result.segments.length
    || !Array.isArray(result.sentences) || !result.sentences.length
    || !Array.isArray(result.concepts) || !Array.isArray(result.warnings) || !result.meta || !result.profile || !result.usage) {
    throw new Error('The analysis was incomplete. Please try again.');
  }
  const validSpan = span => Number.isInteger(span.start) && Number.isInteger(span.end)
    && span.start >= 0 && span.end > span.start && span.end <= passage.length
    && (span.text === undefined || passage.slice(span.start, span.end) === span.text);
  if (Object.hasOwn(result.profile, 'reading_grade') && (!Number.isInteger(result.profile.reading_grade)
    || result.profile.reading_grade < 1 || result.profile.reading_grade > 12)) {
    throw new Error('The reading grade could not be verified. Please try again.');
  }
  const conceptIds = new Set(result.concepts.map(concept => concept.id));
  // Prompt families are dated; every family after 2026-09-17 keeps its envelope requirements.
  const promptRevision=/^passage-(\d{4}-\d{2}-\d{2})\.(\d+)$/.exec(result.meta.prompt_version || '');
  const promptAtLeast=(date,revision)=>Boolean(promptRevision)
    && (promptRevision[1]>date || (promptRevision[1]===date && Number(promptRevision[2])>=revision));
  const relationalRequired=promptAtLeast('2026-09-17',11);
  const relationalConfirmationRequired=promptAtLeast('2026-09-17',13);
  const segmentIds = new Set(result.segments.map(segment => segment.id));
  const sentenceIds = new Set(result.sentences.map(sentence => sentence.id));
  if (conceptIds.size !== result.concepts.length || segmentIds.size !== result.segments.length || sentenceIds.size !== result.sentences.length) {
    throw new Error('The source references were not unique. Please try again.');
  }
  const membership = new Map();
  let unavailableCount = 0;
  for (const sentence of result.sentences) {
    if (typeof sentence.text !== 'string' || !validSpan(sentence) || !Array.isArray(sentence.segment_ids) || !sentence.segment_ids.length) {
      throw new Error('The sentences could not be verified against your original text. Please try again.');
    }
    for (const id of sentence.segment_ids) {
      const segment = result.segments.find(item => item.id === id);
      if (!segment || membership.has(id) || segment.sentence_id !== sentence.id || segment.start < sentence.start || segment.end > sentence.end) {
        throw new Error('The sentence connections could not be verified. Please try again.');
      }
      membership.set(id, sentence.id);
    }
  }
  for (const segment of result.segments) {
    if (typeof segment.text !== 'string' || !validSpan(segment) || !membership.has(segment.id) || !['clear', 'review', 'attention'].includes(segment.status)
      || !Array.isArray(segment.flags) || !Array.isArray(segment.dependencies)
      || !Array.isArray(segment.concept_ids) || !Array.isArray(segment.suggested_unit_ids)
      || segment.suggested_unit_ids.some(id => !conceptIds.has(id)) || segment.concept_ids.some(id => !conceptIds.has(id))) {
      throw new Error('The analysis could not be linked to your original text. Please try again.');
    }
    for (const answer of Object.values(segment.judgments || {})) {
      if (answer?.type !== 'unavailable') continue;
      // These are explicit missing decisions, never model choices or probabilities.
      if (Object.keys(answer).length !== 5 || answer.choice !== 'unknown' || answer.confidence !== 0
        || !answer.probabilities || typeof answer.probabilities !== 'object' || Array.isArray(answer.probabilities)
        || Object.keys(answer.probabilities).length || !UNAVAILABLE_REASONS.has(answer.reason)) throw unavailableError();
      unavailableCount += 1;
    }
    validateActiveGroups(segment, result.concepts);
    validateSemanticConnections(segment, result.concepts);
    if (relationalRequired && !Object.hasOwn(segment,'relational_memory')) {
      throw new Error('The connection load assessment was incomplete. Please try again.');
    }
    if (relationalConfirmationRequired && segment.relational_memory?.confirmation_required!==true) {
      throw new Error('The connection load confirmation was incomplete. Please try again.');
    }
    validateRelationalMemory(segment, result.concepts);
    for (const flag of segment.flags) {
      if (!Array.isArray(flag.evidence) || flag.evidence.some(span => typeof span.text !== 'string' || !validSpan(span))) {
        throw new Error('Some evidence could not be verified against your text. Please try again.');
      }
    }
  }
  if (result.concepts.some(concept => !validSpan(concept) || typeof concept.label !== 'string'
    || passage.slice(concept.start, concept.end) !== concept.label || !segmentIds.has(concept.segment_id))) {
    throw new Error('Some source concepts could not be verified. Please try again.');
  }
  if (Object.hasOwn(result.meta, 'unavailable_decision_count')
    && (!Number.isInteger(result.meta.unavailable_decision_count) || result.meta.unavailable_decision_count < 0
      || result.meta.unavailable_decision_count !== unavailableCount)) throw unavailableError();
  return result;
}
