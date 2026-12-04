import { validateAnalysis } from './evidence.js';
import { buildAnalysisPayload } from './profile.js';

const failedMessage = 'The analysis could not be completed. Please try again.';

/** The HTTP adapter returns verified analysis data; the hook owns request lifetime. */
export async function requestAnalysis(form, { signal, fetchImpl = globalThis.fetch } = {}) {
  const payload = buildAnalysisPayload(form);
  let response;
  try {
    response = await fetchImpl('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal,
    });
  } catch (failure) {
    if (failure instanceof TypeError) {
      throw new Error('The local service could not be reached. Check that Passage is running, then try again.');
    }
    throw failure;
  }
  let body;
  try { body = await response.json(); }
  catch (failure) {
    if (signal?.aborted) throw failure;
    throw new Error('The local service returned an unreadable response. Please try again.');
  }
  if (!response.ok) {
    const message = body?.error?.message;
    throw new Error(typeof message === 'string' && message ? message : failedMessage);
  }
  return validateAnalysis(body, form.passage);
}
