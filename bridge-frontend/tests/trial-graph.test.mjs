import {test} from 'node:test';
import assert from 'node:assert/strict';
import {trialGraph,layoutGraph} from '../trial-graph.js';

function study() {
  const datasets = Object.fromEntries(['D','a/C','a/St','b/St','result']
    .map(key => [key,{fingerprint:key.split('/').pop()}]));
  const trials = [
    {id:'a',label:'Three',inputs:{D:'D'},outputs:{'a/C':'C','a/St':'St'},restored_inputs:{C:{D:'D'},St:{D:'D'}}},
    {id:'b',label:'Four',inputs:{D:'D'},outputs:{'b/St':'St'}},
    {id:'c',label:'Compare',inputs:{'a/St':'St','b/St':'St'},outputs:{result:'result'},
      parent_trials:{'a/St':'a'},restored_inputs:{result:{'a/St':'St'}}}
  ];
  return {datasets,trials};
}

test('a shared input forks, then results from two trials converge by key',()=>{
  const {nodes,edges,incomplete} = trialGraph(study());
  assert.equal(incomplete,false);
  assert.deepEqual(nodes.map(n=>[n.label,n.level]),[['D',0],['Three',1],['Four',1],['Compare',2]]);
  assert.deepEqual(edges.map(e=>[e.from.label,e.to.label,e.key,e.restored]),[
    ['D','Three','D',['C','St']],['D','Four','D',[]],
    ['Three','Compare','a/St',['result']],['Four','Compare','b/St',[]]
  ]);
  const {positions} = layoutGraph(nodes);
  for (const {from,to} of edges) assert.ok(positions.get(from).x < positions.get(to).x);
  assert.notEqual(positions.get(nodes[1]).y,positions.get(nodes[2]).y);
});

test('missing, conflicting and forward references never create a parent link',()=>{
  for (const change of [
    s=>{delete s.datasets['a/St'];},
    s=>{s.trials[2].inputs['a/St']='wrong';},
    s=>{s.trials[2].parent_trials['a/St']='b';},
    s=>{s.trials[1].outputs['a/St']='St';},
    s=>{s.trials.reverse();}
  ]) {
    const index=study();
    change(index);
    const graph=trialGraph(index);
    assert.ok(graph.incomplete);
    assert.ok(!graph.edges.some(e=>e.key==='a/St'));
  }
});

test('standalone trials, empty projects and duplicate ids',()=>{
  const index=study();
  index.trials[0].inputs={};
  index.trials[0].restored_inputs={};
  assert.equal(trialGraph(index).nodes.find(n=>n.number===1).level,0);
  index.trials[1].id='a';
  assert.deepEqual(trialGraph(index),{nodes:[],edges:[],incomplete:true});
  assert.deepEqual(trialGraph({datasets:{}}),{nodes:[],edges:[],incomplete:false});
});
