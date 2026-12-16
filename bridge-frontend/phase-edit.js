// The Python AST uses UTF-8 byte columns. Work on bytes so preceding accents
// and non-BMP characters cannot move an edit onto another argument.
export function phaseEdit(source,phase,values,initialPivot) {
  const bytes=new TextEncoder().encode(source);
  const lines=[0];
  bytes.forEach((v,i)=>{if (v===10) lines.push(i+1);});
  const offset=([line,column])=>lines[line-1]+column;
  const text=(a,b)=>new TextDecoder('utf-8',{fatal:true}).decode(bytes.slice(a,b));
  const start=offset(phase.start), end=offset(phase.end), insert=offset(phase.insert);
  if (!(start<insert && insert<end && text(end-1,end)===')')) throw Error('Reopen the phase cell.');
  const patches=[], missing=[];
  for (const key of ['phc0','phc1','pivot']) {
    const value=values[key], span=phase.spans[key];
    if (!Number.isFinite(value)) throw Error('Check the phase settings.');
    if (span) {
      if (value!==phase.values[key]) patches.push([offset(span),offset([span[0],span[2]]),String(value)]);
    } else if (key==='pivot' ? value!==initialPivot || (!phase.values.phc1 && values.phc1!==0) : value!==0) missing.push(key+'='+value);
  }
  if (missing.length) {
    const hasKeywords=Object.keys(phase.spans).length>0;
    const prefix=phase.functional && !hasKeywords && !text(start,insert).replace(/#.*$/gm,'').trimEnd().endsWith(',')?', ':'';
    patches.push([insert,insert,prefix+missing.join(', ')+(hasKeywords?', ':'')]);
  }
  let call='', cursor=start;
  for (const [from,to,value] of patches.sort((a,b)=>a[0]-b[0])) {
    if (!(cursor<=from && from<=to && to<end)) throw Error('Reopen the phase cell.');
    call+=text(cursor,from)+value;
    cursor=to;
  }
  call+=text(cursor,end);
  return {call,proposal:text(0,start)+call+text(end,bytes.length)};
}
