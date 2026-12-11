import {test} from 'node:test';
import assert from 'node:assert/strict';
import {StudyNavigation, studyFromStartup} from '../study-navigation.js';
const A={folder:'studies/a'}, B={folder:'studies/b'};
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};};
function fixture(visible=true) {
  const events=[];
  const navigation=new StudyNavigation({
    select:(study,pending)=>events.push(['selected',study.folder,pending]),
    openNotebook:async(study,current,focus)=>{if(current())events.push(['notebook',study.folder,focus]);},
    openChat:async(study,current,options)=>{if(current())events.push(['chat',study.folder,options.explicit]);},
    isChatVisible:()=>visible,
    failed:(error,showChat)=>events.push(['failed',error.message,showChat])
  });
  return {navigation,events};
}
test('study selection aligns notebook and already-visible conversation',async()=>{
  const {navigation,events}=fixture();
  await navigation.go(A,{notebook:true});
  assert.deepEqual(events,[['selected',A.folder,true],['notebook',A.folder,'notebook'],['chat',A.folder,false],['selected',A.folder,false]]);
});
test('a notebook tab change follows its study without reopening the notebook',async()=>{
  const {navigation,events}=fixture();
  await navigation.go(B);
  assert.equal(events.filter(e=>e[0]==='notebook').length,0);
  assert.equal(events.find(e=>e[0]==='chat')[1],B.folder);
});
test('a manually selected study chat reveals its notebook without creating another chat',async()=>{
  const {navigation,events}=fixture();
  await navigation.go(B,{notebook:true,chat:false,focus:'chat'});
  assert.equal(events.filter(e=>e[0]==='chat').length,0);
  assert.deepEqual(events.find(e=>e[0]==='notebook'),['notebook',B.folder,'chat']);
});
test('collapsed or unrelated sidebars stay untouched unless chat explicitly requested',async()=>{
  const {navigation,events}=fixture(false);
  await navigation.go(A,{notebook:true});
  assert.equal(events.filter(e=>e[0]==='chat').length,0);
  await navigation.go(B,{notebook:true,chat:true,focus:'chat'});
  assert.deepEqual(events.find(e=>e[0]==='chat'),['chat',B.folder,true]);
});
test('delayed notebook opening cannot activate an obsolete conversation',async()=>{
  const {navigation,events}=fixture();const waiting=deferred();
  const open=navigation.openNotebook;
  navigation.openNotebook=async(study,current,focus)=>{if(study===A)await waiting.promise;await open(study,current,focus);};
  const first=navigation.go(A,{notebook:true});
  await navigation.go(B,{notebook:true});
  waiting.resolve();await first;
  assert.deepEqual(events.filter(e=>e[0]==='chat').map(e=>e[1]),[B.folder]);
  assert.deepEqual(events.filter(e=>e[0]==='selected'&&!e[2]).map(e=>e[1]),[B.folder]);
});
test('delayed chat fetch must check the current intent before revealing its widget',async()=>{
  const {navigation,events}=fixture();const waiting=deferred();
  const open=navigation.openChat;
  navigation.openChat=async(study,current,options)=>{if(study===A)await waiting.promise;await open(study,current,options);};
  const first=navigation.go(A);
  await navigation.go(B);
  waiting.resolve();await first;
  assert.deepEqual(events.filter(e=>e[0]==='chat').map(e=>e[1]),[B.folder]);
});
test('failure belongs only to the current study transition',async()=>{
  const {navigation,events}=fixture();const waiting=deferred();
  navigation.openChat=async(study)=>{if(study===A)await waiting.promise;throw new Error(study.folder);};
  const first=navigation.go(A);
  await navigation.go(B);
  waiting.resolve();await first;
  assert.deepEqual(events.filter(e=>e[0]==='failed'),[['failed',B.folder,true]]);
  assert.deepEqual(events.at(-1),['selected',B.folder,false]);
});

test('changing or collapsing the sidebar while the notebook loads cancels pending chat opening',async()=>{
  const {navigation,events}=fixture();const waiting=deferred();
  navigation.openNotebook=async()=>waiting.promise;
  const first=navigation.go(A,{notebook:true,chat:true});
  navigation.cancelChat();
  waiting.resolve();await first;
  assert.equal(events.filter(e=>e[0]==='chat').length,0);
  assert.deepEqual(events.at(-1),['selected',A.folder,false]);
});
test('changing the sidebar while chat fetch or reveal waits invalidates its activation guard',async()=>{
  for(const explicit of [true,'visible']) {
    const {navigation,events}=fixture();const waiting=deferred();
    const open=navigation.openChat;
    navigation.openChat=async(study,current,options)=>{await waiting.promise;await open(study,current,options);};
    const first=navigation.go(A,{chat:explicit});
    navigation.cancelChat();
    waiting.resolve();await first;
    assert.equal(events.filter(e=>e[0]==='chat').length,0);
    assert.deepEqual(events.at(-1),['selected',A.folder,false]);
  }
});

