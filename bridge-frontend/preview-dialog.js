import {cellLabels} from './workflow-cells.js';
import {Dialog,showDialog} from '@jupyterlab/apputils';
import {Widget} from '@lumino/widgets';
import {element} from './assistant-home';

export async function reviewWorkflow(plan,missingOnly,title) {
  const body=new Widget({node:element('div','scpy-notebook-preview')});
  const rows=plan.rows;
  const names=cellLabels(plan.cells);
  const proposals=rows.filter(row=>!row.reason && !row.existing.length);
  const summary=element('p');
  const list=element('div','scpy-preview-list');
  const update=()=>{
    const count=proposals.filter(row=>row.selected).length;
    summary.textContent=title+' · '+count+' of '+proposals.length+' proposals selected. Existing cells stay unchanged. Nothing runs.';
  };
  const notes=element('label');
  const include=element('input');
  include.type='checkbox';
  include.onchange=()=>{
    for (const row of proposals) row.includeText=include.checked;
    render();
  };
  notes.append(include,' Include Markdown explanations');
  notes.hidden=!proposals.some(row=>row.code);
  body.node.append(summary,notes,list);
  const editor=(row,field)=>{
    const text=element('textarea');
    text.setAttribute('aria-label',row.label+(field==='code'?' code':' Markdown'));
    text.value=row[field];
    text.rows=Math.min(9,text.value.split('\n').length);
    text.spellcheck=false;
    text.wrap='off';
    text.oninput=()=>{row[field]=text.value;};
    return text;
  };
  const render=()=>{
    list.replaceChildren();
    const proposal=row=>{
      const section=element('section','scpy-preview-proposal');
      const heading=element('div','scpy-preview-heading');
      const label=element('label');
      if (!row.reason) {
        const check=element('input');
        check.type='checkbox';
        check.checked=row.selected;
        check.onchange=()=>{row.selected=check.checked;update();};
        label.append(check,' ');
      }
      label.append(row.label);
      heading.append(label);
      section.append(heading);
      if (row.reason) {
        section.append(element('p','',row.reason));
        if (row.code) section.append(element('pre','',row.code));
      } else {
        const group=rows.filter(r=>proposals.includes(r) && r.position===row.position);
        if (group.length>1) for (const delta of [-1,1]) {
          const move=element('button','scpy-quiet',delta<0?'↑':'↓');
          move.title=(delta<0?'Move up · ':'Move down · ')+row.label;
          const other=group[group.indexOf(row)+delta];
          move.disabled=!other;
          move.setAttribute('aria-label',move.title);
          move.onclick=()=>{
            const a=rows.indexOf(row), b=rows.indexOf(other);
            [rows[a],rows[b]]=[rows[b],rows[a]];
            render();
          };
          heading.append(move);
        }
        if (row.manual) section.append(element('p','','Markdown only · No code template'));
        if (row.manual || row.includeText) section.append(editor(row,'markdown'));
        if (!row.manual) section.append(editor(row,'code'));
      }
      list.append(section);
    };
    for(let i=0;i<=plan.cells.length;i++) {
      for (const row of rows) if (row.position===i) proposal(row);
      if (missingOnly || i===plan.cells.length) continue;
      const cell=plan.cells[i];
      const labels=rows.filter(r=>r.existing.some(e=>e.index===i)).map(r=>r.label);
      const section=element('section','scpy-preview-existing');
      section.append(element('strong','',[names[i],...labels].join(' · ')),
        element('pre','',cell.source || 'Empty cell'));
      list.append(section);
    }
    if (missingOnly && !list.childElementCount) list.append(element('p','','All workflow steps already have cells.'));
    update();
  };
  render();
  const buttons=[Dialog.cancelButton({label:proposals.length?'Cancel':'Close'})];
  if (proposals.length) buttons.push(Dialog.okButton({label:'Insert selected cells'}));
  const result=await showDialog({title:missingOnly?'Generate missing steps':'Preview notebook',body,buttons});
  return result.button.accept;
}
