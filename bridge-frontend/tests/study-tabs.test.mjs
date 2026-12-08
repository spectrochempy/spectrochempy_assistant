import {test} from 'node:test';
import assert from 'node:assert/strict';
import {otherStudyDocuments, prepareStudyClose} from '../study-tabs.js';
const studies=[{folder:'studies/a'},{folder:'studies/b'}], target=studies[1];
function fixture(paths=['studies/a/a.ipynb','studies/a/a-study.md','studies/b/b.ipynb','Welcome.ipynb','studies/a/a.chat']) {
  const saved=[],closed=[];let paused=0;const contexts=new Map();
  const widgets=paths.map(path=>{
    const context={path, model:{dirty:false},contentsModel:{writable:true},async save(){saved.push(path);this.model.dirty=false;}};
    const widget={isDisposed:false,context};contexts.set(widget,context);return widget;
  });
  const options={documents:()=>otherStudyDocuments(widgets,w=>contexts.get(w),studies,target),
    choose:async()=>'save',current:()=>true,
    close:async document=>{closed.push(document.path);for(const w of widgets)if(w.context.path===document.path)w.isDisposed=true;},
    pause:()=>{paused++;let done=false;return()=>{if(!done){done=true;paused--;}};}};
  return {widgets,saved,closed,options,paused:()=>paused};
}
test('clean other-study documents close, target/general/chat widgets are preserved',async()=>{
  const f=fixture();f.options.choose=()=>assert.fail('Clean tabs need no dialog');
  const result=await prepareStudyClose(target,f.options);
  assert.deepEqual(f.closed,['studies/a/a.ipynb','studies/a/a-study.md']);
  assert.deepEqual(f.saved,[]);
  assert.equal(f.widgets[4].isDisposed,false);
  assert.equal(f.paused(),1);result.release();assert.equal(f.paused(),0);
});
test('Save and switch saves all dirty documents before closing any',async()=>{
  const f=fixture();f.widgets[0].context.model.dirty=f.widgets[1].context.model.dirty=true;
  f.options.choose=async(study,dirty)=>{assert.equal(study,target);assert.equal(dirty.length,2);return 'save';};
  const close=f.options.close;
  f.options.close=async doc=>{assert.equal(f.saved.length,2);await close(doc);};
  const result=await prepareStudyClose(target,f.options);result.release();
  assert.equal(f.closed.length,2);assert.equal(f.paused(),0);
});
for(const decision of ['cancel','keep'])test(`${decision} preserves all edits and tabs without saving`,async()=>{
  const f=fixture();f.widgets[0].context.model.dirty=true;f.options.choose=async()=>decision;
  const result=await prepareStudyClose(target,f.options);
  assert.deepEqual(f.saved,[]);assert.deepEqual(f.closed,[]);
  assert.equal(f.widgets[0].context.model.dirty,true);assert.equal(f.paused(),0);
  assert.equal(result?.closeTabs ?? null,decision==='cancel'?null:false);
});
test('saving failure keeps every tab open and releases the main area',async()=>{
  const f=fixture();f.widgets[0].context.model.dirty=true;f.widgets[0].context.save=async()=>{throw new Error('Disk full');};
  await assert.rejects(prepareStudyClose(target,f.options),/Disk full/);
  assert.deepEqual(f.closed,[]);assert.equal(f.paused(),0);
});
test('raw data and read-only edited files are never automatically saved or closed',async()=>{
  for(const path of ['studies/a/data/raw.spa','studies/a/notes.md']) {
    const f=fixture([path]);f.widgets[0].context.model.dirty=true;
    if(path.endsWith('.md'))f.widgets[0].context.contentsModel.writable=false;
    await assert.rejects(prepareStudyClose(target,f.options),/separate copy/);
    assert.deepEqual(f.saved,[]);assert.deepEqual(f.closed,[]);assert.equal(f.paused(),0);
  }
});
test('a file becoming dirty while the dialog is open requires a fresh decision',async()=>{
  const f=fixture();f.widgets[0].context.model.dirty=true;
  f.options.choose=async()=>{f.widgets[1].context.model.dirty=true;return 'save';};
  await assert.rejects(prepareStudyClose(target,f.options),/new unsaved changes/);
  assert.deepEqual(f.saved,[]);assert.deepEqual(f.closed,[]);
});
test('a renamed file while deciding is not saved under an unreviewed path',async()=>{
  const f=fixture();f.widgets[0].context.model.dirty=true;
  f.options.choose=async()=>{f.widgets[0].context.path='studies/b/moved.ipynb';return 'save';};
  await assert.rejects(prepareStudyClose(target,f.options),/open study files changed/);
  assert.deepEqual(f.saved,[]);assert.deepEqual(f.closed,[]);
});
test('a newer intent after save prevents the obsolete close operation',async()=>{
  const f=fixture();let active=true;f.widgets[0].context.model.dirty=true;f.options.current=()=>active;
  f.widgets[0].context.save=async()=>{f.saved.push('saved');f.widgets[0].context.model.dirty=false;active=false;};
  assert.equal(await prepareStudyClose(target,f.options),null);
  assert.deepEqual(f.closed,[]);assert.equal(f.paused(),0);
});
test('native close cancellation is honored without disposing the widget directly',async()=>{
  const f=fixture();f.options.close=async()=>{};
  await assert.rejects(prepareStudyClose(target,f.options),/Closing.*cancelled/);
  assert.equal(f.widgets[0].isDisposed,false);assert.equal(f.paused(),0);
});
test('independently edited contexts for the same path cannot overwrite one another',async()=>{
  const f=fixture(['studies/a/a.ipynb','studies/a/a.ipynb']);
  for(const w of f.widgets)w.context.model.dirty=true;
  await assert.rejects(prepareStudyClose(target,f.options),/independently modified views/);
  assert.deepEqual(f.saved,[]);assert.deepEqual(f.closed,[]);
});
test('a dirty context and a clean independent view of the same path close once',async()=>{
  const f=fixture(['studies/a/a.ipynb','studies/a/a.ipynb']);f.widgets[0].context.model.dirty=true;
  const result=await prepareStudyClose(target,f.options);result.release();
  assert.equal(f.saved.length,1);assert.equal(f.closed.length,1);
});

test('native cancellation reopens clean documents already closed in this attempt',async()=>{
  const f=fixture();const close=f.options.close;const reopened=[];
  f.options.close=async document=>{if(document.path.endsWith('.ipynb'))await close(document);};
  f.options.reopen=async document=>reopened.push(document.path);
  await assert.rejects(prepareStudyClose(target,f.options),/cancelled/);
  assert.deepEqual(reopened,['studies/a/a.ipynb']);
  assert.equal(f.paused(),0);
});

test('a later file moved or made read-only during an earlier save is not saved',async()=>{
  for(const change of ['rename','readonly']) {
    const f=fixture();f.widgets[0].context.model.dirty=f.widgets[1].context.model.dirty=true;
    const save=f.widgets[0].context.save.bind(f.widgets[0].context);
    f.widgets[0].context.save=async()=>{
      await save();
      if(change==='rename')f.widgets[1].context.path='studies/a/data/raw.txt';
      else f.widgets[1].context.contentsModel.writable=false;
    };
    await assert.rejects(prepareStudyClose(target,f.options),/open study files changed|separate copy/);
    assert.deepEqual(f.saved,['studies/a/a.ipynb']);
    assert.deepEqual(f.closed,[]);assert.equal(f.paused(),0);
  }
});
