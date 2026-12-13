import {test} from 'node:test';
import assert from 'node:assert/strict';
import {projectAction, validProject} from '../study-project.js';

test('project transfers are explicit, scoped and leave notebook history untouched', async () => {
  let message;
  const kernel = {id:'one',status:'idle',requestExecute:value=>{
    message=value;
    return {done:Promise.resolve({content:{user_expressions:{
      scpy_project:{status:'ok',data:{'application/json':{variable:'restored_X'}}}
    }}})};
  }};
  const widget={sessionContext:{session:{kernel}}};
  const request = {action:'restore',key:'v001_X',workspace:'C:\\User\'s "Work"\\études'};
  await assert.rejects(projectAction(widget,'other',request),/idle kernel/);
  kernel.status='busy';
  await assert.rejects(projectAction(widget,'one',request),/idle kernel/);
  assert.equal(message,undefined);
  kernel.status='idle';
  assert.deepEqual(await projectAction(widget,'one',request),{variable:'restored_X'});
  assert.equal(message.code,'');
  assert.equal(message.store_history,false);
  assert.equal(message.silent,true);
  assert.ok(message.user_expressions.scpy_project.includes(JSON.stringify(JSON.stringify(request))));
});

test('project transfer reports a stale kernel and rejects a failed integrity check', async () => {
  const kernel = {id:'one',status:'idle'};
  const widget={sessionContext:{session:{kernel}}};
  kernel.requestExecute=()=>({done:Promise.resolve({content:{user_expressions:{
    scpy_project:{status:'error',evalue:'Project file changed.'}
  }}})});
  await assert.rejects(projectAction(widget,'one',{}),/Project file changed/);
  kernel.requestExecute=()=>{
    widget.sessionContext.session.kernel = {id:'two'};
    return {done:Promise.resolve({})};
  };
  await assert.rejects(projectAction(widget,'one',{}),/Kernel changed/);
});

test('both views can reject malformed Project records without losing the study', () => {
  const index = {path:'results/project.pscp',sha256:'hash',datasets:{
    'run_001/C':{variable:'C',shape:[6,3],saved:'2026-01-01',units:'',fingerprint:'abc'}
  }};
  const trial = {id:'a'.repeat(32),label:'Fit',saved:'2026-01-01',parameters:'',observation:'',
    path:index.path,sha256:index.sha256,spectrochempy:'1.5',inputs:{},outputs:{'run_001/C':'abc'}};
  assert.ok(validProject(index));
  assert.ok(validProject({...index,trials:[trial]}));
  const match={output:'run_001/C',variable:'C',fingerprint:'abc',method:'MCRALS',
    source:'fit',roles:['C'],metrics:{converged:{value:true}}};
  const saved={...index,trials:[{...trial,result_diagnostics:[match]}]};
  assert.ok(validProject(saved));
  for (const change of [{output:'other'},{fingerprint:'old'},{variable:'D'},{roles:null},{metrics:null}]) {
    assert.equal(validProject({...index,trials:[{...trial,result_diagnostics:[{...match,...change}]}]}),false);
  }
  const dataset=index.datasets['run_001/C'];
  assert.equal(validProject({...saved,datasets:{'run_001/C':{...dataset,fingerprint:'new'}}}),false);
  for (const trials of [{},null,[null],[{id:'x'}],[{...trial,outputs:null}],[{...trial,inputs:[]}]]){
    assert.equal(validProject({...index,trials}),false);
  }
  assert.equal(validProject({...index,datasets:{'run_001/C':null}}),false);
  assert.equal(validProject(null),false);
});

