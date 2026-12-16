const {test} = require('node:test');
const assert = require('node:assert/strict');
const {EventEmitter} = require('node:events');
const {desktopDestination, installDesktopNavigation} = require('./lab-navigation.cjs');
const origin = 'http://127.0.0.1:9123';
test('only the retained local Lab main frame can request fixed Desktop screens', () => {
  assert.equal(desktopDestination(origin+'/lab/tree/studies/a/a.ipynb', origin+'/scpy-assistant/desktop/home', origin), 'home');
  assert.equal(desktopDestination(origin+'/lab', origin+'/scpy-assistant/desktop/ai-settings', origin), 'agents');
  for (const [source, target] of [
    ['https://example.com/lab', origin+'/scpy-assistant/desktop/home'],
    [origin+'/files/output.html', origin+'/scpy-assistant/desktop/home'],
    [origin+'/lab', origin+'/scpy-assistant/desktop/home?command=delete'],
    [origin+'/lab', origin+'/scpy-assistant/desktop/home#other'],
    [origin+'/lab', 'http://127.0.0.1:9999/scpy-assistant/desktop/home'],
    [origin+'/lab', origin+'/scpy-assistant/desktop/execute'],
  ]) assert.equal(desktopDestination(source,target,origin),null);
  const contents = new EventEmitter();
  contents.session = {registerPreloadScript() {}};
  contents.ipc = new EventEmitter();
  contents.getURL=()=>origin+'/lab';
  const calls=[]; installDesktopNavigation(contents,origin,value=>calls.push(value));
  let prevented=false;
  contents.emit('will-navigate',{url:origin+'/scpy-assistant/desktop/home',preventDefault(){prevented=true;}});
  assert.equal(prevented,true); assert.deepEqual(calls,['home']);
  contents.emit('will-frame-navigate',{url:origin+'/scpy-assistant/desktop/ai-settings'});
  assert.deepEqual(calls,['home']);
});

test('Home switches views only from the local Lab main frame, once per request', () => {
  const scripts = [], calls = [];
  const session = {registerPreloadScript: config => scripts.push(config)};
  for (let i = 0; i < 2; i++) {
    const contents = new EventEmitter();
    contents.session = session;
    contents.ipc = new EventEmitter();
    const frame = contents.mainFrame = {url: origin + '/lab/tree/test.ipynb'};
    installDesktopNavigation(contents, origin, value => calls.push(value));
    const send = senderFrame => contents.ipc.emit('scpy:lab-home', {senderFrame});
    send(null);
    send({...frame});
    send(frame);
    frame.url = origin + '/files/test.html';
    send(frame);
    frame.url = 'http://127.0.0.1:9999/lab';
    send(frame);
  }
  assert.deepEqual(calls, ['home', 'home']);
  assert.deepEqual(scripts, [{type:'frame', filePath:require.resolve('./lab-home-preload.cjs')}]);
});
