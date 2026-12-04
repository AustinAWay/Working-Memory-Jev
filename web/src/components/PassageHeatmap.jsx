import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, Minus, X } from 'lucide-react';
import { buildMemoryTrace, loadTone, sourceParts } from '../lib/memory-trace.js';
import { mostConnectedGroup, passageConnections } from '../lib/connection-layout.js';
import { RELATION_LABELS } from '../lib/semantic-connections.js';
import SourceConnections from './SourceConnections.jsx';
import '../heatmap.css';

const slotText = count => count === null ? 'Not assessed' : `${count} ${count === 1 ? 'slot' : 'slots'}`;

function SourceWords({ source }) {
  return <span className={`memory-source ${source.earlier ? 'from-earlier' : ''} ${source.added ? 'custom-source' : ''}`}>
    <span>{source.text}</span>
    {source.earlier && <small>earlier</small>}
    {source.added && <small>added</small>}
  </span>;
}

function SlotRow({ group, selected, onSelect, assessed }) {
  const customLabels = group.customLabels?.length ? group.customLabels : group.sources.length ? [] : [group.label];
  const membersLabel = `${group.relational ? 'Connection: ' : ''}${[...group.sources.map(source => source.text), ...customLabels.map(label => `${label} (added)`)].join('; ')}`;
  return <button type="button" className={`memory-slot ${selected ? 'selected' : ''} ${assessed ? '' : 'unassessed-slot'}`} aria-pressed={selected} onClick={onSelect} aria-label={`${assessed ? 'Slot' : 'Group'} ${group.number}: ${membersLabel}. ${selected ? 'Hide' : 'Highlight'} its words in the passage.`}>
    <span className="memory-slot-number" aria-hidden="true">{group.number}</span>
    <span className="memory-slot-rail">
      {group.relational && <small className="memory-connection-kind">Connection</small>}
      {group.sources.map(source => <SourceWords key={`${source.id}-${source.start}`} source={source} />)}
      {customLabels.map((label, index) => <SourceWords key={`custom-${index}`} source={{text: label, added: true}} />)}
    </span>
  </button>;
}

function ChangedGroups({ label, groups, muted }) {
  if (!groups.length) return null;
  return <div className={`memory-change ${muted ? 'untracked' : ''}`}><span className="memory-change-label">{label}</span><div>{groups.map(group => <span className="memory-changed-group" key={group.id}>{[...group.sources.map(source => source.text), ...(group.customLabels || []).map(text => `${text} (added)`)].join(' · ') || group.label}</span>)}</div></div>;
}

