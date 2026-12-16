import test from 'node:test';
import assert from 'node:assert/strict';
import {nmrDefaults,nmrCode} from '../nmr-methods.js';

test('Bruker workflow suggests existing variables in notebook order',()=>{
  const cells=['raw = scp.nmr.read("data")','ex = scp.nmr.Experiment(raw)',
    'spectre = ex.process()','phased = spectre.pk()'].map(source=>({source,type:'code'}));
  const options=(method,i)=>nmrDefaults(method,cells,i);
  assert.equal(nmrCode('experiment',options('experiment',0)),'experiment = scp.nmr.Experiment(raw)\nexperiment');
  assert.equal(nmrCode('fft',options('fft',0)),'spectrum = raw.fft()\nspectrum');
  assert.equal(nmrCode('fft',{...options('fft',1),size:'32768'}),'spectrum = ex.process(apodization=None, phase=None, size=32768)\nspectrum');
  assert.equal(nmrCode('pk',{...options('pk',2),phc0:'-5.5',phc1:'0'}),'phased_2 = spectre.pk(phc0=-5.5, phc1=0)\nphased_2');
});
test('reject invalid Python, overwriting input and nonliteral parameters',()=>{
  for (const patch of [{input:'class'},{output:'a'},{output:'x.y'},{size:'-8'},{size:'1);foo()'}])
    assert.throws(()=>nmrCode('fft',{input:'a',output:'b',...patch}));
  assert.throws(()=>nmrCode('pk',{input:'a',output:'b',phc0:'x',phc1:'1'}));
});

test('FFT size accepts positive integer products and previews the point count',()=>{
  const code=(size,experiment=false)=>nmrCode('fft',{input:'raw',output:'s',size,experiment});
  for (const size of ['64K','64k','64 K','64*1024','64 * 1024',' 2 * 32 * 1024 ']) {
    assert.equal(code(size),code('65536'));
    assert.equal(code(size,true),code('65536',true));
  }
  for (const size of ['0K','64KB','64KK','1000000K','64*','64**2','1*0','1*-2','2.5*8','1024*foo','1000000 * 1000'])
    assert.throws(()=>code(size));
});