test('actual sidebar state wins before the debounced shell event is delivered',async()=>{
  const {navigation,events}=fixture();const waiting=deferred();let sidebar='chat-A';
  navigation.sidebarState=()=>sidebar;
  const open=navigation.openChat;
  navigation.openChat=async(study,current,options)=>{await waiting.promise;await open(study,current,options);};
  const first=navigation.go(B,{chat:true});
  sidebar='Debugger';
  waiting.resolve();await first;
  assert.equal(events.filter(e=>e[0]==='chat').length,0);
});
test('a delayed error cannot collapse a panel chosen before shell notification',async()=>{
  const {navigation,events}=fixture();const waiting=deferred();let sidebar='chat-A';
  navigation.sidebarState=()=>sidebar;
  navigation.openChat=async()=>{await waiting.promise;throw new Error('server unavailable');};
  const first=navigation.go(B);
  sidebar=null;
  waiting.resolve();await first;
  assert.deepEqual(events.find(e=>e[0]==='failed'),['failed','server unavailable',false]);
});

test('cancelled study preflight restores the previous study without opening or finishing target',async()=>{
  const {navigation,events}=fixture();await navigation.go(A);
  events.length=0;navigation.prepareSwitch=async()=>null;
  navigation.rollback=async previous=>events.push(['rollback',previous.folder]);
  navigation.finishSwitch=()=>assert.fail('Cancelled transition must not park chats');
  await navigation.go(B,{notebook:true});
  assert.equal(navigation.study,A.folder);
  assert.equal(events.some(e=>e[0]==='notebook'||e[0]==='chat'),false);
  assert.deepEqual(events.at(-1),['selected',A.folder,false]);
});
test('study preflight failure restores selection and reports the save failure',async()=>{
  const {navigation,events}=fixture();await navigation.go(A);events.length=0;
  navigation.prepareSwitch=async()=>{throw new Error('Cannot save');};
  navigation.rollback=async previous=>events.push(['rollback',previous.folder]);
  await navigation.go(B,{notebook:true});
  assert.equal(navigation.study,A.folder);
  assert.deepEqual(events.find(e=>e[0]==='failed'),['failed','Cannot save',false]);
});
test('navigation releases its close lock even when a newer study supersedes it',async()=>{
  const {navigation}=fixture();await navigation.go(A);const wait=deferred();let released=0;
  navigation.prepareSwitch=async(study)=>{if(study===B)await wait.promise;return {release:()=>released++,closeTabs:true};};
  const first=navigation.go(B);await navigation.go({folder:'studies/c'});wait.resolve();await first;
  assert.equal(navigation.study,'studies/c');assert.equal(released,2);
});

test('main input is restored before activating the target notebook, with navigation guarded until done',async()=>{
  const {navigation,events}=fixture(false);
  await navigation.go(A);
  navigation.prepareSwitch=async()=>({closeTabs:true,resumeInput:()=>events.push(['resume']),release:()=>events.push(['release'])});
  events.length=0;
  await navigation.go(B,{notebook:true});
  assert.ok(events.findIndex(e=>e[0]==='resume')<events.findIndex(e=>e[0]==='notebook'));
  assert.ok(events.findIndex(e=>e[0]==='release')>events.findIndex(e=>e[0]==='notebook'));
});


test('startup follows the requested study until its notebook finishes opening', () => {
  const studies=[{folder:'studies/ir'}, {folder:'studies/nmr'}];
  assert.equal(studyFromStartup(studies,[], '/lab/workspaces/trial/tree/studies/nmr/nmr.ipynb'), studies[1]);
  assert.equal(studyFromStartup(studies,[], '/lab/tree/studies/nmr'), studies[1]);
  assert.equal(studyFromStartup(studies,['studies/ir/ir.ipynb'], '/lab/tree/studies/nmr/nmr.ipynb'), studies[0]);
  assert.equal(studyFromStartup(studies,[], '/lab/tree/studies/nmr-other/file.ipynb'), undefined);
  assert.equal(studyFromStartup(studies,[], '/lab/tree/%broken'), undefined);
});
