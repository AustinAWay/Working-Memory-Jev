import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { requestAnalysis } from '../src/lib/analysis-request.js';

const result = JSON.parse(readFileSync(new URL('./fixtures/provisional-osmosis.json', import.meta.url)));
const form = { ...result.profile, passage: result.passage, capacity: 4 };
const response = (body, ok = true) => ({ ok, json: async () => body });

test('analysis request sends only the profile contract and validates the exact source', async () => {
  const controller = new AbortController();
  const actual = await requestAnalysis(form, { signal: controller.signal, fetchImpl: async (url, options) => {
    assert.equal(url, '/api/analyze');
    assert.equal(options.method, 'POST');
    assert.deepEqual(options.headers, { 'Content-Type': 'application/json' });
    assert.equal(options.signal, controller.signal);
    assert.deepEqual(JSON.parse(options.body), form);
    return response(result);
  } });
  assert.equal(actual, result);
});

test('invalid profile input is rejected before sending a request', async () => {
  await assert.rejects(requestAnalysis({ ...form, reading_grade: 13 }, {
    fetchImpl: () => assert.fail('Invalid input reached the transport'),
  }), /reading grade/);
});

test('unreadable response JSON uses the existing recovery message', async () => {
  await assert.rejects(requestAnalysis(form, { fetchImpl: async () => ({
    ok: true, json: async () => { throw new SyntaxError('malformed JSON'); },
  }) }), /unreadable response/);
});

test('an HTTP failure preserves its local error message', async () => {
  await assert.rejects(requestAnalysis(form, {
    fetchImpl: async () => response({ error: { message: 'Two analyses are already running.' } }, false),
  }), /Two analyses are already running/);
});

test('malformed HTTP error metadata uses the generic recovery message', async () => {
  await assert.rejects(requestAnalysis(form, {
    fetchImpl: async () => response({ error: { message: { unexpected: 'object' } } }, false),
  }), /The analysis could not be completed/);
});

test('only transport failures use the unreachable-service message', async () => {
  await assert.rejects(requestAnalysis(form, {
    fetchImpl: async () => { throw new TypeError('Failed to fetch'); },
  }), /could not be reached/);
  await assert.rejects(requestAnalysis(form, {
    fetchImpl: async () => response({ ...result, passage: 'stale text' }),
  }), /analysis was incomplete/);
});

test('request cancellation retains the original abort reason', async () => {
  const controller = new AbortController();
  controller.abort();
  await assert.rejects(requestAnalysis(form, { signal: controller.signal, fetchImpl: async (url, options) => {
    assert.equal(options.signal, controller.signal);
    throw controller.signal.reason;
  } }), error => error === controller.signal.reason);
});

test('cancellation while reading the response body remains cancellation', async () => {
  const controller = new AbortController();
  await assert.rejects(requestAnalysis(form, { signal: controller.signal, fetchImpl: async () => ({
    ok: true,
    json: async () => {
      controller.abort();
      throw controller.signal.reason;
    },
  }) }), error => error === controller.signal.reason);
});
