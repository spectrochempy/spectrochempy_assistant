import test from 'node:test';
import assert from 'node:assert/strict';
import {organizeParts,organizedCells,applyOrganizations} from '../organize-cell.js';

const original={id:'a',source:'import scp\n\n# First\nx = 1\ny = 2\n',metadata:{tags:['test'],execution:{}},outputs:[{}]};
const sections=[{start:1,title:'Import',split:true},{start:3,title:' First ',split:true},{start:5,title:'Second',split:false}];

test('organizing preserves source and leaves the original intact',()=>{
  const parts=organizeParts(original.source,sections,true);
  const cells=organizedCells(original,parts);
  assert.deepEqual(cells.map(c=>c.source),['Import','import scp\n','First','# First\nx = 1\ny = 2\n']);
  assert.equal(cells[0].cell_type,'markdown');
  assert.equal(cells[1].id,'a');
  assert.deepEqual(cells[1].metadata,{tags:['test']});
  assert.deepEqual(cells[1].outputs,[]);
  assert.equal(original.outputs.length,1);
  assert.ok(original.metadata.execution);
  assert.equal(new Set(cells.map(c=>c.id)).size,4);
  assert.throws(()=>organizedCells({...original,source:'changed'},parts));
  assert.throws(()=>organizeParts(original.source,sections.slice(0,1),true));
});

test('apply keeps every bookmark on code only, one transaction, no mutation on overflow',()=>{
  const cells=organizedCells(original,organizeParts(original.source,sections,false));
  const links={'step-0':['a','b'],'step-1':['c','a']};
  const source=[original];
  let edits=0;
  const sharedModel={transact(fn){edits++;fn();},deleteCellRange(i,j){source.splice(i,j-i);},
    insertCells(i,items){source.splice(i,0,...items);}};
  const nb={model:{cells:{get:i=>source[i]},sharedModel}};
  const full={cell_links:{k:['a',...Array.from({length:31},(_,i)=>'id'+i)]}};
  assert.throws(()=>applyOrganizations(nb,[{index:0,cells}],[{cell_links:links},full]));
  assert.equal(edits,0);
  assert.equal(links['step-0'].length,2);
  assert.equal(applyOrganizations(nb,[{index:0,cells}],[{cell_links:links}]),2);
  assert.equal(edits,1);
  assert.deepEqual(source,cells);
  assert.deepEqual(links,{'step-0':['a',cells[1].id,'b'],'step-1':['c','a',cells[1].id]});
});

test('non-Python metadata or a changed kernel blocks organization',async()=>{
  const {pythonNotebook,checkPython}=await import('../organize-cell.js');
  const metadata={kernelspec:{language:'R'}};
  const model={getMetadata:key=>metadata[key]};
  assert.equal(pythonNotebook(model),false);
  metadata.kernelspec.language='python';
  metadata.language_info={name:'julia'};
  assert.equal(pythonNotebook(model),false);
  metadata.language_info.name='python';
  const session={kernel:{info:Promise.resolve({language_info:{name:'python'}})}};
  const widget={content:{model},context:{sessionContext:{session}}};
  await checkPython(widget);
  session.kernel={info:Promise.resolve({language_info:{name:'R'}})};
  await assert.rejects(checkPython(widget),/Python notebook/);
});

test('multiple splits preflight combined links and keep intervening cells and outputs',()=>{
  const b={...original,id:'b'};
  const untouched={id:'keep',outputs:[{data:'result'}]};
  const md={id:'intro',cell_type:'markdown',source:'Study'};
  const source=[md,original,untouched,b];
  const parts=organizeParts(original.source,sections,true);
  const first=organizedCells(original,parts),last=organizedCells(b,parts);
  const changes=[{index:1,cells:first},{index:3,cells:last}];
  let edits=0;
  const sharedModel={transact(fn){edits++;fn();},deleteCellRange(i,j){source.splice(i,j-i);},
    insertCells(i,items){source.splice(i,0,...items);}};
  const nb={model:{cells:{get:i=>source[i]},sharedModel}};
  const links={'step-0':['a','b'],'step-1':['b']};
  const tooMany={cell_links:{k:['a','b',...Array.from({length:29},(_,i)=>'id'+i)]}};
  assert.throws(()=>applyOrganizations(nb,changes,[{cell_links:links},tooMany]),/Too many/);
  assert.throws(()=>applyOrganizations(nb,[changes[0],{index:2,cells:last}],[]),/moved/);
  assert.equal(edits,0);
  assert.deepEqual(links['step-0'],['a','b']);
  applyOrganizations(nb,changes,[{cell_links:links}]);
  assert.equal(edits,1);
  assert.deepEqual(source,[md,...first,untouched,...last]);
  assert.equal(nb.activeCellIndex,2);
  assert.deepEqual(links['step-0'],['a',first[3].id,'b',last[3].id]);
  assert.deepEqual(links['step-1'],['b',last[3].id]);
});

