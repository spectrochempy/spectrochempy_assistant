import {Dialog, showDialog} from '@jupyterlab/apputils';
import {Widget} from '@lumino/widgets';
import {element} from './assistant-home';

// Keep browsing separate from selecting a source. The study can be linked
// outside Jupyter's root and the default can change while a study stays open.
export async function chooseData(study, list) {
  const body = new Widget({node:element('div','scpy-data-picker')});
  const bar = element('div');
  const locations = [['study','Study data'],['default','Default folder']].map(([key,label])=>{
    const button = element('button','',label);
    button.onclick = ()=>load(key,[]);
    bar.appendChild(button);
    return {key,button};
  });
  const up = element('button','','↑ Up');
  bar.appendChild(up);
  const path = element('p');
  const entries = element('select');
  entries.setAttribute('aria-label','Data files and folders');
  entries.size = 10;
  const open = element('button','','Open folder');
  const more = element('button','','Show more');
  more.hidden = true;
  const message = element('p');
  message.setAttribute('role','status');
  body.node.append(bar,path,entries,open,more,message);
  let current, version=0;
  async function load(location, parts, offset=0) {
    const id = ++version;
    const previous = offset ? current.result.entries : [];
    current = null;
    more.hidden = true;
    for (const {key,button} of locations) button.setAttribute('aria-pressed',String(key===location));
    entries.replaceChildren();
    open.disabled = up.disabled = true;
    path.textContent = '';
    message.textContent = 'Reading folder…';
    try {
      const result = await list({study:study.folder,location,parts,offset});
      if (body.isDisposed || version!==id) return;
      result.entries = previous.concat(result.entries);
      more.hidden = !result.truncated;
      current = {location,parts,result};
      path.textContent = result.path;
      up.disabled = !parts.length;
      for (const item of result.entries) {
        entries.appendChild(new Option(item.name+(item.directory ? '/' : ''),item.name));
      }
      entries.selectedIndex = -1;
      if (offset) entries.scrollTop = offset * entries.options[0].offsetHeight;
      message.textContent = result.truncated ? 'More entries available.' :
        result.entries.length ? 'Select a file or acquisition folder. Double-click a folder to open it.' : 'This folder is empty.';
    } catch (error) {
      if (!body.isDisposed && version===id) message.textContent = error.message;
    }
  }
  more.onclick = ()=>load(current.location,current.parts,current.result.entries.length);
  up.onclick = ()=>load(current.location,current.parts.slice(0,-1));
  entries.onchange = ()=>{open.disabled = !current?.result.entries[entries.selectedIndex]?.directory;};
  open.onclick = ()=>load(current.location,[...current.parts,entries.value]);
  entries.ondblclick = ()=>{if (!open.disabled) open.click();};
  body.getValue = ()=>{
    if (!current || entries.selectedIndex<0) return null;
    if (current.location==='study' && study.data) return [study.data,...current.parts,entries.value].join('/');
    return current.result.path.replace(/[\\/]$/,'')+'/'+entries.value;
  };
  void load(study.data_available===false?'default':'study',[]);
  const answer = await showDialog({title:'Browse data',body,
    buttons:[Dialog.cancelButton(),Dialog.okButton({label:'Select'})]});
  if (!answer.button.accept) return null;
  if (!answer.value) throw new Error('Choose a file or acquisition folder before selecting.');
  return answer.value;
}
