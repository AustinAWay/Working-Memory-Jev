import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { validateAnalysis } from '../src/lib/evidence.js';
import { createScenario, scenarioCount, mergeUnits, splitUnit, removeUnit, confirmScenario } from '../src/lib/scenarios.js';
import { buildOverview } from '../src/lib/overview.js';
import { buildMemoryTrace, loadTone } from '../src/lib/memory-trace.js';
import { buildExport, readableReport } from '../src/lib/export.js';

// Actual Jev response that previously rendered every score as unavailable.
const fixture=()=>JSON.parse(readFileSync(new URL('./fixtures/provisional-osmosis.json',import.meta.url),'utf8'));
const scenariosFor=analysis=>Object.fromEntries(analysis.segments.map(segment=>[segment.id,createScenario(segment,analysis.concepts)]));

test('actual osmosis response shows primary Jev groups plus accepted extras as provisional scores',()=>{
  const analysis=fixture();validateAnalysis(analysis,analysis.passage);
  const scenarios=scenariosFor(analysis),overview=buildOverview(analysis,scenarios,3),trace=buildMemoryTrace(analysis,scenarios,3);
  // s2 lists relunit_r_s2_c3 (separate at .37, confidence .22): visible for review, below the support gate, not counted.
  assert.deepEqual(analysis.segments[1].relational_memory.units.map(unit=>unit.id),['relunit_r_s2_c3']);
  assert.deepEqual(analysis.segments.map(segment=>scenarioCount(scenarios[segment.id],segment)),[2,2,3,1,3,1,1,1]);
  assert(Object.values(scenarios).every(scenario=>scenario.assessable===true && scenario.relationalAssessable===false));
  assert.equal(overview.estimates.average.value,1.75);
  assert.equal(overview.estimates.peak.value,3);
  assert.equal(overview.estimates.average.confidence.level,'low');
  assert.equal(overview.estimates.peak.confidence.level,'low');
  assert.equal(overview.estimates.provisional,true);
  assert.equal(overview.estimates.average.provisional,true);
  assert.equal(overview.estimates.peak.provisional,true);
  assert.equal(overview.estimates.relationalComplete,false);
  assert.equal(overview.estimates.peak.partial,false);
  assert.equal(overview.estimates.method.version,'relational-provisional-counts-v2');
  assert.equal(overview.status,'review');
  assert(trace.steps.every(step=>step.provisional && step.count!==null));
  assert.deepEqual(trace.steps.map(step=>step.count),[2,2,3,1,3,1,1,1]);
  assert.equal(trace.parts.map(part=>part.text).join(''),analysis.passage);
  for(const step of trace.steps)for(const edge of step.connections){
    const segment=analysis.segments.find(segment=>segment.id===step.id);
    assert(segment.semantic_connections.connections.some(source=>source.judgment_key===edge.judgmentKey && source.verification_key===edge.verificationKey));
    for(const id of [edge.fromId,edge.toId])assert(step.groups.some(group=>group.sources.some(source=>source.id===id && source.text===analysis.passage.slice(source.start,source.end))));
  }
  assert(trace.steps.some(step=>step.connections.length>0));
  const exported=buildExport(analysis,scenarios,3,{});
  assert.deepEqual(exported.overview.estimates,overview.estimates);
  assert.match(readableReport(exported),/Provisional Jev estimates/);
  assert.match(readableReport(exported),/unresolved connections may change/i);
  assert.match(readableReport(exported),/not a lower bound/i);
});

test('provisional counts still follow merge, split, removal and explicit educator review',()=>{
  const analysis=fixture(),scenarios=scenariosFor(analysis),segment=analysis.segments[1],original=scenarios[segment.id];
  assert(!original.units.some(unit=>unit.relational),'The saved weak relationship is listed for review, not counted.');
  assert.equal(original.units.length,2);
  const removed=removeUnit(original,original.units[0].id);
  let overview=buildOverview(analysis,{...scenarios,[segment.id]:removed},3);
  assert.equal(overview.estimates.average.value,1.625);
  const merged=mergeUnits(original,original.units.map(unit=>unit.id),'One reviewed operation','reviewed-operation');
  overview=buildOverview(analysis,{...scenarios,[segment.id]:merged},3);
  assert.equal(overview.estimates.average.value,1.625);
  assert.deepEqual(splitUnit(merged,'reviewed-operation').units,original.units);
  const reviewed=Object.fromEntries(Object.entries(scenarios).map(([id,scenario])=>[id,confirmScenario(scenario)]));
  overview=buildOverview(analysis,reviewed,3);
  assert.equal(overview.estimates.provisional,true);
  assert.equal(overview.estimates.average.confidence.level,'low');
  assert.equal(overview.status,'review');
});

test('an unavailable primary grouping still withholds the complete average and never becomes zero',()=>{
  const analysis=fixture(),scenarios=scenariosFor(analysis);
  assert.equal(analysis.segments[1].relational_memory.units.length,1);
  assert(!scenarios.s2.units.some(unit=>unit.relational));
  scenarios.s2={...scenarios.s2,assessable:false};
  const overview=buildOverview(analysis,scenarios,3),trace=buildMemoryTrace(analysis,scenarios,3);
  assert.equal(trace.steps[1].count,null);
  assert.equal(trace.steps[1].provisional,false);
  assert.equal(loadTone(trace.steps[1].count,3),'unknown');
  assert.equal(overview.estimates.average.value,null);
  assert.equal(overview.estimates.average.provisional,false);
  assert.equal(overview.estimates.peak.value,3);
  assert.equal(overview.estimates.peak.partial,true);
  assert.equal(overview.status,'review');
});

test('provisional scoring does not accept an invalid relational envelope or invent a missing scenario',()=>{
  const analysis=fixture(),scenarios=scenariosFor(analysis);
  assert.equal(scenarioCount(undefined,analysis.segments[0]),null);
  scenarios.s1={...scenarios.s1,units:[]};
  assert.equal(scenarioCount(scenarios.s1,analysis.segments[0]),null);
  analysis.segments[1].relational_memory.units.push({...analysis.segments[1].relational_memory.units[0]});
  assert.throws(()=>validateAnalysis(analysis,analysis.passage),/connection load/i);
  assert.equal(buildOverview(analysis,scenarios,3).estimates.average.value,null);
});
