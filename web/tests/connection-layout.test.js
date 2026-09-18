import test from 'node:test';
import assert from 'node:assert/strict';
import { connectionPath, layoutConnections, mostConnectedGroup, sourceSlices } from '../src/lib/connection-layout.js';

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
