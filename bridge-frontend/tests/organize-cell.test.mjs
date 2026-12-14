import test from 'node:test';
import assert from 'node:assert/strict';
import {organizeParts,organizedCells,applyOrganization} from '../organize-cell.js';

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
  assert.throws(()=>applyOrganization(nb,0,cells,[{cell_links:links},full]));
  assert.equal(edits,0);
  assert.equal(links['step-0'].length,2);
  assert.equal(applyOrganization(nb,0,cells,[{cell_links:links}]),2);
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
