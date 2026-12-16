import test from 'node:test';
import assert from 'node:assert/strict';
import {phaseEdit} from '../phase-edit.js';

test('change one literal, preserving UTF-8 comments and the other call',()=>{
  const prefix='s.pk()\né = ';
  const call='s.pk(phc0=10., phc1=-5)';
  const suffix='  # réglage\n';
  const phase={values:{phc0:10,phc1:-5},spans:{phc0:[2,15,18],phc1:[2,25,27]},
    insert:[2,10],start:[2,5],end:[2,28]};
  const result=phaseEdit(prefix+call+suffix,phase,{phc0:8,phc1:-5,pivot:25});
  assert.equal(result.proposal,prefix+'s.pk(pivot=25, phc0=8, phc1=-5)'+suffix);
});

test('add missing parameters in the selected empty call only',()=>{
  const phase={values:{},spans:{},start:[2,2],end:[2,8],insert:[2,7]};
  const result=phaseEdit('a=s.pk()\nb=s.pk()',phase,{phc0:5,phc1:0,pivot:50},50);
  assert.equal(result.proposal,'a=s.pk()\nb=s.pk(phc0=5)');
});
