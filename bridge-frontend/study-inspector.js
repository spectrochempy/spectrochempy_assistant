import {fftHelp,shortTransform,zoomCalls} from './fft-help.js';
import {inspectApi} from './api-help.js';
import {Widget} from '@lumino/widgets';
import {element as el} from './assistant-home.js';
import {cellMessages,csvRecordedShape,curveWarning,diagnostics,failedNames,plotTitle,resultLines,stepFacts,stepLocations} from './step-context.js';

function apiLookupView(parent,data,line) {
  const provenance=[data.versions?.spectrochempy && 'SpectroChemPy '+data.versions.spectrochempy,
    data.versions?.['spectrochempy-nmr'] && 'NMR '+data.versions['spectrochempy-nmr'],
    data.jedi_available===false && (data.target==='scp' || data.target?.startsWith('scp.')) && 'Jedi unavailable',
    data.python && 'Python '+data.python,
    data.kernel_python].filter(Boolean).join(' · ');
  if (provenance) line(parent,provenance,'scpy-source');
  if (data.static_error) line(parent,data.static_error,'scpy-warning');
  if (data.runtime_note) line(parent,data.runtime_note,'scpy-source');
  if (data.candidate_members?.length) {
    line(parent,'Candidate members · '+(data.member_count ?? data.candidate_members.length)+(data.more?' (first 20)':''));
    parent.append(el('pre','',data.candidate_members.join('\n')));
  } else if (data.candidate_members) line(parent,'No public candidate for this name or filter.');
  for (const entry of data.entries || []) {
    const block=el('div','');
    block.append(el('strong','',entry.symbol));
    if (entry.origin) block.append(el('span','scpy-source',' · '+entry.origin));
    for (const signature of entry.signatures || []) block.append(el('pre','',signature));
    if (entry.summary) line(block,entry.summary);
    if (entry.parameter) line(block,entry.parameter,'scpy-source');
    parent.append(block);
  }
  if (!data.entries?.length && !data.candidate_members?.length) line(parent,'No match. Check the name or list members.');
  for (const limit of data.limits || []) line(parent,limit,'scpy-source');
}

function excerptText(text) {
  return text.replace(/\[([^\]\n]{1,200})\]\([^\n)]*\)/g,'$1').replaceAll('**','').replaceAll('\x60','');
}

const guides={
  EFA:['Evolving factor analysis','EFA follows changes in the number of factors along an ordered series. Its profiles can initialize MCR-ALS. Check the acquisition order and the chosen number of components.','initialization'],
  MCRALS:['Multivariate curve resolution','MCR-ALS alternately estimates profiles C and spectra St so that C × St approximates X. Rows of X are acquisitions. Columns are spectral channels. Compare fits on the same input and check convergence separately from reconstruction error.','mcr_als'],
  ActionMassKinetics:['Kinetic model','Integrate the reaction model on the experiment’s acquisition coordinate and check its time units.','mcr_kinetics'],
  PCA:['Principal component analysis','PCA summarizes variation in scores and loadings. Inspect explained variance and residuals before choosing the number of components.','pca'],
  PLS:['Partial least squares','PLS relates predictors to responses. Check sample alignment and assess predictions on independent samples.','pls']
};

function documentation(parent,title,path) {
  const link=el('a','',title+' ↗');
  link.href='https://www.spectrochempy.fr/latest/userguide/'+path+'.html';
  link.target='_blank'; link.rel='noopener noreferrer';
  parent.append(link);
}

