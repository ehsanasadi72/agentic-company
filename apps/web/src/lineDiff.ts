export type DiffLine = {kind:'context'|'add'|'remove'; text:string; before:number|null; after:number|null};
export function lineDiff(original:string,replacement:string): {lines:DiffLine[]; grouped:boolean} {
  const a=original.split('\n'),b=replacement.split('\n'),lines:DiffLine[]=[];let i=0,j=0;
  function emit(kind:DiffLine['kind']) { lines.push({kind,text:kind==='add'?b[j]:a[i],before:kind==='add'?null:i+1,after:kind==='remove'?null:j+1});if(kind!=='add')i++;if(kind!=='remove')j++; }
  if(a.length*b.length>2_000_000){while(i<a.length&&j<b.length&&a[i]===b[j])emit('context');let tail=0;while(a.length-tail>i&&b.length-tail>j&&a[a.length-1-tail]===b[b.length-1-tail])tail++;
    while(i<a.length-tail)emit('remove');while(j<b.length-tail)emit('add');while(i<a.length)emit('context');return{lines,grouped:true};}
  const width=b.length+1,dp=new Uint32Array((a.length+1)*width);
  for(let x=a.length-1;x>=0;x--)for(let y=b.length-1;y>=0;y--)dp[x*width+y]=a[x]===b[y]?dp[(x+1)*width+y+1]+1:Math.max(dp[(x+1)*width+y],dp[x*width+y+1]);
  while(i<a.length||j<b.length){if(i<a.length&&j<b.length&&a[i]===b[j])emit('context');else if(j<b.length&&(i===a.length||dp[i*width+j+1]>dp[(i+1)*width+j]))emit('add');else emit('remove');}
  return{lines,grouped:false};
}
