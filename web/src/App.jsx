import { useEffect, useState } from 'react';
import Editor from './components/Editor.jsx';
import AnalysisPanel from './components/AnalysisPanel.jsx';
import HowItWorks from './components/HowItWorks.jsx';
import { initialForm, samples, applySample, updateFormValue } from './lib/samples.js';
import { needsNewAnalysis } from './lib/profile.js';
import { createScenario, setFamiliarity as updateFamiliarity } from './lib/scenarios.js';
import { useAnalysis } from './lib/useAnalysis.js';

export default function App() {
  const [form, setForm] = useState({ ...initialForm, sampleId: initialForm.id });
  const [howOpen, setHowOpen] = useState(false);
  const [scenarios, setScenarios] = useState({});
  const [familiarity, setFamiliarity] = useState({});
  const analysis = useAnalysis();

  useEffect(() => {
    if (!analysis.result) {
      setScenarios({}); setFamiliarity({});
      return;
    }
    const { segments, concepts } = analysis.result;
    setScenarios(Object.fromEntries(segments.map(segment => [segment.id, createScenario(segment, concepts)])));
    setFamiliarity({});
  }, [analysis.result]);

  const updateField = (field, value) => {
    if (needsNewAnalysis(field)) analysis.invalidate();
    setForm(current => updateFormValue(current, field, value));
  };
  const loadSample = id => {
    const sample = samples.find(item => item.id === id);
    if (!sample) return;
    analysis.invalidate();
    setForm(current => applySample(current, id));
  };
  const changeFamiliarity = (id, value) => {
    setFamiliarity(current => ({ ...current, [id]: value }));
    setScenarios(current => Object.fromEntries(Object.entries(current).map(([key, scenario]) => [key, updateFamiliarity(scenario, id, value)])));
  };

  return <div className="app-shell">
    <main id="main" className="simple-main"><h1 className="sr-only">Passage</h1>
      <Editor form={form} updateField={updateField} loadSample={loadSample} onAnalyze={analysis.analyze} status={analysis.status} elapsed={analysis.elapsed} cancel={analysis.cancel} onHelp={() => setHowOpen(true)} />
      <AnalysisPanel key={analysis.result?.id || 'pending'} {...analysis} scenarios={scenarios} updateScenario={(id, next) => setScenarios(current => ({ ...current, [id]: next }))} capacity={form.capacity} familiarity={familiarity} setFamiliarity={changeFamiliarity} />
    </main>
    <HowItWorks open={howOpen} onClose={() => setHowOpen(false)} />
  </div>;
}
