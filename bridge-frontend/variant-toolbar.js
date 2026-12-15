import {LabIcon} from '@jupyterlab/ui-components';
import {Menu} from '@lumino/widgets';

const command='scpy-assistant:cell-variants';
const icon=edited=>new LabIcon({
  name:command+(edited?'-edited':''),
  svgstr:`<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
    <g fill="none" stroke="${edited?'#e77b13':'currentColor'}" stroke-linecap="round" stroke-width="2.2">
      <path d="M6 8v8m0-1c0-5 11 0 11-7"/>
      <circle cx="6" cy="5" r="2.5"/><circle cx="17" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/>
    </g></svg>`
});
const normal=icon(false),changed=icon(true);

export function registerVariantToolbar(commands,current,perform) {
  const menu=new Menu({commands});
  menu.addClass('jp-Menu');
  let selection;
  menu.aboutToClose.connect(()=>{
    const closing=selection;
    queueMicrotask(()=>{if (closing===selection) selection=null;});
  });
  for (const [action,label] of Object.entries({
    edit:'Try a variant…',run:'Run as new variant…',compare:'Compare changes…',
    restore:'Restore previous code…',history:'Variant history…'
  })) {
    commands.addCommand(command+'-'+action,{
      label,
      execute:()=>{
        const live=current();
        if (!live?.enabled || live.cell!==selection?.cell || live.study!==selection.study ||
            live.source!==selection.source || live.previous!==selection.previous) return;
        return perform(action,live);
      }
    });
  }
  commands.addCommand(command,{
    label:'',
    caption:()=>current()?.edited?'Code variants · Edited':'Code variants',
    icon:()=>current()?.edited?changed:normal,
    isVisible:()=>!!current(),
    isEnabled:()=>!!current()?.enabled,
    execute:()=>{
      selection=current();
      if (!selection?.enabled) return;
      const node=selection.notebook.activeCell.node;
      const button=node.querySelector('[data-command="'+command+'"]');
      const rect=(button || node).getBoundingClientRect();
      menu.clearItems();
      const actions=selection.edited?['run','compare','restore','edit']:['edit'];
      for (const action of [...actions,'history']) menu.addItem({command:command+'-'+action});
      menu.open(rect.left,rect.bottom);
    }
  });
  const organize='scpy-assistant:organize-cell';
  commands.addCommand(organize,{
    label:'',
    caption:'Organize cell…',
    icon:new LabIcon({
      name:organize,
      svgstr:`<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
        <g fill="none" stroke="currentColor" stroke-width="1.8">
          <rect x="4" y="3" width="16" height="6" rx="1"/>
          <path d="M2 12h20" stroke-dasharray="3 2"/>
          <rect x="4" y="15" width="16" height="6" rx="1"/>
        </g></svg>`
    }),
    isVisible:()=>!!current(),
    isEnabled:()=>!!current()?.enabled,
    execute:()=>{
      const live=current();
      if (live?.enabled) return perform('organize',live);
    }
  });
  return ()=>{
    commands.notifyCommandChanged(command);
    commands.notifyCommandChanged(organize);
  };
}