test('cell links require a unique matching execution, source and all selected names', async () => {
  const {assignmentCandidate} = await import('../study-project.js');
  const {createHash} = await import('node:crypto');
  const code = 'C, St = fit(D) # essai n°1';
  let source = code + '\n';
  const ref = {execution:8,sha256:createHash('sha256').update(code).digest('hex')};
  const last = {C:[ref],St:[ref]};
  const cell = {type:'code',id:'cell-1',executionCount:8,sharedModel:{getSource:()=>source},
    outputs:{length:0,get:()=>({type:'error'})}};
  const cells = {length:1,get:()=>cell};
  const widget = {content:{model:{cells}}};
  const candidate = await assignmentCandidate(widget,last);
  const selection = candidate.select(['C','St']);
  assert.deepEqual(selection.C,[{id:'cell-1',...ref}]);
  assert.ok(candidate.select(['C','St']));
  assert.ok(!candidate.select(['C','D']));
  assert.ok(!candidate.select([]));
  assert.ok(candidate.unchanged(selection));
  source += '# edited';
  assert.ok(!candidate.unchanged(selection));
  assert.equal(await assignmentCandidate(widget,last),null);
  source = code;
  cells.length = 2;
  assert.equal(await assignmentCandidate(widget,last),null);
  cells.length = 1;
  cell.outputs.length = 1;
  assert.equal(await assignmentCandidate(widget,last),null);
  cell.outputs.length = 0;
  cell.executionCount = 9;
  assert.equal(await assignmentCandidate(widget,last),null);
  assert.equal(await assignmentCandidate(widget,null),null);
});

test('a revised upstream cell invalidates the path even with an unchanged output',async()=>{
  const {assignmentCandidate} = await import('../study-project.js');
  const {createHash} = await import('node:crypto');
  const sources = ['X = read()', 'Y = normalize(X)'];
  const refs = sources.map((code,i)=>({execution:i+1,sha256:createHash('sha256').update(code).digest('hex')}));
  const models = sources.map((_,i)=>({id:'c'+i,type:'code',executionCount:i+1,
    outputs:{length:0},sharedModel:{getSource:()=>sources[i]}})).reverse();
  const widget={content:{model:{cells:{length:2,get:i=>models[i]}}}};
  const candidate=await assignmentCandidate(widget,{Y:refs});
  const selection=candidate.select(['Y']);
  assert.deepEqual(selection.Y.map(ref=>ref.id),['c0','c1']);
  assert.ok(candidate.unchanged(selection));
  sources[0]='X = other()';
  assert.ok(!candidate.unchanged(selection));
  assert.equal(await assignmentCandidate(widget,{Y:refs}),null);
});

test('after restart the source distinguishes two cells with the same count',async()=>{
  const {assignmentCandidate} = await import('../study-project.js');
  const {createHash} = await import('node:crypto');
  const sources = ['X = old()', 'X = restored_v001_X.copy()'];
  const paths = {X:[{execution:1,sha256:createHash('sha256').update(sources[1]).digest('hex')}]};
  const cells = sources.map((_,i)=>({id:'c'+i,type:'code',executionCount:1,
    outputs:{length:0},sharedModel:{getSource:()=>sources[i]}}));
  const widget={content:{model:{cells:{length:2,get:i=>cells[i]}}}};
  const candidate=await assignmentCandidate(widget,paths);
  const selection=candidate.select(['X']);
  assert.equal(selection.X[0].id,'c1');
  sources[0]=sources[1];
  assert.ok(!candidate.unchanged(selection));
  assert.equal(await assignmentCandidate(widget,paths),null);
});

test('restore suggestions require selected paths, exact project keys and matching fingerprints',async()=>{
  const {restoredInputs} = await import('../study-project.js');
  const origins={Y:{v001_X:'a',v002_X:'b'},Z:{v003_X:'a'}};
  const datasets={v001_X:{fingerprint:'a'},v002_X:{fingerprint:'c'},v003_X:{fingerprint:'a'}};
  assert.deepEqual(restoredInputs({Y:[]},origins,datasets),{Y:{v001_X:'a'}});
  assert.deepEqual(restoredInputs({Y:[]},origins,datasets,[]),{});
  assert.deepEqual(restoredInputs(null,origins,datasets),{});
});
