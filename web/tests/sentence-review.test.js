import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { createServer } from 'vite';
import { buildOverview } from '../src/lib/overview.js';

test('a sentence with an unassessed clause labels its available count as highest assessed', async () => {
  const server = await createServer({ server: { middlewareMode: true }, appType: 'custom', optimizeDeps: { noDiscovery: true, include: [] } });
  try {
    const { default: SentenceReview } = await server.ssrLoadModule('/src/components/SentenceReview.jsx');
    const analysis = {
      passage: 'First clause; second clause.', concepts: [],
      segments: [
        { id: 's1', index: 0, text: 'First clause;', status: 'clear', concept_ids: [], suggested_unit_ids: [], flags: [], dependencies: [] },
        { id: 's2', index: 1, text: 'second clause.', status: 'review', concept_ids: [], suggested_unit_ids: [], flags: [], dependencies: [], memory: { assessable: false } },
      ],
      sentences: [{ id: 'sentence-1', index: 0, text: 'First clause; second clause.', segment_ids: ['s1', 's2'] }],
      meta: { coverage_limited: false },
    };
    const scenarios = {
      s1: { segmentId: 's1', units: [{ id: 'a', label: 'First idea' }, { id: 'b', label: 'Second idea' }], confirmed: false },
      s2: { segmentId: 's2', units: [], confirmed: false, assessable: false },
    };
    const render = () => {
      const sentence = buildOverview(analysis, scenarios, 4).sentences[0];
      const markup = renderToStaticMarkup(React.createElement(SentenceReview, {
        sentence, analysis, scenarios, capacity: 4, familiarity: {}, open: false,
        setOpen() {}, onSourceSentence() {}, updateScenario() {}, setFamiliarity() {},
      }));
      return markup.match(/<p class="sentence-budget-reason">(.*?)<\/p>/)?.[1] || '';
    };
    assert.match(render(), /highest assessed/);
    assert.doesNotMatch(render(), /at peak/);
    scenarios.s2.confirmed = true;
    assert.match(render(), /at peak/);
    assert.doesNotMatch(render(), /highest assessed/);
  } finally {
    await server.close();
  }
});
