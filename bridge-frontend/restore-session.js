// Look only for the first input in the current IPython session. Never execute
// code, read outputs or use saved notebook counts to infer a live session.
export function observeRestore(context,show) {
  let kernel,revision=0;
  const clear=()=>{ revision++; show(null); };
  const check=async()=>{
    clear();
    const ticket=revision;
    const target=kernel;
    const current=()=>ticket===revision && context.session?.kernel===target;
    if (!target || target.connectionStatus!=='connected') return;
    try {
      const info=await target.info;
      if (!current() || info?.language_info?.name?.toLowerCase()!=='python') return;
      const reply=await target.requestHistory({
        hist_access_type:'range',session:0,start:1,stop:2,raw:false,output:false
      });
      if (!current() || reply.content.status==='error' || reply.content.history?.length!==0 ||
          !reply.header.session) return;
      // The kernel process session changes on restart, even if its server ID stays the same.
      const key='scpy:restore-later:'+reply.header.session;
      try { if (sessionStorage.getItem(key)) return; } catch { /* Storage is optional. */ }
      show(()=>{
        if (!current()) return;
        try { sessionStorage.setItem(key,'1'); } catch { /* Keep dismissal in this view. */ }
        clear();
      });
    } catch { /* An unsupported history request should never block opening a notebook. */ }
  };
  const onMessage=(_,message)=>{
    if (message.header.msg_type==='execute_input') clear();
  };
  const onStatus=(_,status)=>{
    if (['restarting','autorestarting','dead'].includes(status)) clear();
  };
  const detach=()=>{
    kernel?.iopubMessage.disconnect(onMessage);
    kernel?.statusChanged.disconnect(onStatus);
    kernel?.connectionStatusChanged.disconnect(check);
    clear();
  };
  const bind=()=>{
    detach();
    kernel=context.session?.kernel;
    kernel?.iopubMessage.connect(onMessage);
    kernel?.statusChanged.connect(onStatus);
    kernel?.connectionStatusChanged.connect(check);
    void check();
  };
  context.kernelChanged.connect(bind);
  bind();
  return ()=>{ context.kernelChanged.disconnect(bind); detach(); };
}

// Desktop isolates local storage per workspace. Keep approval outside the
// notebook and invalidate it when switching modes, kernels or code.
export async function openingApproval(generation,study,kernel,cells) {
  if (!generation || !study.study_id || !kernel.name) return null;
  try {
    const key='scpy:approved:'+JSON.stringify([study.study_id,study.notebook]);
    const input=JSON.stringify([generation,study.study_id,study.notebook,kernel.name,
      cells.filter(c=>c.type==='code').map(c=>c.source)]);
    const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(input));
    const hash=Array.from(new Uint8Array(digest)).join('.');
    const approved=localStorage.getItem(key)===hash;
    if (!approved) localStorage.removeItem(key);
    return {approved,remember:()=>localStorage.setItem(key,hash)};
  } catch { return null; }
}
