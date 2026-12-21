// Background preferences never contain display geometry, brightness or sensors.
const clone=value=>structuredClone(value),key=value=>JSON.stringify(value);
const finite=(n,lo,hi)=>typeof n==='number'&&Number.isFinite(n)&&n>=lo&&n<=hi;
const ident=s=>typeof s==='string'&&/^[a-z0-9][a-z0-9-]{0,59}$/.test(s);
const sha=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
export function newShow(id,name='My show'){return{id,name,items:[],shuffle:false,repeat:true,transition:'dissolve',transitionSeconds:1.2,fit:'crop',panZoom:true,dim:15};}
export function validateShow(show){
 const keys=['id','name','items','shuffle','repeat','transition','transitionSeconds','fit','panZoom','dim'];
 if(!show||Object.keys(show).sort().join()!==keys.sort().join()||!ident(show.id)||typeof show.name!=='string'||!show.name.trim()||show.name.length>80||/[\u0000-\u001f]/.test(show.name))throw Error('Enter a show name (1–80 characters).');
 if(['shuffle','repeat','panZoom'].some(k=>typeof show[k]!=='boolean')||!['cut','dissolve','slide'].includes(show.transition)||!['fit','crop'].includes(show.fit)||!finite(show.transitionSeconds,0,2)||!finite(show.dim,0,75))throw Error('Choose valid playback and transition settings.');
 if(!Array.isArray(show.items)||show.items.length<1||show.items.length>32)throw Error('Add1–32 items to the show.');
 let duration=0;
 for(const item of show.items){
  if(!item||Object.keys(item).sort().join()!==['duration','kind','source'].join()||!['preset','video','photo'].includes(item.kind)||!(item.kind==='preset'?ident(item.source):sha(item.source))||!finite(item.duration,item.kind==='photo'?2:1,item.kind==='photo'?60:600))throw Error('Choose valid media and item durations.');
  duration+=item.duration;
 }
 if(duration>3600)throw Error('A prepared show can be at most one hour.');return clone(show);
}
export function addItem(show,item){const next=clone(show);next.items.push(clone(item));return validateShow(next);}
export function moveItem(show,from,to){
 if(!Number.isInteger(from)||!Number.isInteger(to)||from<0||to<0||from>=show.items.length||to>=show.items.length)throw Error('Choose an item in the queue.');
 const next=clone(show),[item]=next.items.splice(from,1);next.items.splice(to,0,item);return next;
}
export function removeItem(show,index){const next=clone(show);if(!Number.isInteger(index)||index<0||index>=next.items.length)throw Error('Choose an item in the queue.');next.items.splice(index,1);return next;}
export function repairMediaReference(show,target,replacement){
 if(!target||!replacement||!['video','photo'].includes(target.kind)||replacement.kind!==target.kind||!sha(target.source)||!sha(replacement.source))throw Error('Choose a replacement of the same media type.');
 if(!show.items.some(item=>item.kind===target.kind&&item.source===target.source))throw Error('This media reference changed. Open Repair again.');
 const next=clone(show);for(const item of next.items)if(item.kind===target.kind&&item.source===target.source)item.source=replacement.source;
 return validateShow(next);
}
export function libraryMediaKey(record){return JSON.stringify([record.presets?.map(p=>[p.id,p.ready]),record.photos?.map(p=>[p.sha256,p.name]),record.videos?.map(p=>[p.sha256,p.name]),record.preparation?.showId,record.preparation?.missingMedia]);}
export function previewAppearance(settings,choice,name){
 if(!choice||(choice.preset?1:0)+(choice.program?1:0)!==1||choice.preset&&!ident(choice.preset)||choice.program&&!sha(choice.program))throw Error('Choose one preset or prepared show.');
 return{id:'background-preview',name,scene:settings.scene,accent:settings.accent,layout:null,...(choice.preset?{backgroundPreset:choice.preset}:{backgroundProgram:choice.program})};
}
export function presetFromSearch(search){const params=new URLSearchParams(search),values=params.getAll('preset');return values.length===1&&ident(values[0])?values[0]:null;}
export class LibrarySession{
 constructor(save){this.saveRequest=save;this.record=null;this.current=null;this.drafts=new Map();this.baselines=new Map();this.conflicts=new Set();this.pending=new Map();this.tail=Promise.resolve();}
 accept(record){
  if(!Number.isInteger(record?.revision)||!record.settings)return false;
  if(this.record&&record.revision<this.record.revision)return false;
  const incoming=new Map(record.settings.shows.map(row=>[row.id,row]));
  for(const [id,draft] of this.drafts){
   if(!this.dirty(id))continue;
   const latest=incoming.has(id)?key(incoming.get(id)):null;
   if(latest!==this.baselines.get(id)&&!this.pending.get(id)?.has(latest))this.conflicts.add(id);
  }
  for(const row of record.settings.shows){if(!this.drafts.has(row.id)||!this.dirty(row.id)){this.drafts.set(row.id,clone(row));this.baselines.set(row.id,key(row));this.conflicts.delete(row.id);}}
  this.record={...this.record,...clone(record)};return true;
 }
 pick(id){if(!this.drafts.has(id))throw Error('Choose a saved show.');this.current=id;return this.draft();}
 create(row){if(!ident(row.id)||this.drafts.has(row.id))throw Error('Choose another show identifier.');this.drafts.set(row.id,clone(row));this.baselines.set(row.id,null);this.current=row.id;return this.draft();}
 draft(){return this.current&&this.drafts.has(this.current)?clone(this.drafts.get(this.current)):null;}
 edit(patch){const row=this.draft();if(!row)throw Error('Create or select a show first.');const next={...row,...clone(patch)};this.drafts.set(row.id,next);return clone(next);}
 dirty(id=this.current){return this.drafts.has(id)&&(this.conflicts.has(id)||key(this.drafts.get(id))!==this.baselines.get(id));}
 revert(){const row=this.record?.settings.shows.find(r=>r.id===this.current);if(row){this.drafts.set(row.id,clone(row));this.baselines.set(row.id,key(row));this.conflicts.delete(row.id);}return this.draft();}
 save(id=this.current){
  const captured=validateShow(clone(this.drafts.get(id))),capturedKey=key(captured);
  if(!this.pending.has(id))this.pending.set(id,new Set());this.pending.get(id).add(capturedKey);
  const send=async()=>{
   if(!this.record||this.record.error)throw Error(this.record?.error||'Wait for the library to load.');
   if(this.conflicts.has(id))throw Error('This show changed in another window. Revert draft to load the newer show before saving.');
   const settings=clone(this.record.settings),index=settings.shows.findIndex(r=>r.id===id);
   if(index<0)settings.shows.push(captured);else settings.shows[index]=captured;
   if(settings.shows.length>64)throw Error('At most64 shows can be saved.');
   const result=await this.saveRequest({revision:this.record.revision,settings});this.baselines.set(id,capturedKey);this.conflicts.delete(id);this.accept(result);
   const latest=this.record.settings.shows.find(row=>row.id===id);if(latest&&key(latest)!==capturedKey)this.conflicts.add(id);
   return result;
  };
  const pending=this.tail.then(send).finally(()=>this.pending.get(id)?.delete(capturedKey));this.tail=pending.catch(()=>{});return pending;
 }
 async flush(){
  for(const [id,row] of this.drafts){if(!this.dirty(id)||row.items.length===0&&!this.record?.settings.shows.some(s=>s.id===id))continue;await this.save(id);}
  await this.tail;return true;
 }
}
export class ImportBatch{
 constructor(){this.active=false;this.task=Promise.resolve();}
 begin(){if(this.active)return false;this.active=true;return true;}
 finish(){this.active=false;}
 run(work){if(!this.begin())return this.task;try{this.task=Promise.resolve(work()).finally(()=>this.finish());}catch(error){this.finish();this.task=Promise.reject(error);}return this.task;}
}
// Own exactly one upload at a time, including failures before conversion starts.
export async function importMediaFiles(files,callbacks){
 let current=null,completed=0;
 const cancelled=()=>callbacks.cancelled?.()||false;
 try{
  for(const file of files){
   if(cancelled())break;
   current=await callbacks.start(file);
   for(let offset=0;offset<file.size&&!cancelled();offset+=262144){
    const raw=new Uint8Array(await file.slice(offset,offset+262144).arrayBuffer());let binary='';
    for(let i=0;i<raw.length;i+=8192)binary+=String.fromCharCode(...raw.subarray(i,i+8192));
    await callbacks.chunk({id:current.id,offset,data:btoa(binary)});
    callbacks.progress?.(file,Math.round((offset+raw.length)/file.size*80),completed,'uploading');
   }
   if(cancelled())break;
   await callbacks.finish(current.id);let state;
   while(!cancelled()){
    state=await callbacks.status();if(state.id!==current.id)throw Error('Import changed or expired in another window.');if(state.state!=='CONVERTING')break;
    callbacks.progress?.(file,85,completed,'preparing display copy');
    await new Promise(resolve=>setTimeout(resolve,250));
   }
   if(cancelled())break;
   if(state.state!=='READY')throw Error(state.error||'Import did not finish.');
   current=null;completed++;await callbacks.ready?.(state.clip,file);
  }
  return completed;
 }finally{if(current)try{await callbacks.cancel(current.id);}catch{}}
}
