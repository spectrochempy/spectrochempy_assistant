import test from 'node:test';
import assert from 'node:assert/strict';
import {cellOrder,sharedOrder} from '../cell-order.js';

test('move only linked code slots, keeping a shared fit and output cell together',()=>{
  const cells=['note','read','plot','heading','fit','scores'].map(id=>({
    id,type:['note','heading'].includes(id)?'markdown':'code'
  }));
  const links={read:['read'],mask:['read'],plot:['plot'],fit:['fit'],inspect:['scores','fit','heading']};
  const order=(...keys)=>cellOrder(cells,keys.map(key=>[key]),links);
  assert.deepEqual(order('mask','read','plot','fit','inspect'),[]);
  assert.deepEqual(order('read','mask','fit','plot','inspect'),[{from:4,to:2},{from:2,to:4}]);
  links.plot=['gone'];
  assert.equal(order('read','plot','fit'),null);
});

test('review the IR gallery read and mask separately around a manual plot',()=>{
  const read='dataset = scp.omnic.read("irdata/nh4y-activation.spg")[::5]';
  const mask='dataset[:, 882.0:1280.0] = scp.MASKED\ndataset';
  const plot='_ = dataset.plot(colormap="jet")';
  const cells=[{id:'raw',type:'code',source:read+'\n'+mask},{id:'plot',type:'code',source:plot}];
  const choices=[['a',{label:'Read dataset · scp.omnic.read(…)[::5]'}],
    ['b',{label:'Plot dataset'}],['c',{label:'Mask dataset[:,882.0:1280.0]'}]];
  const links={a:['raw'],b:['plot'],c:['raw']};
  assert.deepEqual(sharedOrder(cells,choices,links),{index:0,readKey:'a',read,plots:[plot],mask});
  assert.equal(sharedOrder(cells,[choices[0],choices[2],choices[1]],links),null);
  cells[1].source='other.plot()';
  assert.ok(sharedOrder(cells,choices,links).reason);
  cells[1].source=plot;
  cells[0].source+='\nmutate(dataset)';
  assert.ok(sharedOrder(cells,choices,links).reason);
});
