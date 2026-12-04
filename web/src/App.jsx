import { useState } from 'react';
import Editor from './components/Editor.jsx';
import AnalysisPanel from './components/AnalysisPanel.jsx';
import AnalysisWorkspace from './components/AnalysisWorkspace.jsx';
import HowItWorks from './components/HowItWorks.jsx';
import { initialForm, samples, applySample, updateFormValue } from './lib/samples.js';
import { needsNewAnalysis } from './lib/profile.js';
import { useAnalysis } from './lib/useAnalysis.js';

export default function App() {
  const [form, setForm] = useState({ ...initialForm, sampleId: initialForm.id });
  const [howOpen, setHowOpen] = useState(false);
  const analysis = useAnalysis();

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

  return <div className="app-shell">
    <main id="main" className="simple-main"><h1 className="sr-only">Passage</h1>
      <Editor form={form} updateField={updateField} loadSample={loadSample} onAnalyze={analysis.analyze} status={analysis.status} elapsed={analysis.elapsed} cancel={analysis.cancel} onHelp={() => setHowOpen(true)} />
      {analysis.result
        ? <AnalysisWorkspace key={analysis.result.id} result={analysis.result} capacity={form.capacity} />
        : <AnalysisPanel {...analysis} capacity={form.capacity} />}
    </main>
    <HowItWorks open={howOpen} onClose={() => setHowOpen(false)} />
  </div>;
}