import {layoutLinks,prepareLayout} from '../organize-cell.js';

test('layout restoration preserves original links and rejects incompatible steps and duplicate cells',()=>{
  const guides=[{id:'custom',steps:[{text:'Read'}],cell_links:{'step-0':['a']}}];
  const links=layoutLinks(guides);
  guides[0].cell_links['step-0'].push('b');
  const cell={...original,cell_type:'code',metadata:{trusted:true}};
  const version={content:{nbformat:4,cells:[cell]},links};
  const restored=prepareLayout(version,guides);
  assert.deepEqual(restored.links[0].links['step-0'],['a']);
  assert.equal(restored.cells[0].metadata.trusted,undefined);
  assert.throws(()=>prepareLayout(version,[]),/Workflow steps/);
  version.content.cells.push(cell);
  assert.throws(()=>prepareLayout(version,guides),/Invalid saved cells/);
});

test('splitting a read and plot preserves restoration across automatic analysis', async()=>{
  const {automaticPaths,analyzedPaths}=await import('../notebook-workflow.js');
  const cell={...original,cell_type:'code',source:'X = scp.read("test.spa")\nX.plot()'};
  const version={content:{nbformat:4,cells:[cell]},links:[]};
  const source=[cell];
  const sharedModel={transact:fn=>fn(),deleteCellRange:(i,j)=>source.splice(i,j-i),
    insertCells:(i,items)=>source.splice(i,0,...items)};
  const nb={model:{cells:{get:i=>source[i]},sharedModel}};
  const state={guides:[]};
  const parts=organizeParts(cell.source,[{start:1,title:'',split:true},{start:2,title:'',split:true}],false);
  applyOrganizations(nb,[{index:0,cells:organizedCells(cell,parts)}],state.guides,state);
  const analysis={fits:[],operations:[
    {index:0,parents:[],calls:['read'],output:'X',reader:'X'},
    {index:1,parents:[0],calls:['plot'],plots:1}
  ]};
  const paths=analyzedPaths(source.map(c=>({...c,type:'code'})),analysis);
  assert.equal(automaticPaths(paths,{guides:[]},analysis).length,1);
  assert.deepEqual(automaticPaths(paths,state,analysis),[]);
  assert.deepEqual(prepareLayout(version,state.guides).cells,[cell]);
  assert.throws(()=>prepareLayout(version,[{id:'custom',steps:[{text:'Manual'}]}]),/Workflow steps/);
});

test('older nbformat models retain live cell IDs in private backups',async()=>{
  const {layoutContent}=await import('../organize-cell.js');
  const model={cells:{length:1,get:()=>({id:'live'})},toJSON:()=>({
    nbformat:4,nbformat_minor:4,cells:[{cell_type:'code',source:'print(1)',metadata:{},outputs:[]}]
  })};
  const content=layoutContent(model);
  assert.equal(prepareLayout({content,links:[]},[]).cells[0].id,'live');
  assert.equal(model.toJSON().cells[0].id,undefined);
});

test('organizing also defers automatic additions from other cells until explicitly resumed',async()=>{
  const {automaticPaths}=await import('../notebook-workflow.js');
  const paths=[{title:'X processing',steps:[{text:'Read',ids:['other']},{text:'Plot',ids:['plot']}]}];
  const state={guides:[]},analysis={fits:[],operations:[]};
  const split=organizedCells(original,organizeParts(original.source,sections,true));
  const sharedModel={transact:fn=>fn(),deleteCellRange(){},insertCells(){}};
  applyOrganizations({model:{sharedModel,cells:{get:()=>original}}},[{index:0,cells:split}],[],state);
  assert.deepEqual(automaticPaths(paths,state,analysis),[]);
  state.manualWorkflow=false;
  assert.equal(automaticPaths(paths,state,analysis).length,1);
});

test('a protected neighbor limits organization to export since restore replaces all cells',async()=>{
  const {protectedLayout}=await import('../organize-cell.js');
  const content={cells:[original,{cell_type:'markdown',metadata:{deletable:false}}]};
  assert.equal(protectedLayout(content),true);
  content.cells[1].metadata={editable:false};
  assert.equal(protectedLayout(content),true);
  content.cells[1].metadata={};
  assert.equal(protectedLayout(content),false);
});
