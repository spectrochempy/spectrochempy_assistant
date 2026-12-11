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
  const contents = new EventEmitter(); contents.getURL=()=>origin+'/lab';
  const calls=[]; installDesktopNavigation(contents,origin,value=>calls.push(value));
  let prevented=false;
  contents.emit('will-navigate',{url:origin+'/scpy-assistant/desktop/home',preventDefault(){prevented=true;}});
  assert.equal(prevented,true); assert.deepEqual(calls,['home']);
  contents.emit('will-frame-navigate',{url:origin+'/scpy-assistant/desktop/ai-settings'});
  assert.deepEqual(calls,['home']);
});
