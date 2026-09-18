import { useEffect, useId, useState } from 'react';
import { Check, Combine, Plus, RotateCcw, Split, X } from 'lucide-react';
import { addConcept, addCustomUnit, allConceptIds, allEvidenceConceptIds, availableSourceConcepts, confirmScenario, createScenario, mergeUnits, removeUnit, scenarioVerdict, splitUnit } from '../lib/scenarios.js';

function UnitRow({ unit, selected, onSelect, onRemove, onSplit }) {
  return <div className={`unit-row ${selected ? 'checked' : ''}`}>
    <label className="unit-selection"><input type="checkbox" checked={selected} onChange={onSelect} aria-label={`Select ${unit.label} for grouping`} /><span className="unit-label">{unit.label}<small>{unit.children ? 'Grouped · counts as 1' : unit.relational ? 'Connection' : unit.assumption ? 'Assumption' : unit.familiarity}</small></span></label>
    <div className="unit-actions">
      {unit.children && <button type="button" className="text-button compact" onClick={onSplit} aria-label={`Split ${unit.label}`}><Split size={15} />Split</button>}
      <button type="button" className="icon-button remove-unit" onClick={onRemove} aria-label={`Remove ${unit.label} from scenario`}><X size={16} /></button>
    </div>
    {unit.children && <p className="group-children">{unit.children.map(child => child.label).join(' + ')}</p>}
  </div>;
}

