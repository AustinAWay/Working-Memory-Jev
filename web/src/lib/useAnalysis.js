import { useCallback, useEffect, useRef, useState } from 'react';
import { reviewCount, validateAnalysis } from './evidence.js';
import { buildAnalysisPayload } from './profile.js';

export function useAnalysis() {
  const [result, setResult] = useState(null);
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState('');
  const [elapsed, setElapsed] = useState(0);
  const [comparison, setComparison] = useState(null);
  const request = useRef({ generation: 0, controller: null });
  const previous = useRef(null);

  const invalidate = useCallback(() => {
    request.current.controller?.abort();
    request.current = { generation: request.current.generation + 1, controller: null };
    setResult(null);
    setStatus('idle');
    setError('');
    setComparison(null);
  }, []);

  const cancel = useCallback(() => {
    request.current.controller?.abort();
    request.current = { generation: request.current.generation + 1, controller: null };
    setStatus('cancelled');
    setError('');
  }, []);

  useEffect(() => () => request.current.controller?.abort(), []);
  useEffect(() => {
    if (status !== 'loading') return;
    const started = Date.now();
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [status]);

  const analyze = useCallback(async (form) => {
    request.current.controller?.abort();
    const controller = new AbortController();
    const generation = request.current.generation + 1;
    request.current = { generation, controller };
    setStatus('loading');
    setResult(null);
    setError('');
    setElapsed(0);
    setComparison(null);
    try {
      const response = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildAnalysisPayload(form)),
        signal: controller.signal,
      });
      let body;
      try { body = await response.json(); }
      catch { throw new Error('The local service returned an unreadable response. Please try again.'); }
      if (!response.ok) throw new Error(body?.error?.message || 'The analysis could not be completed. Please try again.');
      const validated = validateAnalysis(body, form.passage);
      if (generation !== request.current.generation || controller.signal.aborted) return;
      const summary = { count: reviewCount(validated), segments: validated.segments.length };
      setComparison(previous.current);
      previous.current = summary;
      setResult(validated);
      setStatus('success');
    } catch (failure) {
      if (generation !== request.current.generation || controller.signal.aborted) return;
      setError(failure instanceof TypeError
        ? 'The local service could not be reached. Check that Passage is running, then try again.'
        : failure.message || 'The analysis could not be completed. Please try again.');
      setStatus('error');
    } finally {
      if (generation === request.current.generation) request.current.controller = null;
    }
  }, []);

  return { result, status, error, elapsed, comparison, analyze, invalidate, cancel };
}