export default function PassageHeatmap({ analysis, scenarios, capacity, onInspectSentence }) {
  const trace = useMemo(() => buildMemoryTrace(analysis, scenarios, capacity), [analysis, scenarios, capacity]);
  const [selection, setSelection] = useState(null);
  const [selectedGroupId, setSelectedGroupId] = useState(null);
  const stepButtons = useRef(new Map());
  const restoreFocusId = useRef(null);
  const passageRef = useRef(null);
  const headingId = useId();
  const inspectorId = useId();
  const selectedStep = selection?.analysisId === analysis.id ? trace.steps.find(step => step.id === selection.stepId) : null;
  const selectedGroup = selectedStep?.groups.find(group => group.id === selectedGroupId);
  const stepsById = new Map(trace.steps.map(step => [step.id, step]));
  const sentencesById = new Map(trace.sentences.map(sentence => [sentence.id, sentence]));
  const selectedSentence = selectedStep ? sentencesById.get(selectedStep.sentenceId) : null;
  const selectStep = step => {
    setSelection(step ? { analysisId: analysis.id, stepId: step.id } : null);
    setSelectedGroupId(mostConnectedGroup(step));
  };
  const closeInspector = () => {
    restoreFocusId.current = selectedStep?.id || null;
    selectStep(null);
  };
  useEffect(() => {
    if (selection !== null || !restoreFocusId.current) return;
    stepButtons.current.get(restoreFocusId.current)?.focus();
    restoreFocusId.current = null;
  }, [selection]);
  const stepIndex = selectedStep ? trace.steps.findIndex(step => step.id === selectedStep.id) : -1;
  const groupSources = selectedStep?.groups || [];
  const selectedConnections = useMemo(() => {
    if (!selectedGroup) return [];
    const sources = new Map();
    for (const group of selectedStep.groups) {
      for (const source of group.sources) {
        if (!sources.has(source.id)) sources.set(source.id, source);
      }
    }
    return selectedStep.connections.flatMap(connection => {
      if (!connection.groupIds.includes(selectedGroup.id)) return [];
      const from = sources.get(connection.fromId);
      const to = sources.get(connection.toId);
      return from && to ? [{ ...connection, from, to }] : [];
    });
  }, [selectedStep, selectedGroup]);
  // Every accepted line is visible by default; selecting a slot narrows the
  // drawing to that slot's lines.
  const allConnections = useMemo(() => passageConnections(trace), [trace]);
  const visibleConnections = selectedGroup ? selectedConnections : allConnections;
  const connectionMode = selectedGroup ? 'focused' : 'all';

  return <section className="passage-heatmap" aria-labelledby={headingId}>
    <div className="heatmap-heading"><h3 id={headingId}>Estimated load <span>· select text to inspect</span></h3><span className="heatmap-key" aria-label="Pale means lower load; red means above the selected slot capacity; gray means not assessed"><span className="heatmap-key-word">Low</span><i className="heatmap-key-light" /><i className="heatmap-key-medium" /><i className="heatmap-key-high" /><i className="heatmap-key-over" /><span className="heatmap-key-word">Over {capacity}</span><i className="heatmap-key-unknown" /><span className="sr-only">Not assessed</span></span>
      {visibleConnections.length > 0 && <span className="connection-key" aria-label="Line colors by relation kind"><span className="key-participant"><i />Participant</span><span className="key-referent"><i />Same referent</span><span className="key-property"><i />Property</span><span className="key-condition"><i />Condition or cause</span></span>}</div>
    <div className={`heatmap-passage ${visibleConnections.length ? `with-connections connections-${connectionMode}` : ''}`} ref={passageRef} aria-label="Passage with estimated memory load">
      {trace.parts.map(part => {
        const step = stepsById.get(part.stepId);
        const sentence = sentencesById.get(part.sentenceId);
        const selected = selectedStep?.id === step?.id && Boolean(step);
        const words = sourceParts(analysis.passage, part.start, part.end, groupSources, selectedGroup?.id || null);
        const content = words.map((word, index) => <span key={`${word.start}-${index}`} className={`${word.groupIds.length ? 'heatmap-member' : ''} ${word.selected ? 'selected-member' : ''}`}>
          <span data-source-start={word.start} data-source-end={word.end}>{word.text}</span>{word.selected && <sup className="heatmap-word-number" aria-hidden="true">{selectedGroup.number}</sup>}
        </span>);
        return <span className="heatmap-part" key={`${part.start}-${part.end}`}>
          {step ? <span role="button" tabIndex={0} ref={node => { if (node) stepButtons.current.set(step.id, node); else stepButtons.current.delete(step.id); }} className={`heatmap-step heat-${loadTone(step.count, capacity)} ${selected ? 'current-step' : ''}`} onClick={() => selectStep(step)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); selectStep(step); } }} aria-pressed={selected} aria-controls={inspectorId} aria-label={`Sentence ${(sentence?.index ?? 0) + 1}, reading step ${step.index + 1}: ${slotText(step.count)}. ${part.text}`}>{content}</span> : <span>{content}</span>}
          {sentence && part.end === sentence.end && <sup className={`heatmap-sentence-peak heat-${loadTone(sentence.peak, capacity)}`} aria-label={`Sentence ${sentence.index + 1} ${sentence.incomplete ? 'highest assessed' : 'peak'}: ${slotText(sentence.peak)}`}>{sentence.peak === null ? '?' : sentence.peak}{sentence.incomplete && sentence.peak !== null ? '?' : ''}</sup>}
        </span>;
      })}
      {visibleConnections.length > 0 && <SourceConnections containerRef={passageRef} connections={visibleConnections} layoutKey={`${analysis.id}-${connectionMode}`} />}
    </div>

    {selectedStep && <div className="memory-inspector" id={inspectorId}>
      <div className="memory-inspector-heading">
        <div className="memory-position"><span>Sentence {(selectedSentence?.index ?? 0) + 1}</span><span className={`memory-current-count heat-${loadTone(selectedStep.count, capacity)}`} role="status">{slotText(selectedStep.count)}{selectedStep.count !== null && <small> / {capacity}</small>}</span></div>
        <div className="memory-navigation"><button type="button" className="memory-nav-button" aria-label="Previous reading step" disabled={stepIndex <= 0} onClick={() => selectStep(trace.steps[stepIndex - 1])}><ChevronLeft size={16} /></button><span aria-label={`Reading step ${stepIndex + 1} of ${trace.steps.length}`}>{stepIndex + 1} / {trace.steps.length}</span><button type="button" className="memory-nav-button" aria-label="Next reading step" disabled={stepIndex >= trace.steps.length - 1} onClick={() => selectStep(trace.steps[stepIndex + 1])}><ChevronRight size={16} /></button><button type="button" className="memory-nav-button close-memory-inspector" aria-label="Close word details" onClick={closeInspector}><X size={15} /></button></div>
      </div>
      {selectedStep.count === null && selectedStep.groups.length > 0 && <p className="memory-partial-label">Unassessed groups</p>}
      <div className="memory-slots" aria-label={selectedStep.count === null ? 'Partial grouping for review' : 'Active estimated slots'}>
        {selectedStep.groups.map(group => <SlotRow key={group.id} group={group} assessed={selectedStep.count !== null} selected={selectedGroup?.id === group.id} onSelect={() => setSelectedGroupId(current => current === group.id ? null : group.id)} />)}
        {selectedStep.groups.length === 0 && <p className="memory-empty">{selectedStep.count === null ? 'This step could not be assessed.' : 'No active groups identified.'}</p>}
      </div>
      {selectedConnections.length > 0 && <div className="memory-connections"><p>Connections</p><ul>{selectedConnections.map((connection, index) => <li key={`${connection.fromId}-${connection.toId}-${index}`}><SourceWords source={connection.from} /><Minus size={13} aria-hidden="true" /><SourceWords source={connection.to} /><span className="memory-relation-label">{RELATION_LABELS[connection.relation]}</span></li>)}</ul></div>}
      <ChangedGroups label="Released" groups={selectedStep.released} />
      <ChangedGroups label="Not reassessed" groups={selectedStep.untracked} muted />
      <div className="memory-inspector-footer"><p>Estimated at reading steps; words show group membership.</p>{onInspectSentence && <button type="button" className="text-button" onClick={() => onInspectSentence(selectedStep.sentenceId)}>Review grouping</button>}</div>
    </div>}
  </section>;
}
