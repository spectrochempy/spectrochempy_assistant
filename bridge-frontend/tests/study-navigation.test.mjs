import test from 'node:test';
import assert from 'node:assert/strict';
import {StudyNavigation, studyFromStartup, discoverNotebookStudy} from '../study-navigation.js';

const a = {folder:'studies/first', notebook:'studies/first/first.ipynb'};
const b = {folder:'studies/second', notebook:'studies/second/second.ipynb'};
function navigation(options = {}) {
  const events = [];
  const nav = new StudyNavigation({
    select:(study,pending)=>events.push(['selected',study.folder,pending]),
    openNotebook:async study=>events.push(['opened',study.folder]),
    prepareSwitch:async ()=>({release:()=>events.push(['released'])}),
    rollback:async study=>events.push(['rollback',study.folder]),
    failed:error=>events.push(['failed',error.message]),
    ...options,
  });
  return {nav,events};
}

test('study selection opens its notebook and leaves a visible tab change alone', async () => {
  const {nav,events} = navigation();
  await nav.go(a,{notebook:true});
  await nav.go(b);
  assert.equal(nav.study,b.folder);
  assert.deepEqual(events.filter(([event])=>event==='opened'),[['opened',a.folder]]);
  assert.ok(events.some(([event])=>event==='released'));
});

test('cancelling study changes keeps the old selection and never opens the target', async () => {
  const {nav,events} = navigation({prepareSwitch:async()=>null});
  await nav.go(a);
  await nav.go(b,{notebook:true});
  assert.equal(nav.study,a.folder);
  assert.deepEqual(events.filter(([event])=>event==='rollback'||event==='opened'),[['rollback',a.folder]]);
});

test('save failure is reported while leaving the previous study active', async () => {
  const {nav,events} = navigation({prepareSwitch:async()=>{throw new Error('conflict');}});
  await nav.go(a);
  await nav.go(b,{notebook:true});
  assert.equal(nav.study,a.folder);
  assert.deepEqual(events.filter(([event])=>event==='failed'),[['failed','conflict']]);
});

test('preflight releases its lock if superseded by a new study', async () => {
  let finish;
  let released = false;
  const {nav} = navigation({prepareSwitch:()=>new Promise(resolve=>{finish=resolve;})});
  await nav.go(a);
  const old = nav.go(b,{notebook:true});
  await nav.go(a);
  finish({release:()=>{released=true;}});
  await old;
  assert.equal(nav.study,a.folder);
  assert.equal(released,true);
});

test('a late notebook open honors its activation guard', async () => {
  let finish;
  const pending = new Promise(resolve=>{finish=resolve;});
  let activated = false;
  const {nav} = navigation({openNotebook:async(_study,current)=>{await pending;activated=current();}});
  const old = nav.go(a,{notebook:true});
  await nav.go(b);
  finish();
  await old;
  assert.equal(activated,false);
  assert.equal(nav.study,b.folder);
});

test('startup uses a visible notebook, falling back to the requested study', () => {
  assert.equal(studyFromStartup([a,b],[a.notebook],'/lab/tree/'+b.notebook),a);
  assert.equal(studyFromStartup([a,b],[],'/lab/tree/'+b.notebook),b);
});

test('discover only the new foreground gallery notebook and discard stale replies', async()=>{
  const context = {path:b.notebook,ready:Promise.resolve()};
  const restored = [];
  const inventory = async()=>({studies:[a,b]});
  const restore = async folder=>restored.push(folder);
  let current = true;
  const discover = (load=inventory,apply=restore)=>discoverNotebookStudy(context,()=>current,load,apply);
  assert.equal(await discover(),b);
  assert.deepEqual(restored,[b.folder]);
  assert.equal(await discover(async()=>({studies:[a]})),undefined);
  assert.equal(await discover(async()=>{current=false;return inventory();}),undefined);
  assert.deepEqual(restored,[b.folder]);
  current=true;
  assert.equal(await discover(inventory,async()=>{current=false;}),undefined);
});