export default function ScenarioPanel({ analysis, selectedId, onSelect, scenarios, updateScenario, capacity, familiarity, setFamiliarity, embedded = false, allowedSegmentIds }) {
  const controlId = useId();
  const eligibleSegments = allowedSegmentIds ? analysis.segments.filter(item => allowedSegmentIds.includes(item.id)) : analysis.segments;
  const segment = eligibleSegments.find(item => item.id === selectedId) || eligibleSegments[0];
  const scenario = scenarios[segment.id];
  const [selected, setSelected] = useState([]);
  const [groupLabel, setGroupLabel] = useState('');
  const [customLabel, setCustomLabel] = useState('');
  const [availableId, setAvailableId] = useState('');
  useEffect(() => { setSelected([]); setGroupLabel(''); setCustomLabel(''); setAvailableId(''); }, [segment.id]);
  if (!scenario) return null;
  const included = new Set(allConceptIds(scenario.units));
  const available = availableSourceConcepts(scenario, analysis.concepts, segment.end);
  const relevantIds = new Set([...segment.concept_ids, ...included, ...allEvidenceConceptIds(scenario.units), ...segment.dependencies.map(item => item.concept_id)]);
  const sourceConcepts = analysis.concepts.filter(concept => relevantIds.has(concept.id));
  const verdict = scenarioVerdict(scenario, capacity);
  const change = next => { updateScenario(segment.id, next); setSelected(ids => ids.filter(id => next.units.some(unit => unit.id === id))); };
  const conceptsWithEdits = analysis.concepts.map(concept => ({ ...concept, familiarity: familiarity[concept.id] || concept.familiarity }));
  return <div className="scenario-panel">
    {!embedded && <div className="result-heading"><h2>Grouping</h2></div>}
    {eligibleSegments.length > 1 && <><div className="scenario-segment-picker"><label htmlFor={`${controlId}-segment`}>Sentence part</label><select id={`${controlId}-segment`} value={segment.id} onChange={event => onSelect(event.target.value)}>{eligibleSegments.map((item, index) => <option key={item.id} value={item.id}>Part {index + 1} · {item.text.length > 64 ? `${item.text.slice(0, 64)}…` : item.text}</option>)}</select></div><blockquote className="scenario-source">{segment.text}</blockquote></>}
    <div className="scenario-members-heading"><h3>Active groups</h3><span>{scenario.units.length} selected{!scenario.confirmed && ' · draft'}</span></div>
    <p className="section-description">Select rows to group.</p>
    <div className="unit-list">{scenario.units.map(unit => <UnitRow key={unit.id} unit={unit} selected={selected.includes(unit.id)}
      onSelect={() => setSelected(ids => ids.includes(unit.id) ? ids.filter(id => id !== unit.id) : [...ids, unit.id])}
      onRemove={() => change(removeUnit(scenario, unit.id))}
      onSplit={() => change(splitUnit(scenario, unit.id))} />)}
      {!scenario.units.length && <p className="quiet-state">No elements.</p>}
    </div>
    {selected.length >= 2 && <form className="group-form inline-form" onSubmit={event => { event.preventDefault(); if (groupLabel.trim()) { change(mergeUnits(scenario, selected, groupLabel, `group-${crypto.randomUUID()}`)); setGroupLabel(''); setSelected([]); } }}>
      <label className="sr-only" htmlFor={`${controlId}-group`}>Name for the grouped ideas</label><input id={`${controlId}-group`} value={groupLabel} onChange={event => setGroupLabel(event.target.value)} maxLength={120} placeholder="Name this group" required /><button type="submit" className="secondary-button" disabled={!groupLabel.trim()}><Combine size={15} />Group {selected.length}</button>
    </form>}
    <div className="scenario-additions">
      <div className="inline-form"><label className="sr-only" htmlFor={`${controlId}-add`}>Source concept to add</label><select id={`${controlId}-add`} value={availableId} onChange={event => setAvailableId(event.target.value)}><option value="">Add from text…</option>{available.map(concept => <option value={concept.id} key={concept.id}>{concept.label} · part {analysis.segments.findIndex(item => item.id === concept.segment_id) + 1}</option>)}</select><button type="button" className="secondary-button" disabled={!availableId} onClick={() => { change(addConcept(scenario, conceptsWithEdits.find(concept => concept.id === availableId))); setAvailableId(''); }}><Plus size={16} />Add</button></div>
      <form className="inline-form" onSubmit={event => { event.preventDefault(); if (customLabel.trim()) { change(addCustomUnit(scenario, customLabel, `custom-${crypto.randomUUID()}`)); setCustomLabel(''); } }}><label className="sr-only" htmlFor={`${controlId}-custom`}>Your own assumed element</label><input id={`${controlId}-custom`} value={customLabel} onChange={event => setCustomLabel(event.target.value)} maxLength={160} placeholder="Custom element…" /><button type="submit" className="secondary-button" disabled={!customLabel.trim()}><Plus size={16} />Add</button></form>
    </div>
    <div className="scenario-confirmation">
      {verdict ? <div className={`verdict ${verdict.crossed ? 'crossed' : 'within'}`} role="status"><div><Check size={17} /><strong>{verdict.label}</strong></div><p>{verdict.count} assumed {verdict.count === 1 ? 'element' : 'elements'} · {verdict.budget} {verdict.budget === 1 ? 'slot' : 'slots'}</p></div> : <button type="button" className="primary-button confirm-button" onClick={() => change(confirmScenario(scenario))}><Check size={17} />Confirm grouping</button>}
      <button type="button" className="text-button compact reset-scenario" onClick={() => { change(createScenario(segment, conceptsWithEdits)); setSelected([]); }}><RotateCcw size={14} />Reset</button>
    </div>
    <details className="concept-review">
      <summary>Familiarity <span>{sourceConcepts.length}</span></summary>
      <p className="section-description">Scenario assumptions. Update Context and recheck for a new analysis.</p>
      <div className="concept-table">{sourceConcepts.map(concept => <div className="concept-row" key={concept.id}><div><strong>{concept.label}</strong><small title={`Source characters ${concept.start + 1}–${concept.end}`}>Part {analysis.segments.findIndex(item => item.id === concept.segment_id) + 1}{sourceConcepts.some(other => other.id !== concept.id && other.segment_id === concept.segment_id && other.label === concept.label) && ` · ${concept.start + 1}–${concept.end}`}</small></div><select value={familiarity[concept.id] || concept.familiarity} aria-label={`Assumed familiarity with ${concept.label}, source characters ${concept.start + 1}–${concept.end}`} onChange={event => setFamiliarity(concept.id, event.target.value)}><option value="known">Known</option><option value="new">New</option><option value="unknown">Unknown</option></select></div>)}</div>
    </details>
  </div>;
}
