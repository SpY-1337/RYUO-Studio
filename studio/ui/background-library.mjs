import {readJSON} from './studio-client.mjs';
import {newShow,validateShow,addItem,moveItem,removeItem,repairMediaReference,libraryMediaKey,previewAppearance,LibrarySession,importMediaFiles,ImportBatch} from './show-model.mjs';
const FEATURED=['orbital-earth','event-horizon','neural-pathways','cyberpunk-rooftop','aurora-valley','dimensional-gateways'];
const node=(tag,className,text)=>{const value=document.createElement(tag);if(className)value.className=className;if(text!==undefined)value.textContent=text;return value;};
const button=(text,action,className='button small')=>{const value=node('button',className,text);value.type='button';value.onclick=action;return value;};
const signature=value=>JSON.stringify(value);

export function installBackgroundLibrary({client,getSettings,onPreview,notify}){
 const dialog=node('dialog','background-library');dialog.id='background-library-dialog';dialog.setAttribute('aria-labelledby','background-library-title');
 dialog.innerHTML=`<div class="dialog-heading"><div><h2 id="background-library-title">Background Library</h2><p>Make the screen yours. Keep your readings in place.</p></div><button class="quiet bl-close" aria-label="Close Background Library">✕</button></div>
 <div class="bl-toolbar"><div class="bl-tabs" role="tablist" aria-label="Background media"><button role="tab" data-tab="preset" aria-selected="true">30 presets</button><button role="tab" data-tab="video" aria-selected="false">My videos</button><button role="tab" data-tab="photo" aria-selected="false">Photo shows</button></div><button class="button small bl-import-video">Import videos</button><button class="button small bl-import-photo">Import photos</button></div>
 <div class="bl-body"><section class="bl-browser" aria-label="Available media"><div class="bl-filter"><label>Collection<select class="bl-collection"><option value="">All collections</option></select></label><label>Search<input class="bl-search" type="search" placeholder="Find a background…"></label></div><div class="bl-assets"></div></section>
 <aside class="bl-show" aria-label="Show editor"><div class="bl-show-heading"><h3>Your show</h3><button class="button small bl-new">New show</button></div><label class="field">Saved shows<select class="bl-shows"></select></label><label class="field">Show name<input class="bl-name" maxlength="80"></label><div class="bl-queue-label"><strong>Play queue</strong><span class="bl-queue-summary"></span></div><ol class="bl-queue" aria-label="Play queue"></ol><p class="bl-empty">Add videos, pictures or presets to start.</p>
 <div class="bl-options"><label>Playback<select class="bl-shuffle"><option value="false">In order</option><option value="true">Shuffle · no photo repeats</option></select></label><label class="bl-check"><input class="bl-repeat" type="checkbox" checked>Repeat show</label><label>Transition<select class="bl-transition"><option value="dissolve">Soft dissolve</option><option value="slide">Gentle slide</option><option value="cut">Cut</option></select></label><label>Transition seconds<input class="bl-transition-time" type="number" min="0" max="2" step=".1" value="1.2"></label><label>Picture / video fit<select class="bl-fit"><option value="crop">Fill screen · crop edges</option><option value="fit">Fit whole image · may add bars</option></select></label><label>Dim media behind readings <output class="bl-dim-value">15%</output><input class="bl-dim" type="range" min="0" max="75" value="15"></label><label class="bl-check"><input class="bl-pan" type="checkbox" checked>Gentle picture pan and zoom</label></div>
 <div class="bl-save-row"><button class="button small bl-save">Save show</button><button class="quiet bl-revert">Revert draft</button></div><div class="bl-preparation"><progress class="bl-progress" max="100" value="0" hidden></progress><span class="bl-preparation-status" role="status">Add media, then prepare the show.</span><button class="quiet bl-cancel-prepare" hidden>Cancel preparation</button><small class="bl-shuffle-note" hidden>Each prepared shuffle visits every picture once. Prepare / reshuffle for a new order.</small></div>
 <div class="bl-show-actions"><button class="button bl-prepare">Prepare show</button><button class="button bl-preview" disabled>Preview folded</button><button class="button primary bl-apply" disabled>Apply to cooler</button></div></aside></div>
 <details class="bl-import-options"><summary>Video import options</summary><div><label>Start seconds<input class="bl-video-start" type="number" min="0" max="86400" value="0"></label><label>Length<select class="bl-video-mode"><option value="full">Full video</option><option value="trim">Trim a section</option></select></label><label>Section seconds<input class="bl-video-duration" type="number" min="1" max="600" value="12"></label></div><p>MP4, MOV, WebM or MKV · up to10 minutes /512 MiB. Pictures: JPEG, PNG or WebP, up to32 MiB. Silent display copies stay on this computer.</p></details>
 <div class="bl-footer"><span class="bl-active">Loading library…</span><div><button class="quiet bl-export">Export shows</button><button class="quiet bl-import-shows">Import shows</button><button class="quiet bl-stop">Use built-in scene</button></div></div><div class="bl-message" role="status"></div>
 <input class="bl-video-files" type="file" multiple accept="video/mp4,video/webm,video/quicktime,.mkv" hidden><input class="bl-photo-files" type="file" multiple accept="image/jpeg,image/png,image/webp" hidden><input class="bl-show-file" type="file" accept="application/json,.json" hidden><div class="bl-upload" hidden><progress max="100" value="0"></progress><span role="status"></span><button class="button small bl-cancel-upload">Cancel import</button></div>`;
 document.body.append(dialog);const $=s=>dialog.querySelector(s);let tab='preset',timer=null,epoch=0,dragIndex=null,importing=null,importCancelled=false,assetStamp='',repairTarget=null;
 const repair=node('fieldset','bl-repair');repair.hidden=true;repair.innerHTML='<legend>Repair missing media</legend><p class="bl-repair-description"></p><label>Use an item already in your library<select class="bl-repair-choice"></select></label><div><button type="button" class="button small bl-repair-use">Use selected item</button><button type="button" class="button small bl-repair-locate">Locate file…</button><button type="button" class="quiet bl-repair-cancel">Cancel</button></div><small>Replaces this reference throughout this show. Queue order, display times and effects stay the same. Save and prepare when ready.</small><input class="bl-repair-file" type="file" hidden>';
 $('.bl-empty').after(repair);
 const session=new LibrarySession(body=>client.post('/api/shows',body));const thumbs=new Map(),batch=new ImportBatch();let importTask=Promise.resolve();
 const orderLabel=node('small','bl-prepared-order');$('.bl-preparation').append(orderLabel);
 const archiveButton=button('Archive unused media',async()=>{
  if(batch.active||session.record?.preparation?.state==='PREPARING')return message('Finish preparation or import before cleaning the library.',true);
  try{const protectedMedia=[...new Set([...session.drafts.values()].flatMap(row=>row.items.filter(item=>item.kind!=='preset').map(item=>item.source)))];const result=await client.post('/api/media/archive-unused',{protected:protectedMedia});await load();paintAssets();message('Archived '+result.items+' unused items. Saved shows, game profiles and active previews are kept. Archives still use disk space and can be restored here.');}catch(error){message(error.message,true);}
 },'quiet'),restoreButton=button('Restore archived media',async()=>{
  try{const result=await client.post('/api/media/restore',{id:session.record.archive.latest});await load();paintAssets();message('Restored '+result.items+' archived items. Existing media was kept.');}catch(error){message(error.message,true);}
 },'quiet');$('.bl-footer > div').append(archiveButton,restoreButton);
 function message(text,error=false){$('.bl-message').textContent=text;$('.bl-message').classList.toggle('error',error);}
 const read=()=>readJSON('/api/shows',{headers:{'X-Ryuo-Session':client.token}},5000);
 function asset(kind,source){return kind==='preset'?session.record?.presets?.find(a=>a.id===source):kind==='video'?session.record?.videos?.find(a=>a.sha256===source):session.record?.photos?.find(a=>a.sha256===source);}
 function assetName(item){const found=asset(item.kind,item.source);return found?.title||found?.name||'Missing '+(item.kind==='photo'?'picture':item.kind)+ ' · choose Repair';}
 function finishRepair(target,source){
  if(!target||session.current!==target.showId)throw Error('The selected show changed. Open Repair in that show again.');
  edit(repairMediaReference(session.draft(),target,{kind:target.kind,source}));repairTarget=null;repair.hidden=true;
  message('Media repaired in this show. Save and prepare to update it; the current cooler background keeps playing.');
 }
 function openRepair(item){
  if(batch.active)return message('Finish or cancel the current import first.',true);
  if(item.kind==='preset')return message('This bundled preset is unavailable. Restore the preset files from your Studio release package, then prepare again.',true);
  repairTarget={showId:session.current,kind:item.kind,source:item.source};repair.hidden=false;
  $('.bl-repair-description').textContent='Choose a replacement '+(item.kind==='photo'?'picture':'video')+', or locate its original file to import a new display copy.';
  const select=$('.bl-repair-choice');select.replaceChildren(new Option('Choose a replacement…',''));
  for(const value of item.kind==='photo'?session.record.photos:session.record.videos)if(value.sha256!==item.source)select.append(new Option(value.name,value.sha256));
  $('.bl-repair-file').accept=item.kind==='photo'?'image/jpeg,image/png,image/webp':'video/mp4,video/webm,video/quicktime,.mkv';paintStatus();select.focus();
 }
 function selectControls(){
  const selected=session.current,select=$('.bl-shows');select.replaceChildren();
  for(const row of session.drafts.values())select.append(new Option(row.name,row.id));if(selected)select.value=selected;
  const row=session.draft();if(!row)return;
  $('.bl-name').value=row.name;$('.bl-shuffle').value=String(row.shuffle);$('.bl-repeat').checked=row.repeat;$('.bl-transition').value=row.transition;$('.bl-transition-time').value=row.transitionSeconds;$('.bl-fit').value=row.fit;$('.bl-pan').checked=row.panZoom;$('.bl-dim').value=row.dim;$('.bl-dim-value').textContent=row.dim+'%';paintQueue();paintStatus();
 }
 function edit(patch,queue=true){try{session.edit(patch);if(queue)paintQueue();paintStatus();}catch(error){message(error.message,true);}}
 function paintQueue(){
  const row=session.draft(),list=$('.bl-queue');list.replaceChildren();if(!row)return;
  $('.bl-empty').hidden=row.items.length>0;$('.bl-queue-summary').textContent=row.items.length+'/32 · '+Math.round(row.items.reduce((sum,a)=>sum+a.duration,0))+'s';
  row.items.forEach((item,index)=>{
   const li=node('li','bl-queue-item');li.draggable=true;li.dataset.index=index;li.ondragstart=e=>{dragIndex=index;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',String(index));};li.ondragover=e=>{e.preventDefault();li.classList.add('drop-target');};li.ondragleave=()=>li.classList.remove('drop-target');li.ondrop=e=>{e.preventDefault();if(Number.isInteger(dragIndex))edit(moveItem(session.draft(),dragIndex,index));dragIndex=null;};
   const problem=!asset(item.kind,item.source)||(session.record?.preparation?.showId===row.id&&session.record.preparation.missingMedia?.some(value=>value.kind===item.kind&&value.source===item.source));
   li.classList.toggle('bl-item-missing',!!problem);const label=node('span','bl-item-name',assetName(item));label.title=label.textContent;li.append(node('span','bl-grip','⠿'),label);
   if(problem){const fix=button('Repair',()=>openRepair(item),'bl-repair-action');fix.disabled=batch.active;fix.setAttribute('aria-label','Repair '+(item.kind==='photo'?'picture':item.kind)+' in queue item '+(index+1));li.append(fix);}
   const seconds=node('input','bl-item-duration');seconds.type='number';seconds.min=item.kind==='photo'?'2':'1';seconds.max=item.kind==='photo'?'60':'600';seconds.step='.1';seconds.value=item.duration;seconds.setAttribute('aria-label',assetName(item)+' display seconds');seconds.onchange=()=>{const draft=session.draft();draft.items[index].duration=Number(seconds.value);edit(draft);};li.append(seconds,node('span','bl-unit','s'));
   const up=button('↑',()=>edit(moveItem(session.draft(),index,index-1)),'quiet');up.disabled=index===0;up.setAttribute('aria-label','Move '+assetName(item)+' up');
   const down=button('↓',()=>edit(moveItem(session.draft(),index,index+1)),'quiet');down.disabled=index===row.items.length-1;down.setAttribute('aria-label','Move '+assetName(item)+' down');
   const remove=button('×',()=>edit(removeItem(session.draft(),index)),'quiet');remove.setAttribute('aria-label','Remove '+assetName(item)+' from queue');li.append(up,down,remove);list.append(li);
  });
 }
 function add(kind,value){try{const source=kind==='preset'?value.id:value.sha256;const duration=kind==='photo'?8:value.durationSeconds||12;edit(addItem(session.draft(),{kind,source,duration}));message('Added '+(value.title||value.name)+'.');}catch(error){message(error.message,true);}}
 async function photoThumbnail(img,sha){
  if(thumbs.has(sha)){img.src=thumbs.get(sha);return;}const capture=epoch;
  try{const response=await fetch('/api/photos/'+sha+'-thumb.jpg',{headers:{'X-Ryuo-Session':client.token},cache:'no-store'});if(!response.ok)return;const url=URL.createObjectURL(await response.blob());if(capture!==epoch||!dialog.open){URL.revokeObjectURL(url);return;}thumbs.set(sha,url);img.src=url;}catch{}
 }
 function paintAssets(){
  const list=$('.bl-assets');list.replaceChildren();const search=$('.bl-search').value.trim().toLocaleLowerCase(),collection=$('.bl-collection').value;
  const values=[...(tab==='preset'?session.record?.presets||[]:tab==='video'?session.record?.videos||[]:session.record?.photos||[])];
  if(tab==='preset')values.sort((a,b)=>{const p=id=>FEATURED.includes(id)?FEATURED.indexOf(id):100;return p(a.id)-p(b.id);});
  let count=0;
  for(const value of values){
   const title=value.title||value.name;if(!title.toLocaleLowerCase().includes(search)||tab==='preset'&&collection&&value.collection!==collection)continue;
   const card=node('article','bl-asset'),art=node('div','bl-asset-art');
   if(tab==='preset'){const img=node('img');img.alt='';img.loading='lazy';if(value.ready)img.src=value.posterUrl;art.append(img);}
   else if(tab==='photo'){const img=node('img');img.alt='';img.loading='lazy';photoThumbnail(img,value.sha256);art.append(img);}
   else art.append(node('span','bl-video-mark','▶'),node('span','bl-video-duration',Math.round(value.durationSeconds)+'s'));
   card.append(art,node('strong','bl-asset-title',title));const detail=node('p','bl-asset-description',tab==='preset'?value.description:tab==='photo'?value.width+' × '+value.height:Math.round(value.durationSeconds)+' seconds · silent display copy');card.append(detail);
   const actions=node('div','bl-asset-actions');
   if(tab!=='photo'){
    const preview=button('Preview',()=>{if(batch.active)return message('Finish or cancel the import before previewing.',true);if(tab==='preset')previewChoice({preset:value.id},title);else{dialog.close();onPreview({id:'background-preview',name:title,scene:getSettings().scene,accent:getSettings().accent,layout:null,media:value.sha256});}});preview.disabled=tab==='preset'&&!value.ready;actions.append(preview);
   }
   const addButton=button('＋ Add',()=>add(tab,value));addButton.disabled=tab==='preset'&&!value.ready;actions.append(addButton);card.append(actions);if(tab==='preset')card.append(node('small','bl-collection-name',value.collection+(value.ready?'':' · not installed')));list.append(card);count++;
  }
  if(!count)list.append(node('p','bl-no-media',tab==='preset'?'No matching presets.':tab==='video'?'Import videos to build your own playlist.':'Import pictures to make a photo show.'));
 }
 function paintStatus(){
  const record=session.record,row=session.draft(),job=record?.preparation||{state:'IDLE'},busy=job.state==='PREPARING';
  $('.bl-active').textContent=(client.previewOnly?'Desktop preview · cooler unchanged. ':'')+(record?.active?'Selected show: '+record.active.name:'Using your built-in scene.');
  $('.bl-preparation-status').textContent=job.state==='ERROR'?job.error:job.state==='IDLE'?'Save and prepare to preview the complete show.':job.label||job.state;
  $('.bl-progress').hidden=!busy;$('.bl-progress').value=job.progress||0;$('.bl-cancel-prepare').hidden=!busy;
  $('.bl-prepare').disabled=busy||!row?.items.length||batch.active;$('.bl-prepare').textContent=row?.shuffle?'Prepare / reshuffle':'Prepare show';$('.bl-shuffle-note').hidden=!row?.shuffle;
  const ready=job.state==='READY'&&job.showId===row?.id&&!session.dirty()&&signature(job.show)===signature(row);
  orderLabel.hidden=!ready;orderLabel.textContent=ready?'Prepared order: '+job.order.map(i=>assetName(job.show.items[i])).join(' → '):'';
  $('.bl-preview').disabled=!ready;$('.bl-apply').disabled=!ready;$('.bl-apply').textContent=client.previewOnly?'Use in preview':'Apply to cooler';
  $('.bl-revert').disabled=!session.dirty()||!record?.settings.shows.some(s=>s.id===row?.id);$('.bl-save').disabled=!row?.items.length;
  archiveButton.disabled=!record?.archive?.supported||batch.active||busy;restoreButton.disabled=!record?.archive?.latest||batch.active||busy;
  $('.bl-import-video').disabled=batch.active;$('.bl-import-photo').disabled=batch.active;
  $('.bl-repair-use').disabled=batch.active||!$('.bl-repair-choice').value;$('.bl-repair-locate').disabled=batch.active;$('.bl-repair-choice').disabled=batch.active;
 }
 async function load(){
  const capture=epoch,record=await read();if(capture!==epoch||!session.accept(record))return;
  if(!session.current){if(record.settings.shows.length)session.pick(record.settings.selected||record.settings.shows[0].id);else session.create(newShow('show-'+Date.now().toString(36),'My first show'));selectControls();}
  const stamp=libraryMediaKey(record);
  if(stamp!==assetStamp){assetStamp=stamp;const choice=$('.bl-collection').value;$('.bl-collection').replaceChildren(new Option('All collections',''));for(const name of [...new Set((record.presets||[]).map(p=>p.collection))])$('.bl-collection').append(new Option(name,name));$('.bl-collection').value=choice;paintAssets();paintQueue();}
  if(record.error)message(record.error,true);paintStatus();
 }
 function tick(){clearTimeout(timer);if(dialog.open)timer=setTimeout(async()=>{try{await load();}catch(error){message(error.message,true);}tick();},1200);}
 async function save(id=session.current){try{await session.save(id);message('Show saved. Prepare it to update the display video.');selectControls();return true;}catch(error){message(error.message,true);return false;}}
 function previewChoice(choice,name){if(batch.active)return message('Finish or cancel the import before previewing.',true);dialog.close();onPreview(previewAppearance(getSettings(),choice,name));}
 async function stopImport(){importCancelled=true;if(importing)try{await client.post('/api/'+importing.kind+'/cancel',{id:importing.id});}catch{}}
 async function importFiles(kind,files,target=null){
  importCancelled=false;$('.bl-upload').hidden=false;paintStatus();
  try{
   const prefix=kind==='photo'?'photos':'media';
   const completed=await importMediaFiles(files,{
    cancelled:()=>importCancelled,
    start:async file=>{
     if(file.size>(kind==='photo'?33554432:536870912))throw Error(file.name+' exceeds the import size limit.');
     const options=kind==='photo'?{name:file.name,bytes:file.size}:{name:file.name,bytes:file.size,start:Number($('.bl-video-start').value),duration:$('.bl-video-mode').value==='full'?null:Number($('.bl-video-duration').value),fit:session.draft()?.fit||'crop'};
     const job=await client.post('/api/'+prefix+'/start',options);importing={kind:prefix,id:job.id};paintStatus();return job;
    },
    chunk:body=>client.post('/api/'+prefix+'/chunk',body),finish:id=>client.post('/api/'+prefix+'/finish',{id}),
    status:async()=>kind==='photo'?(await read()).photoImport:readJSON('/api/media/status',{headers:{'X-Ryuo-Session':client.token}},5000),
    cancel:id=>client.post('/api/'+prefix+'/cancel',{id}),
    progress:(file,percent,index,phase)=>{$('.bl-upload progress').value=percent;$('.bl-upload span').textContent=file.name+' · '+phase+' · '+(index+1)+' of '+files.length;},
    ready:async clip=>{importing=null;$('.bl-upload progress').value=100;await load();if(target)finishRepair(target,clip.sha256);}
   });
   if(!target||importCancelled)message(importCancelled?'Import cancelled; completed media kept.':'Imported '+completed+' '+(kind==='photo'?'pictures':'videos')+'. Add them to the queue.');
  }catch(error){message(error.message,true);}
  finally{importing=null;$('.bl-upload').hidden=true;tab=kind;dialog.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.tab===tab)));$('.bl-collection').closest('label').hidden=tab!=='preset';await load().catch(()=>{});paintAssets();paintStatus();}
 }
 async function open(){
  if(!client.token)return notify('Wait for Studio to load.');onPreview(null);epoch++;assetStamp='';dialog.showModal();
  try{await load();selectControls();paintAssets();tick();}catch(error){message(error.message,true);}
 }
 async function close(){try{await stopImport();await importTask;await session.flush();dialog.close();}catch(error){message(error.message,true);}}
 $('.bl-close').onclick=close;dialog.addEventListener('cancel',e=>{e.preventDefault();close();});dialog.addEventListener('close',()=>{clearTimeout(timer);epoch++;repairTarget=null;repair.hidden=true;for(const url of thumbs.values())URL.revokeObjectURL(url);thumbs.clear();$('.bl-assets').replaceChildren();assetStamp='';});
 for(const b of dialog.querySelectorAll('[data-tab]'))b.onclick=()=>{tab=b.dataset.tab;dialog.querySelectorAll('[data-tab]').forEach(a=>a.setAttribute('aria-selected',String(a===b)));$('.bl-collection').closest('label').hidden=tab!=='preset';paintAssets();};
 $('.bl-search').oninput=paintAssets;$('.bl-collection').onchange=paintAssets;
 $('.bl-new').onclick=()=>{repairTarget=null;repair.hidden=true;session.create(newShow('show-'+Date.now().toString(36),'My show'));selectControls();};$('.bl-shows').onchange=()=>{repairTarget=null;repair.hidden=true;session.pick($('.bl-shows').value);selectControls();};$('.bl-name').oninput=()=>edit({name:$('.bl-name').value},false);
 $('.bl-repair-choice').onchange=paintStatus;
 $('.bl-repair-cancel').onclick=()=>{repairTarget=null;repair.hidden=true;};
 $('.bl-repair-use').onclick=()=>{try{finishRepair(repairTarget,$('.bl-repair-choice').value);}catch(error){message(error.message,true);}};
 $('.bl-repair-locate').onclick=()=>$('.bl-repair-file').click();
 $('.bl-repair-file').onchange=()=>{const file=$('.bl-repair-file').files[0],target=repairTarget;$('.bl-repair-file').value='';if(file&&target)importTask=batch.run(()=>importFiles(target.kind,[file],target));};
 for(const [selector,key,readValue] of [['.bl-shuffle','shuffle',e=>e.value==='true'],['.bl-repeat','repeat',e=>e.checked],['.bl-transition','transition',e=>e.value],['.bl-transition-time','transitionSeconds',e=>Number(e.value)],['.bl-fit','fit',e=>e.value],['.bl-pan','panZoom',e=>e.checked],['.bl-dim','dim',e=>Number(e.value)]])$(selector).onchange=()=>{edit({[key]:readValue($(selector))},false);$('.bl-dim-value').textContent=session.draft().dim+'%';};
 $('.bl-save').onclick=()=>save();$('.bl-revert').onclick=()=>{session.revert();selectControls();};
 $('.bl-prepare').onclick=async()=>{const showId=session.current;if(!await save(showId))return;try{await client.post('/api/shows/prepare',{showId});await load();message('Preparing on this computer. Your current display is unchanged.');}catch(error){message(error.message,true);}};
 $('.bl-cancel-prepare').onclick=async()=>{try{await client.post('/api/shows/cancel',{id:session.record.preparation.id});await load();}catch(error){message(error.message,true);}};
 $('.bl-preview').onclick=()=>{const job=session.record.preparation;previewChoice({program:job.program.sha256},job.program.name);};
 $('.bl-apply').onclick=async()=>{try{await client.post('/api/shows/apply',{id:session.record.preparation.id,revision:session.record.revision});await load();message(client.previewOnly?'Show selected in this separate desktop preview.':'Show applied. Your widgets and brightness are unchanged.');}catch(error){message(error.message,true);}};
 $('.bl-import-video').onclick=()=>$('.bl-video-files').click();$('.bl-import-photo').onclick=()=>$('.bl-photo-files').click();$('.bl-cancel-upload').onclick=stopImport;
 function queueImport(kind,files){if(!files.length)return;if(batch.active)return message('Finish or cancel the current import first.',true);importTask=batch.run(()=>importFiles(kind,files)).finally(paintStatus);}
 $('.bl-video-files').onchange=()=>{const files=[...$('.bl-video-files').files];$('.bl-video-files').value='';queueImport('video',files);};$('.bl-photo-files').onchange=()=>{const files=[...$('.bl-photo-files').files];$('.bl-photo-files').value='';queueImport('photo',files);};
 $('.bl-stop').onclick=async()=>{try{await session.tail;const settings=structuredClone(session.record.settings);settings.selected=null;session.accept(await client.post('/api/shows',{revision:session.record.revision,settings}));message('Built-in scene selected. Saved shows are kept.');paintStatus();}catch(error){message(error.message,true);}};
 $('.bl-export').onclick=async()=>{try{await session.flush();const body={format:'ryuo-background-shows-export',version:1,shows:session.record.settings.shows};const url=URL.createObjectURL(new Blob([JSON.stringify(body,null,2)],{type:'application/json'})),a=node('a');a.href=url;a.download='ryuo-background-shows.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);message('Export contains show settings and media references; copy imported media separately.');}catch(error){message(error.message,true);}};
 $('.bl-import-shows').onclick=()=>$('.bl-show-file').click();$('.bl-show-file').onchange=async()=>{try{const file=$('.bl-show-file').files[0];if(!file)return;if(file.size>1048576)throw Error('Show export is too large.');const body=JSON.parse(await file.text());if(body.format!=='ryuo-background-shows-export'||body.version!==1||!Array.isArray(body.shows)||body.shows.length>64)throw Error('Choose a supported show export.');const settings=structuredClone(session.record.settings);for(const row of body.shows){validateShow(row);const i=settings.shows.findIndex(a=>a.id===row.id);if(i<0)settings.shows.push(row);else settings.shows[i]=row;}session.accept(await client.post('/api/shows',{revision:session.record.revision,settings}));selectControls();message('Imported show settings. Import any missing media before preparing.');}catch(error){message(error.message,true);}finally{$('.bl-show-file').value='';}};
 document.querySelector('#open-backgrounds')?.addEventListener('click',open);document.querySelector('#browse-backgrounds')?.addEventListener('click',open);
 return{open,previewPreset:async id=>{const record=await read();session.accept(record);const chosen=record.presets?.find(p=>p.id===id&&p.ready);if(!chosen)throw Error('That preset is unavailable in this build.');previewChoice({preset:id},chosen.title);},flush:async()=>{await stopImport();await importTask;await session.flush();return true;},session};
}