export function studyInspector(app,restorer,icon,shortcut,actions) {
  const panel=new Widget({node:el('section','scpy-inspector')});
  panel.id='scpy-study-inspector';
  panel.title.icon=icon;
  panel.title.caption='Study help and results';
  panel.node.setAttribute('aria-label',panel.title.caption);
  const tabs=el('div','scpy-inspector-tabs'), body=el('div','scpy-inspector-body');
  panel.node.append(tabs,body);
  let current, tab='Help', opened=false, restored=false, showing=false;
  let lastJournal, lastCount, csvCheck;
  const preference='scpy.inspector.closed';
  function remember(closed) {
    try { localStorage.setItem(preference,String(closed)); } catch {}
  }
  panel.onAfterShow=()=>{showing=true; if (restored) remember(false); render();};
  panel.onAfterHide=()=>{if (showing && restored) remember(true); showing=false;};
  restorer.add(panel,'scpy-assistant:inspector');
  app.shell.add(panel,'right',{rank:600});
  shortcut.onclick=()=>{
    if (app.shell.isSideTabBarVisible?.('right')===false) app.shell.toggleSideTabBarVisibility('right');
    app.shell.activateById(panel.id);
  };
  function reveal() {
    if (!restored || opened || !current?.scan) return;
    opened=true;
    try { if (localStorage.getItem(preference)==='true') return; } catch {}
    app.shell.activateById(panel.id);
  }
  app.restored.then(()=>{restored=true; reveal();});
  for (const name of ['Help','Results','Journal','History']) {
    const button=el('button','',name);
    button.onclick=()=>{lastJournal=lastCount=null; tab=name; body.scrollTop=0; render();};
    tabs.append(button);
  }
  function render() {
    for (const b of tabs.children) b.setAttribute('aria-pressed',String(b.textContent===tab));
    const page=el('div','');
    body.replaceChildren(page);
    const line=(parent,text,style='')=>parent.append(el('div',style,text));
    function section(title) {
      const card=el('section','');
      card.append(el('h3','',title));
      page.append(card);
      return card;
    }
    if (!current) return line(page,'Open a study to get started.');
    const {study,scan,labels,notebook,locked}=current;
    function button(parent,title,fn,disabled=false) {
      const b=el('button','',title);
      b.disabled=locked || disabled;
      b.onclick=fn;
      parent.append(b);
    }
    const project=()=>button(page,'View project',actions.project);
    if (tab==='Journal') {
      const card=section('Study notes');
      button(card,'Edit study notes',actions.notes);
      const text=el('div','scpy-notes','Loading notes…');
      card.append(text);
      if (showing) (lastJournal ??= actions.readNotes(study)).then(value=>{
        text.textContent=excerptText(value.slice(0,4000)) || 'No notes yet.';
        if (value.length>4000) text.textContent+='\n…';
      }).catch(()=>text.textContent='Open study notes to read this document.');
      project();
      return;
    }
    if (!scan) return line(page,'Select the study notebook to see its analysis.');
    if (tab==='History') {
      const runs=section('Notebook runs');
      line(runs,'Automatic history keeps recent code and displays. Save important datasets to Project to keep them.');
      const count=el('div','','Loading history…');
      runs.append(count);
      if (showing) (lastCount ??= actions.count(study)).then(n=>count.textContent=n+(n===1?' saved run':' saved runs'))
        .catch(()=>count.textContent='Run count unavailable.');
      button(runs,'Compare notebook runs…',actions.compare);
      button(runs,'Notebook history…',actions.history);
      const saved=section('Project');
      line(saved,(study.project?.trials?.length || 0)+' saved trials');
      line(saved,(study.project?.decisions?.length || 0)+' decisions');
      project();
      return;
    }
    const {cells,evidence,analysis}=scan;
    const fits=analysis?.fits || [], operations=analysis?.operations || [];
    const calls=i=>operations.find(op=>op.index===i)?.details || [];
    const jump=(parent,i,label=labels[i])=>button(parent,label,()=>actions.show(study,cells[i].id));
    const recorded=i=>evidence.get(cells[i].id)==='Run recorded';
    const model=i=>notebook.model.cells.get(i);
    const pending=scan.remaining[0];
    const failed=i=>evidence.get(cells[i]?.id)==='Error';
    const failure=failed(notebook.activeCellIndex)?notebook.activeCellIndex:scan.remaining.find(failed);
    let shortInput;
    if (failure!==undefined) {
      const card=section(labels[failure]+' · Execution failed');
      const {error}=cellMessages(model(failure));
      shortInput=shortTransform(error);
      if (shortInput) {
        const {requested,available,dimension,operation}=shortInput;
        const fmt=n=>n.toLocaleString('en-US');
        line(card,(operation==='FFT'?'FFT':'Zero filling')+' · '+dimension+' axis');
        line(card,fmt(requested)+' requested · '+fmt(available)+' available','scpy-warning');
        line(card,'To keep every point, use size='+available+' or larger. Zero filling only adds points.');
        line(card,'For a shorter signal, explicitly slice the input first. This discards data.');
      } else if (error) line(card,error);
      const names=failedNames(model(failure),analysis?.assignments?.[failure]);
      line(card,names.length?
        names.join(', ')+' may still hold values from an earlier run.':
        'Variables assigned in this cell may still hold earlier values.','scpy-warning');
      line(card,'Correct the error and rerun this cell and the following cells before using their results.');
      jump(card,failure,'Inspect failed cell');
    } else if (pending!==undefined) {
      const start=section('Update results');
      line(start,labels[pending]+' · '+evidence.get(cells[pending].id));
      line(start,'Run the notebook to fill in missing results and refresh later cells.');
      button(start,'Run notebook…',actions.run,scan.remaining.some(i=>evidence.get(cells[i].id)==='Running'));
    }
    for (const op of operations) {
      for (const call of op.details || []) {
        if (call.phase_label) {
          const {variable,angle,label}=call.phase_label;
          const card=section(labels[op.index]+' · Check phase label');
          line(card,variable+' uses phc0='+angle+'°, but the legend says '+label+'°.','scpy-warning');
          line(card,'Check the legend and the phase correction before comparing spectra.');
          jump(card,op.index,'Inspect plot code · line '+call.start);
        }
        if (!call.duplicate_curve) continue;
        const card=section(labels[op.index]+' · Check plot inputs');
        line(card,curveWarning(call.duplicate_curve,cells[op.index].source),'scpy-warning');
        line(card,'If you intended to compare two results, check the dataset list in plot_multiple.');
        jump(card,op.index,'Inspect plot code · line '+call.start);
      }
    }
    if (tab==='Help') {
      const i=notebook.activeCellIndex;
      const csvReaders=calls(i).filter(call=>call.csv_reader);
      if (csvReaders.length) {
        const card=section('Check CSV import');
        const actual=recorded(i) && csvReaders.some(call=>call.csv_display) && csvRecordedShape(model(i));
        if (actual) {
          line(card,`Recorded shape (y × x) · ${actual[0]} × ${actual[1]}`);
          if (csvCheck?.model!==model(i) || csvCheck.source!==cells[i].source) {
            csvCheck={model:model(i),source:cells[i].source,expected:['','']};
          }
          const {expected}=csvCheck;
          const comparison=el('div','');
          comparison.setAttribute('role','status');
          const compare=()=>{
            const dimensions=expected.map(Number);
            const ready=dimensions.every(n=>Number.isSafeInteger(n) && n>0);
            const matches=ready && dimensions.every((n,axis)=>n===actual[axis]);
            comparison.className=ready && !matches?'scpy-warning':'scpy-source';
            comparison.textContent=ready ? (matches ? 'The counts match. Check the axis values and units.' :
              `Expected ${dimensions.join(' × ')}. Check the layout before using the data.`) : '';
          };
          for (const [axis,title] of ['Expected spectra (y)','Expected points per spectrum (x)'].entries()) {
            const label=el('label','scpy-csv-dimension');
            const input=el('input','');
            input.type='number'; input.min='1'; input.step='1'; input.value=expected[axis];
            input.oninput=()=>{expected[axis]=input.value; compare();};
            label.append(el('div','',title),input);
            card.append(label);
          }
          compare();
          card.append(comparison);
        } else {
          line(card,'To compare counts, display the imported NDDataset directly in this cell and run it.');
        }
        line(card,'Compare y with the number of spectra and x with the number of spectral points in the source. Check x values, order and units, and check acquisition labels or times against the file.');
        line(card,'The default xy layout reads one signal. For a table with x in the first column and one spectrum per remaining column, use layout="columns". If the file stores one spectrum per row, transpose the table and keep the original x and acquisition coordinates.');
        documentation(card,'CSV layouts and examples','importexport/readers');
      }
      if (calls(i).some(call=>call.plot_real_projection)) {
        const card=section('Optional plot simplification');
        line(card,'If the objects before .real are 1D NDDataset instances and you want to display their real component, you can pass those datasets directly. plot_multiple displays the real component by default.');
      }
      for (const call of zoomCalls(operations,notebook.activeCellIndex)) {
        const card=section('Zoom in on a peak · line '+call.start);
        line(card,'Add xlim=(left, right) to '+call.name+' to zoom without cropping the spectrum. Keep the ppm axis order.');
        const ref=call.zoom_reference;
        const answer=el('div','');
        const suggest=el('button','','Suggest limits from '+ref);
        suggest.title='Read the strongest absolute intensity from the current kernel. No cells are changed.';
        suggest.disabled=locked;
        suggest.onclick=async()=>{
          suggest.disabled=true;
          answer.textContent='Checking the current spectrum…';
          try {
            const {peak,limits}=await actions.limits(study,notebook,ref);
            answer.replaceChildren();
            line(answer,'Largest absolute intensity in '+ref+' at '+peak+' ppm. Adjust the window as needed.');
            answer.append(el('pre','','xlim=('+limits.join(', ')+'),'));
          } catch (e) { answer.textContent=e.message; }
          finally { suggest.disabled=locked; }
        };
        card.append(suggest,answer);
      }
      const phases=calls(i).filter(c=>c.phase_input);
      if (phases.length) {
        const card=section(labels[i]+' · Adjust phase');
        line(card,'Preview the current input spectrum using the settings in this cell.');
        for (const call of phases) {
          const {source,values}=call.phase_input;
          const title=(call.output || source+'.pk')+' · line '+call.start;
          button(card,'Open phase tool · '+title,()=>actions.phase(study,notebook,cells[i],source,call));
          line(card,'PHC0 '+(values.phc0??0)+'° · PHC1 '+(values.phc1??0)+'°'+
            (values.pivot===undefined?'':' · pivot '+values.pivot),'scpy-source');
        }
      } else if (calls(i).some(c=>c.name.endsWith('.pk'))) {
        line(section('Phase settings'),'Use literal phase angles and a sample index to resume a correction. Opening the FFT starts a new adjustment.');
      }
      if (!phases.length) for (const op of operations) {
        const fft=op.details?.find(c=>c.output && /(^|\.)fft$/.test(c.name));
        if (!fft || !/^[A-Za-z_]\w{0,62}$/.test(fft.output)) continue;
        const card=section('1D phasing · '+fft.output);
        line(card,'Preview a complex 1D ppm spectrum with the notebook kernel. The source stays unchanged.');
        button(card,'Open phase tool…',()=>actions.phase(study,notebook,cells[op.index],fft.output),!recorded(op.index));
        if (!recorded(op.index)) line(card,'Run '+labels[op.index]+' first.');
      }
      if (cells[i]?.type==='code') {
        const {warnings}=cellMessages(model(i));
        if (warnings.length) {
          const card=section(labels[i]+' · Warnings');
          for (const warning of warnings) line(card,warning);
          line(card,'Check the cell output for details.','scpy-source');
        }
      }
      const location=stepLocations(cells)([cells[i]?.id]);
      if (location) {
        const md=cells.slice(0,i+1).reverse().find(c=>c.type==='markdown');
        const excerpt=md?.source.split('\n').filter(l=>!l.startsWith('#')).join(' ').trim();
        const facts=cells[i].type==='code'?stepFacts(calls(i),cells[i].source):[];
        const card=(location.section || excerpt || facts.length)?section(location.section || labels[i]):null;
        if (excerpt) {
          const note=excerptText(excerpt);
          line(card,note.length>250?note.slice(0,249)+'…':note,'scpy-excerpt');
        }
        if (card && cells[i].type==='code') {
          if (location.section) line(card,labels[i],'scpy-source');
          for (const [label,value] of facts) line(card,(failed(i) && label==='Output'?'Assignment in code':label)+' · '+value);
        }
      }
      const fft=fftHelp(scan,i,notebook.model.cells);
      if (fft) {
        const {input,limit,selected,result,target,source,output,parent,requested}=fft;
        const fmt=n=>n.toLocaleString('en-US');
        const grid=result || requested || selected;
        if (!(shortInput && i===failure) && requested && selected && requested<selected) {
          const card=section('FFT size');
          line(card,fmt(requested)+' requested · '+fmt(selected)+' available','scpy-warning');
          line(card,'Zero filling can only add points. Choose a size at least as large as the input to keep the full signal.');
          jump(card,parent,'Inspect '+source+' · '+labels[parent]);
        }
        if (limit) {
          const card=section('FFT input');
          if (input && selected<input) {
            line(card,fmt(input-selected)+' points omitted','scpy-warning');
            line(card,'The slice keeps the first '+fmt(selected)+' of '+fmt(input)+' recorded points. Check whether truncation is intentional.');
          } else if (input) {
            line(card,'The slice keeps all '+fmt(input)+' points. Slicing cannot add zeros.');
          } else line(card,'The slice keeps at most '+fmt(limit)+' points. Display the input to check its length.');
          jump(card,parent,'Inspect '+source+' · '+labels[parent]);
        }
        if (target && target!==grid) {
          const card=section('Check the notebook text');
          line(card,'The preceding text mentions a grid of '+fmt(target)+' points.');
          if (result) line(card,'Recorded spectrum · '+fmt(result)+' points','scpy-warning');
          else if (requested) line(card,'Requested in code · '+fmt(requested)+' points');
          else if (selected) line(card,'Expected from this code · '+fmt(selected)+' points. Rerun to verify.');
          else line(card,'Run the notebook to check the output size.');
          jump(card,i-1,'Review Markdown');
        }
        const card=section('NMR processing');
        line(card,'For a 1D FID, consider scp.nmr.Experiment. It checks the data domain before processing. A direct FFT is also valid for prepared samples.');
        if (input && target && target>input && target<=1048576 && target!==grid) {
          line(card,'To keep the full acquisition and zero-fill before comparing phases, review this example. Zero filling refines the grid without adding resolution.');
          card.append(el('pre','',output+' = scp.nmr.Experiment('+source+').process(\n    size='+target+', phase=None\n)'));
        }
        const link=el('a','','1D processing tutorial ↗');
        link.href='https://nmr.spectrochempy.fr/latest/userguide/processing_1d.html';
        link.target='_blank'; link.rel='noopener noreferrer';
        card.append(link);
      }
      const methods=new Set(fits.map(f=>f.method));
      const kineticFit=fits.some(fit=>fit.kinetic_constraint);
      if (kineticFit || operations.some(op=>op.details?.some(c=>c.kinetic_model))) methods.add('ActionMassKinetics');
      for (const op of operations.filter(o=>o.details?.some(c=>c.coordinate_factory))) {
        const card=section('SpectroChemPy API suggestion');
        line(card,'Consider scp.Coord.linspace(…) in place of scp.Coord(np.linspace(…)). Set units and title directly on the coordinate. Check the generated values and units.');
        jump(card,op.index);
      }
      const focus=calls(i).some(c=>c.kinetic_model)?'ActionMassKinetics':
        fits.find(f=>f.index===i || f.constructor===i || f.inspect.includes(i))?.method;
      for (const method of new Set([focus,...methods])) {
        if (!Object.hasOwn(guides,method)) continue;
        const [title,description,path]=guides[method];
        const card=section(method+' · '+title);
        line(card,description);
        if (method==='MCRALS') {
          line(card,'Check that C0 has shape (acquisitions, components) and St0 has shape (components, channels). Use the same acquisition order and spectral grid as X. With both estimates, pass (C0, St0) to fit.');
        }
        if (method==='ActionMassKinetics' && kineticFit) {
          line(card,'When using a kinetic constraint, ModelProfile("C", …) applies it to selected concentration components. Match their order to the modeled species.');
          line(card,'The tutorial uses mcr_2 for its constrained fit. After running that example, read the retained callback output to compare the fitted rates with the starting values.');
          card.append(el('pre','','opt = mcr_2.extraOutputGetConc[-1]\nrates = opt["x"]\noptimizer_succeeded = opt["success"]\nals_converged = mcr_2.result.diagnostics["converged"]\nscp.Meta(rates=rates.tolist(),\n         optimizer_succeeded=optimizer_succeeded,\n         als_converged=als_converged)'));
        }
        documentation(card,'Open tutorial','analysis/'+path);
      }
      const api=section('Look up the installed API');
      line(api,'Search a SpectroChemPy name in this study kernel. Read-only: no cell runs and no notebook changes.','scpy-source');
      const apiName=el('input',''); apiName.type='search'; apiName.placeholder='scp.nmr or dataset.fft';
      apiName.setAttribute('aria-label','SpectroChemPy name');
      const apiParameter=el('input',''); apiParameter.placeholder='Parameter, e.g. size';
      apiParameter.setAttribute('aria-label','Parameter name'); apiParameter.title='Used by Look up';
      const apiFilter=el('input',''); apiFilter.placeholder='Filter members (optional)';
      apiFilter.setAttribute('aria-label','Member filter'); apiFilter.title='Used by List members';
      const apiAnswer=el('div',''); apiAnswer.setAttribute('role','status'); apiAnswer.setAttribute('aria-live','polite');
      const apiLookup=el('button','','Look up'), apiMembers=el('button','','List members');
      apiLookup.disabled=apiMembers.disabled=locked;
      const runApi=async listMembers=>{
        const target=apiName.value.trim();
        if (!target) { apiAnswer.textContent='Enter a name such as scp.nmr or dataset.fft.'; return; }
        apiLookup.disabled=apiMembers.disabled=true;
        apiAnswer.textContent='Looking up…';
        try {
          const data=await actions.api(study,notebook,{target,
            members:listMembers?apiFilter.value.trim():undefined,
            parameter:listMembers?undefined:(apiParameter.value.trim()||undefined)});
          apiAnswer.replaceChildren();
          apiLookupView(apiAnswer,data,line);
        } catch (e) { apiAnswer.textContent=e.message; }
        finally { apiLookup.disabled=apiMembers.disabled=locked; }
      };
      apiLookup.onclick=()=>runApi(false);
      apiMembers.onclick=()=>runApi(true);
      const nameRow=el('div','scpy-api-row'), parameterRow=el('div','scpy-api-row');
      const memberRow=el('div','scpy-api-row');
      nameRow.append(apiName,apiLookup);
      parameterRow.append(apiParameter);
      memberRow.append(apiFilter,apiMembers);
      const apiFields=el('div','scpy-api-lookup');
      apiFields.append(nameRow,parameterRow,memberRow);
      api.append(apiFields,apiAnswer);
      return;
    }
    line(page,'Notebook outputs · current kernel state unverified','scpy-source');
    const summarized=new Set();
    const mcr=fits.filter(f=>f.method==='MCRALS');
    if (mcr.length) {
      const card=section('MCR-ALS fits');
      const table=el('table','');
      const head=table.createTHead().insertRow();
      for (const label of ['Fit','Error','ALS']) head.append(el('th','',label));
      const rows=table.createTBody();
      for (const f of mcr) {
        const row=rows.insertRow();
        jump(row.insertCell(),f.index,f.variable || labels[f.index]);
        const source=cells[f.index].source.trim().split('\n').at(-1).trim();
        const d=recorded(f.index) && f.variable && source===f.variable+'.result'?diagnostics(model(f.index)):{};
        row.insertCell().textContent=d.reconstruction_error===undefined?'—':(100*d.reconstruction_error).toPrecision(4)+'%';
        if (d.converged!==undefined) summarized.add(f.index);
        const state=row.insertCell();
        state.textContent=d.converged===undefined?'—':d.converged?'Reached':'Not reached';
        if (d.converged===false) state.className='scpy-warning';
        const detail=rows.insertRow().insertCell();
        detail.colSpan=3;
        const fit=calls(f.index).find(c=>c.name===f.variable+'.fit');
        const ctor=calls(f.constructor).find(c=>c.output===f.variable);
        line(detail,[fit?.arguments,ctor?.constraints?.join(', '),d.n_iter && d.n_iter+' iterations',
          d.returned_iteration && 'returned '+d.returned_iteration,
          ...(summarized.has(f.index)?resultLines(model(f.index),source).slice(1):[])].filter(Boolean).join(' · '),'scpy-source');
      }
      card.append(table);
      line(card,'Relative reconstruction error. Compare only equivalent inputs. A dash means no current diagnostic was found.');
    }
    const locate=stepLocations(cells);
    let count=summarized.size;
    const displays=el('div','');
    for (const [i,c] of cells.entries()) {
      if (c.type!=='code' || !recorded(i) || summarized.has(i)) continue;
      const lines=resultLines(model(i),c.source);
      if (!lines.length) continue;
      count++;
      const card=section(locate([c.id])?.section || labels[i]);
      if (!lines.some(text=>text.startsWith('Optimizer ·'))) displays.append(card);
      for (const text of lines) line(card,text,text.endsWith('· Not reached') || text.endsWith('· Failed')?'scpy-warning':
        text.endsWith('· Succeeded')?'scpy-success':'');
      jump(card,i);
    }
    page.append(displays);
    if (!count && pending===undefined) line(page,'No recognized dataset or diagnostic display. Inspect the notebook outputs.');
    for (const op of operations) for (const call of op.details || []) {
      const title=plotTitle(call,cells[op.index].source);
      if (title && recorded(op.index)) jump(page,op.index,title);
    }
    button(page,'Save to Project…',()=>actions.save(study));
    project();
  }
  return value=>{
    if (value?.study!==current?.study || value?.notebook!==current?.notebook) {
      lastJournal=lastCount=null;
      body.scrollTop=0;
    }
    if (value?.runQueue!==current?.runQueue) lastCount=null;
    current=value;
    reveal();
    if (showing) render();
  };
}
