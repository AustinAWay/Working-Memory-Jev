import { useCallback, useEffect, useRef, useState } from 'react';
import { requestAnalysis } from './analysis-request.js';

export function useAnalysis() {
  const [result, setResult] = useState(null);
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState('');
  const [elapsed, setElapsed] = useState(0);
  const request = useRef({ generation: 0, controller: null });

  const invalidate = useCallback(() => {
    request.current.controller?.abort();
    request.current = { generation: request.current.generation + 1, controller: null };
    setResult(null);
    setStatus('idle');
    setError('');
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
    try {
      const validated = await requestAnalysis(form, { signal: controller.signal });
      if (generation !== request.current.generation || controller.signal.aborted) return;
      setResult(validated);
      setStatus('success');
    } catch (failure) {
      if (generation !== request.current.generation || controller.signal.aborted) return;
      setError(failure.message || 'The analysis could not be completed. Please try again.');
      setStatus('error');
    } finally {
      if (generation === request.current.generation) request.current.controller = null;
    }
  }, []);

  return { result, status, error, elapsed, analyze, invalidate, cancel };
}
