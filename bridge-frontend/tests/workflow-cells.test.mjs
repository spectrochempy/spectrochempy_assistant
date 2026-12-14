import test from 'node:test';
import assert from 'node:assert/strict';
import {contextSnapshot, editSteps, workflowChoices} from '../active-context.js';
import {cellLabels, scanNotebook, currentSuggestion, linkCell, locateCell, observeCells, suggestSteps, unlinkCell} from '../workflow-cells.js';

test('cell positions follow stable ids and never resolve ambiguous or missing cells',()=>{
  const ids=['a','b'];
  const notebook={model:{cells:{get:i=>({id:ids[i]}),get length(){return ids.length;}}}};
  assert.equal(locateCell(notebook,'b'),1);
  ids.reverse();
  assert.equal(locateCell(notebook,'b'),0);
  ids.push('b');
  assert.equal(locateCell(notebook,'b'),-1);
  assert.equal(locateCell(notebook,'c'),-1);
  assert.equal(locateCell(null,'a'),-1);
});

test('bookmarks survive moves independently of status and stay scoped to the same step',()=>{
  const block={id:'custom',steps:['a','b'].map(text=>({text,enabled:true}))};
  assert.ok(linkCell(block,'step-0','a'));
  assert.ok(!linkCell(block,'step-0','a'));
  linkCell(block,'step-0','b');
  const snapshot=contextSnapshot({guides:[block]});
  unlinkCell(block,'step-0','a');
  assert.deepEqual(snapshot.guides[0].cell_links,{'step-0':['a','b']});
  editSteps(block,steps=>steps.reverse());
  assert.deepEqual(block.cell_links,{'step-1':['b']});
  editSteps(block,steps=>{steps[1].text='revised';});
  assert.deepEqual(block.cell_links,{'step-1':['b']});
  editSteps(block,steps=>steps.pop());
  assert.deepEqual(block.cell_links,{});
  assert.equal(block.progress,undefined);
});

test('named links remain accessible after editing NMR instructions',()=>{
  const block={id:'nmr-fid1d',steps:[{text:'edited',enabled:true}]};
  for(let i=0;i<32;i++) assert.ok(linkCell(block,'phase',String(i)));
  assert.equal(linkCell(block,'phase','another'),false);
  const {choices}=workflowChoices(block,{steps:['original']},{phase:{guide:block.id}});
  assert.deepEqual(choices.map(([key])=>key),['step-0','phase']);
});

test('code hints are optional, local, deduplicated and skip prose and comments',()=>{
  const hints=(text,type='code')=>suggestSteps({type,sharedModel:{getSource:()=>text}}).map(x=>x.target);
  assert.deepEqual(hints('pca.fit(X)\npca.fit(X)\nyp = pls.predict(X)'),['pca-fit','pls-evaluate']);
  assert.deepEqual(hints('mcr.fit(X)\nsp = fid.fft()\nsp.pk()'),['mcr-fit','transform','phase']);
  assert.deepEqual(hints('X = scp.read_omnic(path)\nX.plot()'),['step-0','step-2']);
  assert.deepEqual(hints('ndd = scp.nmr.read(path, expno=1, remove_digital_filter=True)'),['step-0']);
  assert.deepEqual(hints('ir = scp.load("ir.scp")'),['step-0']);
  assert.deepEqual(hints('pca.fit(X)','markdown'),[]);
  for(const s of ['# pca.fit(X)','"""\npca.fit(X)\n"""','%%bash\npca.fit(X)','model.fit(X)']) {
    assert.deepEqual(hints(s),[]);
  }
});

test('listeners follow the active model and disconnect on study change',()=>{
  const signal=()=>{const slots=new Set();return {
    connect:f=>slots.add(f),disconnect:f=>slots.delete(f),emit:()=>slots.forEach(f=>f()),slots
  };};
  const first=signal(),second=signal(),selection=signal(),cells=signal();
  const nb={activeCellChanged:selection,model:{cells:{changed:cells}},activeCell:{model:{contentChanged:first}}};
  let updates=0;
  const stop=observeCells(nb,()=>updates++);
  first.emit();
  nb.activeCell={model:{contentChanged:second}};
  selection.emit();
  assert.equal(updates,1);
  assert.equal(first.slots.size,0);
  assert.equal(second.slots.size,1);
  stop();
  for(const s of [first,second,cells,selection]) assert.equal(s.slots.size,0);
});

test('suggestions survive selection and moves, ignore by cell and revision and reject stale clicks',async()=>{
  const cell=(id,source)=>({id,type:'code',sharedModel:{getSource:()=>source}});
  const cells=[cell('x','pca.fit(X)\npls.fit(X,Y)'),cell('y','pca.fit(X)')];
  const nb={activeCellIndex:0,model:{cells:{get:i=>cells[i],get length(){return cells.length;}}}};
  const [first,second,third]=await scanNotebook(nb);
  assert.match(first.key,/^[a-f0-9]{64}$/);
  nb.activeCellIndex=1;
  assert.deepEqual(await scanNotebook(nb,[first.key],true),[second,third]);
  cells.reverse();
  assert.equal(currentSuggestion(nb,first),true);
  assert.equal((await scanNotebook(nb))[2].index,1);
  cells[1]=cell('x','pca.fit(X2)');
  assert.equal(currentSuggestion(nb,first),false);
  assert.equal((await scanNotebook(nb,[first.key])).length,2);
  cells.push(cell('x','pca.fit(X2)'));
  assert.deepEqual((await scanNotebook(nb)).map(r=>r.id),['y']);
  cells.splice(1);
  assert.equal(currentSuggestion(nb,first),false);
  assert.equal((await scanNotebook(nb)).length,1);
});

test('workflow numbers count code in document order regardless of execution history',()=>{
  const cells=[
    {type:'markdown',source:'# PCA'},
    {type:'code',id:'read',execution_count:8},
    {type:'raw',source:'Notes'},
    {type:'code',id:'plot',execution_count:null}
  ];
  assert.deepEqual(cellLabels(cells),['Markdown · PCA','Code cell 1','Raw · Notes','Code cell 2']);
  cells[3].execution_count=12;
  cells.splice(1,0,{type:'markdown',sharedModel:{getSource:()=>''}});
  const model={cells:{length:cells.length,get:i=>cells[i]}};
  assert.equal(cellLabels(model.cells)[locateCell({model},'plot')],'Code cell 2');
});

test('cell focus distinguishes unique, disabled, shared and named links',async()=>{
  const {linkedSteps}=await import('../active-context.js');
  const step={enabled:true,text:'Maps'};
  const a={id:'custom',steps:[{...step,enabled:false},step],
    cell_links:{'step-0':['maps'],'step-1':['maps','shared']}};
  const b={id:'nmr-fid1d',steps:[step],cell_links:{phase:['shared','fid']}};
  const find=id=>linkedSteps([a,b],[],{phase:{guide:b.id,label:'Phase'}},id);
  assert.deepEqual(find('unlinked'),[]);
  assert.deepEqual(find('maps').map(m=>m.key),['step-1']);
  assert.deepEqual(find('shared').map(m=>m.key),['step-1','phase']);
  assert.equal(find('fid')[0].block,b);
});
