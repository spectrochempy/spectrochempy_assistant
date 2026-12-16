import {MainAreaWidget} from '@jupyterlab/apputils';
import {Widget} from '@lumino/widgets';
import {element as el} from './assistant-home.js';
import {phaseEdit} from './phase-edit.js';
import './phase-preview.css';

const decode=(text,Type)=>new Type(Uint8Array.from(atob(text),c=>c.charCodeAt(0)).buffer);
const clamp=(x,a,b)=>Math.max(a,Math.min(x,b));
const round=x=>Number(x.toFixed(5));

export function openPhase(app,widget,name,anchor,source,call,apply) {
  const phase=call?.phase_input;
  const initial=phase?.values || {};
  const label=phase?(call.output || name+'.pk')+' · line '+call.start:name;
  const kernel=widget.sessionContext.session?.kernel;
  const path=widget.context.path;
  const content=new Widget({node:el('section','scpy-phase')});
  const tab=new MainAreaWidget({content});
  tab.title.label='Phase 1D · '+label;
  tab.title.closable=true;
  const root=content.node;
  const add=(parent,tag,text,cls='')=>{
    const child=el(tag,cls,text);
    parent.append(child);
    return child;
  };
  const button=(parent,text,fn,cls)=>{
    const b=add(parent,'button',text,cls);
    b.onclick=fn;
    return b;
  };
  const heading=add(root,'div',undefined,'ph-row');
  add(heading,'strong','1D phasing');
  add(heading,'code',label);
  add(heading,'span','Prototype','ph-tag');
  const status=add(root,'div','Reading the spectrum from the kernel…','ph-status');
  status.role='status';
  app.shell.add(tab,'main');
  app.shell.activateById(tab.id);
  function sourceIndex() {
    if (widget.isDisposed || widget.context.path!==path || !kernel ||
        widget.sessionContext.session?.kernel!==kernel) return -1;
    const cells=widget.content.model.cells;
    for (let i=0;i<cells.length;i++) {
      const cell=cells.get(i);
      if (cell.id===anchor && cell.sharedModel.getSource()===source) return i;
    }
    return -1;
  }
  async function preview(a,b,pivot,fingerprint) {
    if (sourceIndex()<0) throw Error('Reopen the FFT cell in a running notebook.');
    // The kernel status signal can lag behind completion of a preview.
    for (let i=0;i<30 && kernel.status==='busy' && !tab.isDisposed;i++) {
      await new Promise(resolve=>setTimeout(resolve,25));
    }
    if (tab.isDisposed || sourceIndex()<0) throw Error('Reopen the phase tool.');
    if (kernel.status!=='idle') throw Error('Wait for the kernel to be idle and try again.');
    const args=JSON.stringify(JSON.stringify([name,a,b,pivot,fingerprint]));
    const expression="__import__('IPython.display',fromlist=['JSON']).JSON("+
      "__import__('scpy_installer_save_bridge.phase_preview',fromlist=['phase_preview']).phase_preview("+
      "get_ipython().user_ns,*__import__('json').loads("+args+")))";
    const reply=await kernel.requestExecute({code:'',silent:true,store_history:false,allow_stdin:false,
      user_expressions:{phase:expression}}).done;
    const result=reply.content.user_expressions?.phase;
    const data=result?.data?.['application/json'];
    if (!data?.trace || sourceIndex()<0) throw Error(result?.evalue || 'Reopen the phase tab from the FFT cell.');
    return data;
  }
  preview(initial.phc0??0,initial.phc1??0,initial.pivot).then(data=>{
    if (tab.isDisposed) return;
    const x=decode(data.axis,Float64Array), original=decode(data.original,Float32Array), n=x.length;
    let trace=decode(data.trace,Float32Array), lo=0, hi=n-1, pivot=data.pivot, a=initial.phc0??0, b=initial.phc1??0, gain=1;
    let seq=0, running=false, drag=null;
    const tools=add(root,'div',undefined,'ph-row');
    const overlay=add(add(tools,'label',''),'input');
    overlay.type='checkbox'; overlay.checked=true;
    overlay.parentNode.append(' Original');
    add(tools,'strong','Phased','ph-key');
    button(tools,'Full range',()=>{lo=0; hi=n-1; gain=1; draw();});
    function zoom(center,width) {
      width=clamp(Math.round(width),12,n-1);
      lo=clamp(Math.round(center-width/2),0,n-1-width);
      hi=lo+width;
      draw();
    }
    button(tools,'Peak',()=>zoom(data.peak,n/64));
    button(tools,'Y −',()=>{gain=Math.max(.1,gain/1.5);draw();});
    button(tools,'Y +',()=>{gain=Math.min(100,gain*1.5);draw();});
    const canvas=add(root,'canvas');
    const readout=add(root,'div','','ph-status');
    add(root,'div','Drag to zoom · Click to set the pivot · Scroll to zoom around the pointer','ph-tip');
    const control=add(root,'div',undefined,'ph-row');
    add(control,'strong','Sensitivity');
    const sensitivities=[];
    let step=1;
    function sensitivity(v) {
      step=v;
      for (const [value,btn] of sensitivities) btn.setAttribute('aria-pressed',String(value===v));
      for (const row of rows) row.input.step=String(step);
    }
    for (const [text,v] of [['Fine · 0.1°',.1],['Normal · 1°',1],['Coarse · 10°',10]]) {
      sensitivities.push([v,button(control,text,()=>sensitivity(v))]);
    }
    const rows=['PHC0','PHC1'].map((label,i)=>{
      const row=add(root,'div',undefined,'ph-angle');
      add(row,'strong',label);
      const input=add(row,'input');
      input.type='number'; input.setAttribute('aria-label',label+' degrees');
      const set=v=>{
        if (!Number.isFinite(v) || Math.abs(v)>100000) {sync();return;}
        if (i) b=round(v); else a=round(v);
        update();
      };
      input.onchange=()=>{set(input.valueAsNumber);input.value=i?b:a;};
      button(row,'−',()=>set((i?b:a)-step));
      const slider=add(row,'input');
      slider.type='range'; slider.min=-100; slider.max=100; slider.value=0;
      slider.setAttribute('aria-label',label+' relative adjustment');
      slider.title='Drag to adjust. Release to centre the handle without resetting the angle.';
      let start;
      slider.oninput=()=>{
        start??=i?b:a;
        set(start+Number(slider.value)*step);
      };
      slider.onchange=()=>{start=undefined;slider.value=0;};
      button(row,'+',()=>set((i?b:a)+step));
      return {input};
    });
    sensitivity(step);
    const code=add(root,'pre');
    const actions=add(root,'div',undefined,'ph-row');
    button(actions,phase?'Restore initial settings':'Reset phase',()=>{
      a=initial.phc0??0;b=initial.phc1??0;pivot=data.pivot;update();
    });
    const retry=button(actions,'Retry',()=>update());
    retry.hidden=true;
    const variantName=phase && call.output ? call.output+'_variant' : name+'_phased';
    const variant=()=>variantName+' = '+name+'.pk(phc0='+a+', phc1='+b+', pivot='+pivot+')';
    const insert=button(actions,phase?'Insert as variant':'Insert after FFT',()=>{
      const index=sourceIndex(), model=widget.context.model;
      if (index<0 || model.readOnly || widget.context.contentsModel?.writable===false ||
          widget.content.model!==model || !model.sharedModel?.insertCell) {
        status.textContent='Notebook changed or read-only. Copy the code manually.';return;
      }
      model.sharedModel.insertCell(index+1,{cell_type:'code',source:variant(),metadata:{},outputs:[],execution_count:null});
      widget.content.activeCellIndex=index+1;
      app.shell.activateById(widget.id);
      tab.close();
    },phase?'':'ph-primary');
    let ready=true;
    const edit=()=>phaseEdit(source,phase,{phc0:a,phc1:b,pivot},data.pivot);
    const replace=phase && button(actions,'Update this call',async()=>{
      if (!ready || running) return;
      if (sourceIndex()<0) {
        status.textContent='The cell or kernel changed. Reopen the phase tool to load the latest settings.';
        return;
      }
      const {proposal}=edit();
      if (proposal===source) return;
      const revision=seq;
      const current=()=>!tab.isDisposed && app.shell.currentWidget===tab && seq===revision && sourceIndex()>=0;
      root.inert=true;
      try {
        await apply(proposal,current);
        app.shell.activateById(widget.id);
        tab.close();
      } catch (e) {status.textContent=e.message;}
      finally {root.inert=false;}
    },'ph-primary');
    add(root,'div',phase?'Update archives both versions of this cell and changes only the selected call. Rerun the cell and following plots yourself.':
      'Inserts one new code cell. Review and run it yourself.','ph-tip');
    function sync() {
      if (document.activeElement!==rows[0].input) rows[0].input.value=a;
      if (document.activeElement!==rows[1].input) rows[1].input.value=b;
      if (phase) {
        const {call:replacement,proposal}=edit();
        code.textContent=replacement;
        replace.disabled=!ready || proposal===source;
        insert.title=variant();
      } else code.textContent=variant();
      readout.textContent='Pivot '+x[pivot].toFixed(4)+' ppm · index '+pivot+'   |   '+(hi-lo+1).toLocaleString('en-US')+' points visible';
    }
    async function update() {
      seq++; ready=false; sync(); draw();
      insert.disabled=true; retry.hidden=true;
      if (running) return;
      running=true;
      status.textContent='Updating with SpectroChemPy…';
      while (!tab.isDisposed) {
        const id=seq;
        try {
          const result=await preview(a,b,pivot,data.fingerprint);
          if (tab.isDisposed) return;
          trace=decode(result.trace,Float32Array);
          draw();
          if (id!==seq) continue;
          ready=true; sync(); insert.disabled=false;
          status.textContent='Preview ready · original unchanged';
        } catch (e) {
          if (id!==seq) continue;
          status.textContent='Previous preview · '+e.message;
          retry.hidden=false;
        }
        break;
      }
      running=false;
    }
    const left=48, right=16;
    function indexAt(event) {
      const r=canvas.getBoundingClientRect();
      const f=clamp((event.clientX-r.left-left)/(r.width-left-right),0,1);
      const ppm=x[lo]+f*(x[hi]-x[lo]);
      let l=lo,h=hi;
      while (h-l>1) {const m=(l+h)>>1;if (x[m]>ppm) l=m;else h=m;}
      return x[l]-ppm<ppm-x[h]?l:h;
    }
    canvas.onpointerdown=e=>{
      if (e.button!==0) return;
      canvas.setPointerCapture(e.pointerId);
      drag=[indexAt(e),indexAt(e),e.clientX];
    };
    canvas.onpointermove=e=>{if (drag) {drag[1]=indexAt(e);draw();}};
    canvas.onpointercancel=()=>{drag=null;draw();};
    canvas.onpointerup=e=>{
      if (!drag) return;
      const [start,,px]=drag, end=indexAt(e); drag=null;
      if (Math.abs(e.clientX-px)>4) zoom((start+end)/2,Math.abs(start-end));
      else {
        // Re-express PHC0 at the new pivot while preserving the same correction.
        a=round(a+b*(end-pivot)/n); pivot=end; update();
      }
    };
    canvas.onwheel=e=>{
      e.preventDefault();
      const i=indexAt(e), scale=Math.exp(clamp(e.deltaY*.004,-.5,.5));
      zoom(i+((hi+lo)/2-i)*scale,(hi-lo)*scale);
    };
    overlay.onchange=()=>draw();
    function draw() {
      const w=canvas.clientWidth,h=canvas.clientHeight,dpr=window.devicePixelRatio || 1;
      if (w<100 || h<80) return;
      canvas.width=w*dpr; canvas.height=h*dpr;
      const c=canvas.getContext('2d'); c.scale(dpr,dpr);
      const width=w-left-right, bottom=h-36, top=18;
      const X=i=>left+width*(x[lo]-x[i])/(x[lo]-x[hi]);
      let max=0;
      for(let j=lo;j<=hi;j++) max=Math.max(max,Math.abs(original[j]),Math.abs(trace[j]));
      const Y=v=>top+(bottom-top)*(.5-.47*v*gain/(max||1));
      c.font='12px system-ui'; c.fillStyle='#455a70';c.textAlign='center';
      const ticks=Math.max(2,Math.floor(width/95));
      for(let j=0;j<=ticks;j++) {
        const xx=left+width*j/ticks;
        c.fillStyle='#e6edf2'; c.fillRect(xx,top,1,bottom-top);
        c.fillStyle='#455a70'; c.fillText((x[lo]+(x[hi]-x[lo])*j/ticks).toFixed(x[lo]-x[hi]<1?3:2),Math.min(w-25,xx),bottom+15);
      }
      c.fillText('Chemical shift (ppm)',left+width/2,h-3);
      c.fillText('0',left-14,Y(0)+4);
      c.font='10px system-ui';
      c.fillText((max/gain).toExponential(1),left/2,Y(max/gain)+3);
      c.fillText((-max/gain).toExponential(1),left/2,Y(-max/gain)+3);
      c.font='12px system-ui';
      c.fillStyle='#b9c9d6';c.fillRect(left,Y(0),width,1);
      c.save();c.beginPath();c.rect(left,top,width,bottom-top);c.clip();
      function path(values,color,weight) {
        c.beginPath();c.strokeStyle=color;c.lineWidth=weight;
        for(let i=lo;i<=hi;i++) c.lineTo(X(i),Y(values[i]));
        c.stroke();
      }
      if(overlay.checked) path(original,'#869ab0',1.6);
      path(trace,'#056bbc',1.8);
      if (drag) {c.fillStyle='#127ad42a';c.fillRect(X(drag[0]),top,X(drag[1])-X(drag[0]),bottom-top);}
      c.restore();
      if (pivot>=lo && pivot<=hi) {
        c.strokeStyle='#c55614'; c.setLineDash([4,3]); c.beginPath(); c.moveTo(X(pivot),top); c.lineTo(X(pivot),bottom); c.stroke();
        c.fillStyle='#a6450b'; c.fillText('Pivot',clamp(X(pivot),left,w-25),13);
      }
      sync();
    }
    const observer=new ResizeObserver(draw);observer.observe(canvas);
    content.disposed.connect(()=>observer.disconnect());
    status.textContent='Preview ready · original unchanged';
    zoom(data.peak,n/64);
  }).catch(e=>{status.textContent=e.message;});
}
