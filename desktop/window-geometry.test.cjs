const {test} = require('node:test');
const assert = require('node:assert/strict');
const {windowGeometry} = require('./window-geometry.cjs');

test('first launch uses 80% of the available work area, including its offset', () => {
  assert.deepEqual(windowGeometry({x:100,y:30,width:1920,height:1040}),
    {x:292,y:134,width:1536,height:832,minWidth:720,minHeight:600});
});
test('a removed monitor or smaller screen cannot leave the restored window off-screen', () => {
  assert.deepEqual(windowGeometry({x:-1280,y:20,width:1280,height:680},{x:2200,y:900,width:1600,height:1000}),
    {x:-1280,y:20,width:1280,height:680,minWidth:720,minHeight:600});
});
test('saved dimensions survive a normal restart and malformed dimensions use defaults', () => {
  const area={x:0,y:0,width:1920,height:1080};
  const saved={x:123,y:45,width:1000,height:750};
  const {minWidth,minHeight,...bounds}=windowGeometry(area,saved);
  assert.deepEqual(bounds,saved);
  assert.deepEqual(windowGeometry(area,{width:NaN}),windowGeometry(area));
});
test('minimum dimensions never exceed a very small available area', () => {
  const bounds=windowGeometry({x:0,y:0,width:640,height:480});
  assert.equal(bounds.width,640); assert.equal(bounds.height,480);
  assert.equal(bounds.minWidth,640); assert.equal(bounds.minHeight,480);
});
