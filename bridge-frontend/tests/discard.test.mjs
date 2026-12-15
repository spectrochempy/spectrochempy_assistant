import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const source=readFileSync(new URL('../index.js',import.meta.url),'utf8')
  .replace(/^import .*$/gm,'').replace(/^export default .*$/m,'plugin');

for (const stage of ['after prepare','after save','during checkpoint','unchanged']) {
  test('Quit without saving checks confirmed documents — '+stage,async()=>{
    let socket,navigated=false;
    const replies=[],listeners=new Set();
    const edit=()=>{for(const fn of listeners) fn();};
    const signal={connect(){}};
    const model={dirty:true,stateChanged:signal,contentChanged:{
      connect:fn=>listeners.add(fn),disconnect:fn=>listeners.delete(fn)
    }};
    const context={path:'study.ipynb',model,disposed:signal};
    const window={addEventListener(){},location:{href:'http://localhost/lab',replace(){navigated=true;}}};
    const document={documentElement:{dataset:{}},addEventListener(){},body:{appendChild(){}},
      createElement:()=>({setAttribute(){},style:{},focus(){},remove(){}})};
    class WebSocket {
      static OPEN=1;
      constructor(){socket=this;this.readyState=1;}
      send(data){replies.push(JSON.parse(data));}
    }
    const plugin=vm.runInNewContext(source,{URL,window,document,WebSocket,setTimeout,clearTimeout,
      IDocumentManager:{},ILayoutRestorer:{},ICommandPalette:{},registerAgentNotebook(){},
      ServerConnection:{async makeRequest(){
        if(stage==='during checkpoint') edit();
        return {ok:true,json:async()=>({checkpoint:'ok'})};
      }}});
    const app={commands:{addCommand(){}},restored:Promise.resolve(),
      serviceManager:{serverSettings:{wsUrl:'ws://localhost',baseUrl:'/'}},
      shell:{widgets:area=>area==='main'?[{}]:[],saveLayout(){}}};
    plugin.activate(app,{contextForWidget:()=>context},{save(){}});
    await app.restored;
    const send=(type,extra={})=>socket.onmessage({data:JSON.stringify({type,id:'job',...extra})});
    assert.equal(window.scpyDesktopDiscard('token'),true);
    await send('prepare',{save:false,discard_token:'token'});
    assert.equal(replies.at(-1).documents[0].discard,true);
    if(stage==='after prepare') edit();
    await send('save',{paths:[]});
    if(stage==='after save') edit();
    if(stage!=='after prepare') await send('detach');
    assert.equal(navigated,stage==='unchanged');
    assert.equal(model.dirty,!navigated);
    if(!navigated) assert.equal(replies.at(-1).type,'error');
    await send('cancel');
    assert.equal(listeners.size,0);
  });
}
