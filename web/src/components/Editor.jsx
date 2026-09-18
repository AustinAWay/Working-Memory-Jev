import { ChevronDown, CircleHelp } from 'lucide-react';
import { samples } from '../lib/samples.js';

export default function Editor({ form, updateField, loadSample, onAnalyze, status, elapsed, cancel, onHelp }) {
  const count = form.passage.length;
  const overLimit = count > 6000;
  const busy = status === 'loading';
  const validBudget = Number.isInteger(form.capacity) && form.capacity >= 1 && form.capacity <= 5;
  const validGrade = Number.isInteger(form.reading_grade) && form.reading_grade >= 1 && form.reading_grade <= 12;
  return <form className="source-editor" onSubmit={event => { event.preventDefault(); if (!busy && !overLimit && validBudget && validGrade && form.passage.trim()) onAnalyze(form); }}>
    <label htmlFor="passage" className="sr-only">Your text</label>
    <textarea id="passage" className={`passage-input ${overLimit ? 'invalid' : ''}`} value={form.passage} onChange={event => updateField('passage', event.target.value)} placeholder="Paste text…" aria-describedby="source-limit" aria-invalid={overLimit} spellCheck="false" />
    <p id="source-limit" className={overLimit ? 'source-limit-error' : 'sr-only'} role={overLimit ? 'alert' : undefined}>{overLimit ? `${count.toLocaleString()}/6,000 characters. Shorten the text.` : 'Maximum 6,000 characters.'}</p>
    <div className="check-controls">
      <div className="slot-choice"><span id="slot-label">Slots</span><div className="slot-buttons" role="group" aria-label="Memory slots">{[1, 2, 3, 4, 5].map(value => <button type="button" key={value} aria-pressed={form.capacity === value} aria-label={`${value} memory ${value === 1 ? 'slot' : 'slots'}`} onClick={() => updateField('capacity', value)}>{value}</button>)}</div></div>
      {busy ? <button key="cancel" type="button" className="secondary-button check-button" onClick={event => { event.preventDefault(); cancel(); }} aria-label="Cancel analysis">Cancel <span className="elapsed" aria-hidden="true">{elapsed}s</span></button> : <button key="check" type="submit" className="primary-button check-button" disabled={!form.passage.trim() || overLimit || !validBudget || !validGrade}>Check</button>}
    </div>
    {busy && <span className="sr-only" role="status">Checking passage…</span>}
    <details className="learner-context">
      <summary>Context<span className="context-set">· Grade {form.reading_grade}</span><ChevronDown size={13} aria-hidden="true" /></summary>
      <div className="context-fields">
        <div className="field"><label htmlFor="learning-goal">Goal</label><input id="learning-goal" aria-label="Learning goal" value={form.goal} onChange={event => updateField('goal', event.target.value)} maxLength={1000} placeholder="What should they learn?" /></div>
        <div className="field"><label htmlFor="known-concepts">Familiar with</label><input id="known-concepts" aria-label="Already familiar with" value={form.known_concepts} onChange={event => updateField('known_concepts', event.target.value)} maxLength={1500} placeholder="What do they know?" /></div>
        <div className="field presentation-field"><label htmlFor="reading-grade">Reading grade</label><select id="reading-grade" value={form.reading_grade} onChange={event => updateField('reading_grade', Number(event.target.value))}>{Array.from({ length: 12 }, (_, index) => index + 1).map(grade => <option value={grade} key={grade}>Grade {grade}</option>)}</select></div>
        <div className="field presentation-field"><label htmlFor="presentation">Format</label><select id="presentation" aria-label="Presentation" value={form.presentation} onChange={event => updateField('presentation', event.target.value)}><option value="visible">Visible text</option><option value="spoken">Spoken aloud</option></select></div>
        <div className="context-extras"><select aria-label="Choose an example" className="example-select" value="" onChange={event => loadSample(event.target.value)}><option value="" disabled>Example</option>{samples.map(sample => <option key={sample.id} value={sample.id}>{sample.name}</option>)}</select><button type="button" className="icon-button" onClick={onHelp} aria-label="About Passage" title="About Passage"><CircleHelp size={18} /></button></div>
      </div>
    </details>
  </form>;
}
