import test from 'node:test';
import assert from 'node:assert/strict';
import { connectionPath, layoutConnections, mostConnectedGroup, passageConnections, sourceSlices } from '../src/lib/connection-layout.js';

test('passage connections list every accepted line once with endpoints from the first step carrying it', () => {
  const s1 = {id:'c1',start:0,end:3}, s2 = {id:'c2',start:4,end:7}, s3 = {id:'c3',start:8,end:10};
  const trace = {steps:[
    {id:'s0', groups:[{id:'g1',sources:[s1]},{id:'g2',sources:[s2]}], connections:[{fromId:'c1',toId:'c2',judgmentKey:'connection_c1_c2',relation:'predicate_argument',groupId:'g2',groupIds:['g1','g2']}]},
    {id:'s1', groups:[{id:'g3',sources:[s1,s2]},{id:'g4',sources:[s3]}], connections:[
      {fromId:'c1',toId:'c2',judgmentKey:'connection_c1_c2',relation:'predicate_argument',groupId:'g3',groupIds:['g3']},
      {fromId:'c2',toId:'c3',judgmentKey:'connection_c2_c3',relation:'same_referent',groupId:'g4',groupIds:['g3','g4']},
      {fromId:'c9',toId:'c3',judgmentKey:'connection_c9_c3',relation:'same_referent',groupId:'g4',groupIds:['g4']},
    ]},
  ]};
  const edges = passageConnections(trace);
  assert.deepEqual(edges.map(edge => [edge.judgmentKey, edge.stepId, edge.from.id, edge.to.id]), [
    ['connection_c1_c2','s0','c1','c2'],
    ['connection_c2_c3','s1','c2','c3'],
  ]);
  assert.deepEqual(passageConnections({steps:[]}), []);
  assert.deepEqual(passageConnections(null), []);
});

const rect = (left, top, right, bottom = top + 20) => ({left,top,right,bottom});

test('source range intersections use UTF-16 across display spans and exclude unrelated text', () => {
  // "🧠 red red": the second red starts at UTF-16 offset 7, not code-point 6.
  const spans = [{start:0,end:3}, {start:3,end:6}, {start:6,end:9}, {start:9,end:10}];
  assert.deepEqual(sourceSlices({start:7,end:10},spans), [{index:2,start:1,end:3},{index:3,start:0,end:1}]);
  assert.deepEqual(sourceSlices({start:3,end:6},spans), [{index:1,start:0,end:3}]);
  assert.deepEqual(sourceSlices({start:-1,end:4},spans), []);
});

test('selecting a step chooses the group with explicit links, stable on ties', () => {
  const step = {groups:[{id:'a'},{id:'b'},{id:'c'}], connections:[{groupId:'b'},{groupId:'c'},{groupId:'b'}]};
  assert.equal(mostConnectedGroup(step),'b');
  assert.equal(mostConnectedGroup({...step,connections:[]}), 'a');
  assert.equal(mostConnectedGroup({groups:[]}), null);
});

test('same-line paths anchor above exact word fragments and stay inside reserved top space', () => {
  const route=connectionPath([rect(20,24,55)],[rect(150,24,190)],250,2);
  assert.equal(route.sameLine,true);
  assert.deepEqual(route.from,{x:37.5,y:22});
  assert.deepEqual(route.to,{x:170,y:22});
  assert.match(route.d,/^M 37.5 22 C /);
  assert.doesNotMatch(route.d,/NaN|Infinity/);
});

test('wrapped phrases use the nearest exact fragment and route between lines in the gutter', () => {
  const route=connectionPath([rect(200,24,270),rect(20,66,70)],[rect(45,108,80)],300);
  assert.equal(route.sameLine,false);
  assert.deepEqual(route.from,{x:45,y:64});
  assert.deepEqual(route.to,{x:62.5,y:106});
  assert.match(route.d,/L 3 96/);
});

test('layout draws explicit edges only, preserves uncertainty and omits missing anchors', () => {
  const sources=new Map([['a',[rect(20,24,50)]],['b',[rect(90,24,130)]],['unused',[rect(160,24,200)]]]);
  const edges=[{fromId:'a',toId:'b',groupId:'g',certainty:'uncertain'},{fromId:'a',toId:'missing',groupId:'g',certainty:'supported'}];
  const paths=layoutConnections(edges,sources,240);
  assert.equal(paths.length,1);
  assert.equal(paths[0].certainty,'uncertain');
  assert.equal(paths[0].fromId,'a');
  assert.equal(paths[0].toId,'b');
  assert.deepEqual(layoutConnections([],sources,240),[]);
});

test('resizing changes gutter geometry and empty/invalid rectangles cannot produce paths', () => {
  const from=[rect(170,24,195)], to=[rect(160,68,200)];
  assert.notEqual(connectionPath(from,to,220).d,connectionPath(from,to,240).d);
  assert.equal(connectionPath([],to,220),null);
  assert.equal(connectionPath([rect(NaN,24,80)],to,220),null);
  assert.equal(connectionPath(from,to,0),null);
});

test('paths anchored above the same text line take distinct lanes and keep their source words', () => {
  const sources = new Map([
    ['a', [rect(20, 100, 50)]], ['b', [rect(80, 100, 110)]],
    ['c', [rect(140, 100, 170)]], ['d', [rect(30, 160, 60)]],
  ]);
  const edges = [
    {fromId: 'a', toId: 'b', groupId: 'g', relation: 'predicate_argument', from: {id: 'a', text: 'water'}, to: {id: 'b', text: 'crosses'}},
    {fromId: 'c', toId: 'd', groupId: 'g', relation: 'same_referent', from: {id: 'c', text: 'the side'}, to: {id: 'd', text: 'that side'}},
    {fromId: 'a', toId: 'c', groupId: 'g', relation: 'condition', from: {id: 'a', text: 'water'}, to: {id: 'c', text: 'the side'}},
  ];
  const paths = layoutConnections(edges, sources, 300);
  assert.deepEqual(paths.map(path => path.lane), [0, 1, 2]);
  assert.equal(paths[0].fromSource.text, 'water');
  assert.equal(paths[1].toSource.text, 'that side');
  assert.notEqual(paths[0].d, paths[2].d);
});
