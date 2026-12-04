export const SUPPORT_GATE = Object.freeze({ confidence: .55, top: .60, margin: .15 });
const unavailableReasons = new Set(['answer_keys', 'answer_type', 'choice_invalid', 'probability_keys',
  'probability_value', 'probability_sum', 'choice_not_maximal', 'confidence_invalid']);

export const isRecord = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const isProbability = value => Number.isFinite(value) && value >= 0 && value <= 1;

export function isUnavailableDecision(answer) {
  return isRecord(answer) && answer.type === 'unavailable' && Object.keys(answer).length === 5
    && answer.choice === 'unknown' && answer.confidence === 0 && isRecord(answer.probabilities)
    && Object.keys(answer.probabilities).length === 0 && unavailableReasons.has(answer.reason);
}

function meetsSupportGate(answer, ranked) {
  return answer.confidence >= SUPPORT_GATE.confidence && answer.probabilities[answer.choice] >= SUPPORT_GATE.top
    && ranked[0] - (ranked[1] ?? 0) >= SUPPORT_GATE.margin;
}

// Older primary judgments do not declare their complete set of choices.
export function isSupportedChoice(answer) {
  if (answer?.type !== 'choice' || !isProbability(answer.confidence) || !isRecord(answer.probabilities)
    || !Object.hasOwn(answer.probabilities, answer.choice)) return false;
  const values = Object.values(answer.probabilities);
  if (!values.every(isProbability)) return false;
  const ranked = values.sort((a, b) => b - a);
  return answer.probabilities[answer.choice] === ranked[0] && meetsSupportGate(answer, ranked);
}

// Semantic and relational decisions carry an exact set of choices and a complete distribution.
export function validateChoiceSupport(answer, options, fail) {
  if (isUnavailableDecision(answer)) return false;
  if (answer?.type !== 'choice' || !options.has(answer.choice) || !isProbability(answer.confidence)
    || !isRecord(answer.probabilities)) fail();
  const keys = Object.keys(answer.probabilities);
  if (keys.length !== options.size || keys.some(key => !options.has(key))) fail();
  const values = Object.values(answer.probabilities);
  if (!values.every(isProbability)) fail();
  const wireRounded = values.every(value => Math.abs(value * 100 - Math.round(value * 100)) < 1e-8);
  const tolerance = wireRounded ? Math.min(.03, values.length * .005) + 1e-8 : 1e-4;
  if (Math.abs(values.reduce((sum, value) => sum + value, 0) - 1) > tolerance) fail();
  const ranked = values.sort((a, b) => b - a);
  if (answer.probabilities[answer.choice] + 1e-7 < ranked[0]) fail();
  return meetsSupportGate(answer, ranked);
}
