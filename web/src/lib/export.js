import { scenarioVerdict } from './scenarios.js';
import { buildOverview } from './overview.js';

export const displayNumber = (value, decimals) => typeof value === 'number' && Number.isFinite(value)
  ? decimals === undefined ? value.toLocaleString() : value.toFixed(decimals)
  : 'Unavailable';

export function buildExport(analysis, scenarios, capacity, familiarity) {
  return {
    exported_at: new Date().toISOString(),
    purpose: 'Experimental teaching aid; not a measurement of learner working-memory capacity.',
    analysis,
    overview: buildOverview(analysis, scenarios, capacity),
    educator_assumptions: {
      selected_budget: capacity,
      familiarity_overrides: familiarity,
      scenarios: Object.values(scenarios).map(scenario => ({ ...scenario, verdict: scenarioVerdict(scenario, capacity) })),
    },
  };
}

export function readableReport(data) {
  const { analysis, educator_assumptions: assumptions } = data;
  const { average, peak, method } = data.overview.estimates;
  const estimateLine = (label, estimate, decimals) => `${label}: ${estimate.value === null ? 'Unavailable' : `${displayNumber(estimate.value, decimals)} estimated slots`}; ${estimate.confidence.label}${estimate.confidence.level === 'unavailable' ? '' : ' confidence'}.`;
  const lines = [
    'PASSAGE — TEACHING REVIEW',
    data.purpose,
    '', 'SOURCE PASSAGE', analysis.passage,
    '', 'LEARNER PROFILE',
    `Reading grade: ${Number.isInteger(analysis.profile.reading_grade) ? analysis.profile.reading_grade : 'Not specified (legacy analysis)'}`,
    `Learning goal: ${analysis.profile.goal || 'Not specified'}`,
    `Already familiar with: ${analysis.profile.known_concepts || 'Not specified'}`,
    `Presentation: ${analysis.profile.presentation === 'spoken' ? 'Spoken aloud' : 'Visible to the learner'}`,
    '', 'WHOLE PASSAGE', data.overview.title, data.overview.description,
    data.overview.estimates.provisional ? 'Provisional Jev estimates' : 'Jev estimates',
    estimateLine('Average', average, 1),
    estimateLine(peak.partial ? 'Highest assessed' : 'Peak', peak),
    `Average confidence: ${average.confidence.reasons.join(' ')}`,
    `Peak confidence: ${peak.confidence.reasons.join(' ')}`,
    `Scoring method (${method.version}): ${method.average} ${method.peak}`,
    `Confidence method: ${method.confidence}`,
    'Suggested elements are a starting point, not measured memory load.',
    '', 'SENTENCE OVERVIEW',
    ...data.overview.sentences.map(sentence => `${sentence.index + 1}. ${sentence.text}\n   ${sentence.incomplete ? 'Highest assessed' : 'Largest'} ${sentence.confirmed ? 'reviewed' : 'suggested'} grouping: ${sentence.peak ?? 'unavailable'} assumed elements. ${sentence.needsReview ? 'Needs review.' : 'No flag.'}`),
    '', 'SOURCE-LINKED DETAIL',
  ];
  for (const segment of analysis.segments) {
    lines.push('', `${segment.index + 1}. ${segment.text}`, `Review status: ${segment.status}`);
    for (const flag of segment.flags) {
      lines.push(`- ${flag.label} (${flag.certainty})`, `  ${flag.detail}`,
        `  Source: ${flag.evidence.map(span => `“${span.text}” [${span.start}–${span.end}]`).join('; ')}`,
        `  Teaching action: ${flag.suggestion}`);
    }
    for (const dependency of segment.dependencies) {
      lines.push(`- Earlier connection: ${dependency.label} (${dependency.decision}; ${dependency.source_segment_id})`);
    }
    if (segment.memory) {
      lines.push(`Active-group model: ${segment.memory.version}; ${segment.memory.assessable ? 'assessable' : 'automatic count unavailable'}${segment.memory.uncertain ? '; tentative decisions' : ''}.`);
      for (const decision of segment.memory.decisions) {
        const source = analysis.concepts.find(concept => concept.id === decision.concept_id);
        const anchor = analysis.concepts.find(concept => concept.id === decision.anchor_id);
        lines.push(`- ${source?.label || decision.concept_id}: ${decision.role}${anchor ? ` with ${anchor.label}` : ''}${decision.certainty === 'uncertain' ? ' (tentative)' : ''}`);
      }
      lines.push(...segment.memory.notes);
    }
    if (segment.relational_memory) {
      const relational=segment.relational_memory;
      lines.push(`Connection-load model: ${relational.version}; ${relational.assessable ? 'accounting complete' : 'coverage unresolved; valid primary groups and accepted extra units remain a provisional estimate'}${relational.uncertain ? '; tentative decisions' : ''}.`);
      for (const decision of relational.decisions) {
        const proposal=relational.proposals.find(item=>item.id===decision.proposal_id);
        lines.push(`- Connection ${proposal?.label || decision.proposal_id}: ${decision.role}${decision.represented_by_group_id ? ` in group ${decision.represented_by_group_id}` : decision.represented_by_relation_id ? ` in connection ${decision.represented_by_relation_id}` : ''}${decision.certainty==='uncertain' ? ' (tentative)' : ''}`);
        if (proposal) lines.push(`  Evidence: ${proposal.evidence_concept_ids.map(id=>{const source=analysis.concepts.find(item=>item.id===id);return source?`“${source.label}” [${source.start}–${source.end}]`:id;}).join('; ')}`,`  Proposal: ${proposal.id}; verified links: ${proposal.connection_keys.join(', ') || 'none'}`);
      }
      lines.push(...relational.notes);
    }
    const scenario = assumptions.scenarios.find(item => item.segmentId === segment.id);
    if (scenario) {
      lines.push(`Scenario: ${scenario.confirmed ? 'Confirmed by educator' : 'Draft — not a budget verdict'}`);
      const describe = (units, indent = '  ') => {
        for (const unit of units) {
          lines.push(`${indent}- ${unit.label}${unit.children ? ' [group; replaces children]' : unit.relational ? ' [Connection]' : unit.assumption ? ' [educator assumption]' : ` [${unit.familiarity}]`}`);
          if (unit.relational) lines.push(`${indent}  Evidence IDs: ${unit.evidenceConceptIds.join(', ')}; proposals: ${unit.proposalIds.join(', ')}; verified links: ${unit.connectionKeys.join(', ') || 'none'}`);
          if (unit.children) describe(unit.children, `${indent}  `);
        }
      };
      describe(scenario.units);
      if (scenario.verdict) lines.push(`${scenario.verdict.label}: ${scenario.verdict.count} assumed elements; selected budget ${scenario.verdict.budget}.`);
    }
  }
  lines.push('', 'LIMITATIONS', 'No educator or learner validation has been completed. Source candidates and groupings are assumptions, not measured cognitive chunks.', ...analysis.warnings,
    '', `Model: ${analysis.meta.model}`, `Prompt: ${analysis.meta.prompt_version}`, `Parser: ${analysis.meta.parser}`,
    `Requests: ${displayNumber(analysis.usage.request_count)}; input tokens: ${displayNumber(analysis.usage.input_tokens)}; output tokens: ${displayNumber(analysis.usage.output_tokens)}`,
    `Estimated API cost (USD): ${displayNumber(analysis.usage.estimated_cost_usd, 6)}; elapsed (seconds): ${displayNumber(analysis.usage.seconds, 1)}`);
  return lines.join('\n');
}

export function downloadFile(name, content, mime) {
  const url = URL.createObjectURL(new Blob([content], { type: mime }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
