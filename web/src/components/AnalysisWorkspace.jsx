import { useState } from 'react';
import { createScenario, setFamiliarity } from '../lib/scenarios.js';
import AnalysisPanel from './AnalysisPanel.jsx';

/** One mounted workspace owns the educator assumptions for one analysis. */
export default function AnalysisWorkspace({ result, capacity }) {
  const [review, setReview] = useState(() => ({
    scenarios: Object.fromEntries(result.segments.map(segment =>
      [segment.id, createScenario(segment, result.concepts)])),
    familiarity: {},
  }));

  const updateScenario = (id, next) => setReview(current => ({
    ...current, scenarios: { ...current.scenarios, [id]: next },
  }));
  const changeFamiliarity = (id, value) => setReview(current => ({
    familiarity: { ...current.familiarity, [id]: value },
    scenarios: Object.fromEntries(Object.entries(current.scenarios).map(([key, scenario]) =>
      [key, setFamiliarity(scenario, id, value)])),
  }));

  return <AnalysisPanel result={result} capacity={capacity} scenarios={review.scenarios}
    updateScenario={updateScenario} familiarity={review.familiarity} setFamiliarity={changeFamiliarity} />;
}
