import {readJSON} from './studio-client.mjs';
import {validateLayout,defaultWidgets} from './layout-model.mjs';
import {VALVE_SCENES} from './valve-scenes.mjs';
import {installStatisticsControls} from './game-statistics.mjs';
import {installProfileCreator,installMediaPicker,profileMediaChange,mediaImportsBusy,cancelMediaImports} from './personal-profiles.mjs';

export function processAliases(text){
 const names=text.split(',').map(s=>s.trim()).filter(Boolean);
 if(names.length>4||new Set(names).size!==names.length||names.some(n=>n.length>120||/[/\\:*?"<>|\u0000-\u001f\u007f]/.test(n)||n==='.'||n==='..'))throw new TypeError('Use up to four exact process names, separated by commas. Paths and wildcards are not supported.');
 return names;
}
export function sourceGameFolders(text){
 const folders=text.split(',').map(s=>s.trim()).filter(Boolean);
 if(folders.length>8||new Set(folders).size!==folders.length||folders.some(s=>!(/^[a-z0-9][a-z0-9_-]{0,39}$/).test(s)))throw new TypeError('Use up to eight different lowercase game folders, without paths.');
 return folders;
}
export function profilePreview(base,profile){
 if(!profile||!['orbit','rain','race','crimson','weather',...Object.keys(VALVE_SCENES)].includes(profile.scene)||!['mint','blue','amber'].includes(profile.accent))throw new TypeError('Invalid game appearance');
 const result=structuredClone(base);result.scene=profile.scene;result.accent=profile.accent;result.previewProfileId=profile.id;
 if(profile.media)result.previewMedia=profile.media;
 if(/^[a-f0-9]{64}$/.test(profile.backgroundProgram||''))result.backgroundProgram=profile.backgroundProgram;
 if(/^[a-z0-9][a-z0-9-]{0,59}$/.test(profile.backgroundPreset||''))result.backgroundPreset=profile.backgroundPreset;
 if(profile.layout!==null)result.layout=validateLayout(profile.layout);
 return result;
}
export function mergeProfiles(current,incoming){
 if(!Array.isArray(incoming?.profiles)||new Set(incoming.profiles.map(p=>p?.id)).size!==incoming.profiles.length)throw new TypeError('Invalid imported game profiles');
 const result=structuredClone(current);
 for(const p of incoming.profiles){const index=result.profiles.findIndex(item=>item.id===p.id);if(index<0)result.profiles.push(structuredClone(p));else result.profiles[index]=structuredClone(p);}
 if(result.profiles.length>128)throw new TypeError('A maximum of128 game profiles is supported.');
 return result;
}
export function profileSelection(profiles,selected,pending=false){return pending||profiles.some(p=>p.id===selected)?selected:profiles[0]?.id||null;}
export class GameActions{
 constructor(games,onError=()=>{}){this.games=games;this.onError=onError;this.tail=Promise.resolve();this.pending=0;}
 enqueue(action,{recover=false}={}){
  const queued=this.pending>0;this.pending++;
  this.tail=this.tail.then(async previous=>{if(queued&&previous===false&&!recover)return false;if(this.games.busy&&!await this.games.flush()&&!recover)return false;return action();}).catch(error=>{this.games.lastSaveOk=false;this.onError(error);return false;}).finally(()=>{this.pending--;});
  return this.tail;
 }
 async flush(){while(this.pending)await this.tail;return this.games.flush();}
}
export class GameClient{
 constructor({client,request=readJSON,onChange=()=>{}}){this.client=client;this.request=request;this.changed=onChange;this.record=null;this.busy=false;this.error=null;this.pending=null;this.lastSaveOk=true;}
 async load(){if(this.busy)return this.record;try{const record=await this.request('/api/games');if(record?.format!=='ryuo-game-profiles'||record.version!==1||!Number.isInteger(record.revision)||!Array.isArray(record.settings?.profiles))throw new Error('Invalid game profile record');this.record=record;this.error=record.error||null;this.lastSaveOk=!record.error;this.changed();return record;}catch(error){this.error=error.message;this.changed();return null;}}
 save(settings){
  if(this.busy||!this.record)return Promise.resolve(false);
  this.busy=true;this.error=null;const revision=this.record.revision;this.changed();
  this.pending=(async()=>{try{const record=await this.client.post('/api/games',{revision,settings:structuredClone(settings)});this.record=record;this.error=null;this.lastSaveOk=true;return true;}catch(error){this.error=error.message;this.lastSaveOk=false;return false;}finally{this.busy=false;this.changed();}})();
  return this.pending;
 }
 async setMode(mode){try{const runtime=await this.client.post('/api/games/mode',{mode});return runtime;}catch(error){this.error=error.message;this.changed();return null;}}
 async flush(){if(this.pending)await this.pending;return this.lastSaveOk;}
}

export function installGameProfiles({client,getSettings,onPreview,notify}){
 const dialog=document.createElement('dialog');dialog.id='game-dialog';dialog.className='game-dialog';
 dialog.innerHTML=`<div class="dialog-heading"><div><span class="game-eyebrow">PERSONALISE EVERY SESSION</span><h2>Game profiles</h2></div><button class="quiet game-close" aria-label="Close game profiles">×</button></div>
 <div class="game-runtime"><span class="game-runtime-dot"></span><div><strong id="game-active">Saved default</strong><span id="game-detection">Automatic switching is off</span></div><button class="button small" id="game-use-default">Use default</button><button class="button small" id="game-use-auto">Automatic</button></div>
 <label class="game-auto"><input type="checkbox" id="game-auto"><span>Switch profiles when a game starts<small>2-second entry · 5-second exit · first matching profile wins</small></span></label>
 <div id="game-error" class="game-error" hidden role="status"></div>
 <div class="game-editor"><aside><div class="game-list-heading"><h3>Your games</h3><button class="button small" id="game-add">+ Add</button></div><div id="game-list"></div><p class="game-hint">Exact process names work on Windows, Linux and Proton. Empty names make a manual-only profile.</p></aside>
 <section id="game-fields"><div class="game-form-empty">Add a game to choose its appearance.</div></section></div>
 <div class="game-bottom"><span id="game-save-state">Changes save automatically.</span><div><button class="button small" id="game-reload">Reload</button><button class="button small" id="game-export">Export</button><button class="button small" id="game-import">Import</button><input type="file" id="game-file" accept="application/json,.json" hidden></div></div>
 <section class="game-statistics" id="game-statistics"></section>`;
 document.body.append(dialog);const $=s=>dialog.querySelector(s);let selected=null,runtime=null,processes=[],simulated=false;
 const games=new GameClient({client,onChange:render});
 const statistics=installStatisticsControls($('#game-statistics'),client,notify);
 const actions=new GameActions(games,report);
 const creator=installProfileCreator({client,getSettings,onPreview,notify,onSave:profile=>actions.enqueue(()=>{selected=profile.id;const cfg=structuredClone(games.record.settings);cfg.profiles.push(profile);return games.save(cfg);})});
 const selectedProfile=()=>games.record?.settings.profiles.find(p=>p.id===selected);
 function report(error){games.error=error.message||String(error);render();}
 function update(change,id=selected){return actions.enqueue(async()=>{const cfg=structuredClone(games.record.settings),p=cfg.profiles.find(p=>p.id===id);change(cfg,p);return games.save(cfg);});}
 function status(){
  $('.game-eyebrow').textContent=simulated?'SIMULATION / RECORDED WINDOWS FRAMES':'PERSONALISE EVERY SESSION';
  const active=runtime?.active;$('#game-active').textContent=active?active.name:'Saved default';
  const labels={ACTIVE:'Game detected',HOLDING:'Waiting for the game to exit',MANUAL:'Manual profile for this session',DEFAULT:'Waiting for a matching game',DISABLED:'Automatic switching is off',DETECTING:'Confirming game process',STALE:'Process scan stale · default restored',UNAVAILABLE:'Detection unavailable · default restored',WAITING:'Waiting for process scan'};
  $('#game-detection').textContent=labels[runtime?.status]||'Waiting for process scan';
  if(runtime?.mode==='default')$('#game-detection').textContent='Default appearance for this session';
  $('#game-detection').title=runtime?.error||'';
  $('#game-active').parentElement.parentElement.classList.toggle('is-active',!!active);
  const chip=document.querySelector('#games-state');if(chip)chip.textContent=active?active.name:'Default';
 }
 function render(){
  if(!dialog.open)return;
  for(const control of dialog.querySelectorAll('button,input,select'))if(!control.closest('#game-statistics,.game-media-editor'))control.disabled=false;
  status();const cfg=games.record?.settings,unavailable=!cfg||!!games.record?.error,blocked=games.busy||unavailable;
  $('#game-error').hidden=!games.error;$('#game-error').textContent=games.error||'';
  if(!games.busy)$('#game-auto').checked=!!cfg?.enabled;$('#game-auto').disabled=unavailable;
  selected=profileSelection(cfg?.profiles||[],selected,games.busy);
  const list=$('#game-list'),existing=new Map([...list.children].map(b=>[b.dataset.profile,b])),wanted=new Set();
  for(const [index,p] of (cfg?.profiles||[]).entries()){
   wanted.add(p.id);let b=existing.get(p.id);if(!b){b=document.createElement('button');b.type='button';b.dataset.profile=p.id;b.append(document.createElement('strong'),document.createElement('small'));b.addEventListener('click',()=>{if(mediaImportsBusy())return notify('Finish or cancel this video import before choosing another profile.');selected=p.id;render();});}
   b.className='game-list-item'+(p.id===selected?' selected':'');b.disabled=unavailable;b.children[0].textContent=p.name;b.children[1].textContent=p.enabled?(p.processes[0]||'Manual only'):'Disabled';if(list.children[index]!==b)list.insertBefore(b,list.children[index]||null);
  }
  for(const [id,b] of existing)if(!wanted.has(id))b.remove();
  const fields=$('#game-fields'),p=selectedProfile();
  if(p&&fields.dataset.profile!==p.id){
   fields.innerHTML=`<label class="field">Game name<input id="game-name" maxlength="60"></label><label class="field">Process names<input id="game-processes" placeholder="game.exe, native-game" maxlength="485"><small>Up to four names, separated by commas.</small></label>
    <div class="game-picker"><select id="game-running" aria-label="Running process"><option value="">Choose a running process</option></select><button class="button small" id="game-scan">Refresh processes</button><button class="button small" id="game-add-process">Add name</button></div>
    <div class="game-pair"><label class="field">Animated scene<select id="game-scene"><option value="orbit">Orbital core</option><option value="rain">Digital rain</option><option value="race">Racing lines</option><option value="crimson">Crimson flow</option><option value="weather">Weather room</option></select></label><label class="field">Accent<select id="game-accent"><option value="mint">Mint</option><option value="blue">Blue</option><option value="amber">Amber</option></select></label></div>
    <label class="game-enable"><input id="game-enabled" type="checkbox">Enable this profile</label><div class="game-layout"><strong id="game-layout-state"></strong><span>The confirmed fold and brightness stay unchanged.</span><div><button class="button small" id="game-capture">Use current widget layout</button><button class="button small" id="game-inherit">Follow saved layout</button></div></div>
    <div class="game-form-actions"><button class="button primary" id="game-preview">Preview on folded screen</button><button class="button" id="game-activate">Use for this session</button></div><div class="game-priority"><span>Match priority</span><button class="button small" id="game-up">Move up</button><button class="button small" id="game-down">Move down</button><button class="quiet game-delete" id="game-delete">Remove profile</button></div>`;
   for(const [id,title] of Object.entries(VALVE_SCENES))$('#game-scene').append(new Option(title,id));
   const mediaRoot=document.createElement('div');mediaRoot.className='game-media-editor';$('#game-scene').closest('.game-pair').after(mediaRoot);const mediaPicker=installMediaPicker(mediaRoot,client,profileMediaChange(update,p.id),notify);mediaPicker.set(p.media||'');
   $('#game-name').value=p.name;$('#game-processes').value=p.processes.join(', ');$('#game-scene').value=p.scene;$('#game-accent').value=p.accent;$('#game-enabled').checked=p.enabled;
   $('#game-layout-state').textContent=p.layout?'Captured widget layout':'Follows your saved widget layout';
   for(const name of processes){const option=document.createElement('option');option.value=name;option.textContent=name;$('#game-running').append(option);}
   $('#game-name').onchange=e=>{const name=e.target.value.trim();update((cfg,p)=>{if(!name)throw new Error('Enter a game name.');p.name=name;});};
   $('#game-processes').onchange=e=>{const value=e.target.value;update((cfg,p)=>{p.processes=processAliases(value);});};
   const folderLabel=document.createElement('label');folderLabel.className='field';folderLabel.textContent='Shared engine game folders (optional)';const folderInput=document.createElement('input');folderInput.id='game-source-folders';folderInput.value=(p.sourceGames||[]).join(', ');folderInput.placeholder='e.g. valve, gearbox, bshift';folderLabel.append(folderInput);$('#game-processes').parentElement.after(folderLabel);
   folderInput.onchange=e=>{const value=e.target.value;update((cfg,p)=>{const folders=sourceGameFolders(value);if(folders.length)p.sourceGames=folders;else delete p.sourceGames;});};
   for(const key of ['scene','accent'])$('#game-'+key).onchange=e=>{const value=e.target.value;update((cfg,p)=>{p[key]=value;});};
   $('#game-enabled').onchange=e=>{const value=e.target.checked;update((cfg,p)=>{p.enabled=value;});};
   $('#game-scan').onclick=async()=>{try{const value=await readJSON('/api/games/processes',{headers:{'X-Ryuo-Session':client.token}});processes=value.processes;render();}catch(error){report(error);}};
   $('#game-add-process').onclick=()=>{const name=$('#game-running').value;if(name)update((cfg,p)=>{p.processes=processAliases([...p.processes,name].join(','));});};
   $('#game-capture').onclick=()=>update((cfg,p)=>{const s=getSettings();p.layout=validateLayout({version:1,mode:'custom',widgets:s.layout.mode==='default'?defaultWidgets(s):s.layout.widgets});});$('#game-inherit').onclick=()=>update((cfg,p)=>{p.layout=null;});
   $('#game-preview').onclick=()=>actions.enqueue(()=>{onPreview(structuredClone(games.record.settings.profiles.find(item=>item.id===p.id)));dialog.close();return true;});
   $('#game-activate').onclick=()=>actions.enqueue(async()=>{const r=await games.setMode(p.id);if(r){runtime=r;status();notify('Game appearance active for this session.');}return !!r;});
   $('#game-delete').onclick=()=>{if(mediaImportsBusy())return notify('Finish or cancel the video import first.');update(cfg=>{cfg.profiles=cfg.profiles.filter(item=>item.id!==p.id);});};
   for(const [id,delta] of [['game-up',-1],['game-down',1]])$('#'+id).onclick=()=>update(cfg=>{const i=cfg.profiles.findIndex(item=>item.id===p.id),j=i+delta;if(j>=0&&j<cfg.profiles.length)[cfg.profiles[i],cfg.profiles[j]]=[cfg.profiles[j],cfg.profiles[i]];});
   fields.dataset.profile=p.id;
  }else if(!p){fields.replaceChildren();delete fields.dataset.profile;const empty=document.createElement('p');empty.className='game-form-empty';empty.textContent='Add a game to choose its appearance.';fields.append(empty);}
  if(p&&!games.busy){
   for(const [id,value] of [['game-name',p.name],['game-processes',p.processes.join(', ')],['game-scene',p.scene],['game-accent',p.accent]])if(document.activeElement!==$('#'+id))$('#'+id).value=value;
   if(document.activeElement!==$('#game-source-folders'))$('#game-source-folders').value=(p.sourceGames||[]).join(', ');
   $('#game-enabled').checked=p.enabled;$('#game-layout-state').textContent=p.layout?'Captured widget layout':'Follows your saved widget layout';
   const picker=$('#game-running'),previous=picker.value;picker.replaceChildren(new Option('Choose a running process',''));for(const name of processes)picker.append(new Option(name,name));picker.value=previous;
   const index=cfg.profiles.findIndex(item=>item.id===p.id);$('#game-up').disabled=index===0;$('#game-down').disabled=index===cfg.profiles.length-1;$('#game-activate').disabled=!p.enabled;
  }
  $('#game-save-state').textContent=games.busy?'Saving profile…':games.error?'Changes were not saved. The previous profile is retained.':'Changes save automatically.';
  for(const control of dialog.querySelectorAll('button,input,select')){
   if(control.closest('#game-statistics,.game-media-editor'))continue;
   if(control.matches('input[type=text],input:not([type])'))control.readOnly=blocked||!cfg;
   else if(!control.classList.contains('game-close')&&unavailable)control.disabled=true;
  }
  $('#game-add').disabled=unavailable||(cfg?.profiles.length||0)>=128;$('#game-reload').disabled=false;
 }
 function setMode(mode){return actions.enqueue(async()=>{const r=await games.setMode(mode);if(r){runtime=r;status();}return !!r;});}
 $('.game-close').onclick=()=>dialog.close();$('#game-use-default').onclick=()=>setMode('default');$('#game-use-auto').onclick=()=>setMode('auto');
 $('#game-auto').onchange=e=>{const value=e.target.checked;update(cfg=>{cfg.enabled=value;});};$('#game-reload').onclick=()=>actions.enqueue(()=>games.load(),{recover:true});
 $('#game-add').onclick=()=>{if(mediaImportsBusy())return notify('Finish or cancel the video import first.');dialog.close();creator.open();};
 $('#game-export').onclick=()=>actions.enqueue(()=>{const r=games.record,a=document.createElement('a'),url=URL.createObjectURL(new Blob([JSON.stringify({format:r.format,version:r.version,revision:r.revision,settings:r.settings},null,2)],{type:'application/json'}));a.href=url;a.download='ryuo-game-profiles.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);return true;});
 $('#game-import').title='Merge profiles by ID; keep other games and the automatic-switching preference';
 $('#game-import').onclick=()=>$('#game-file').click();$('#game-file').onchange=e=>{const file=e.target.files[0];if(!file)return;actions.enqueue(async()=>{try{if(file.size>262144)throw new Error('Profile file exceeds256 KiB.');const r=JSON.parse(await file.text());if(r.format!=='ryuo-game-profiles'||r.version!==1)throw new Error('Choose an exported RYUO game profile file.');return await games.save(mergeProfiles(games.record.settings,r.settings));}finally{e.target.value='';}});};
 document.querySelector('#open-games').addEventListener('click',async()=>{dialog.showModal();render();await Promise.all([games.load(),statistics.load()]);runtime=games.record?.runtime||runtime;render();});
 return {async flush(){if(mediaImportsBusy())await cancelMediaImports();if(dialog.contains(document.activeElement))document.activeElement.blur();return actions.flush();},updateRuntime(value,isSimulated=false){runtime=value;simulated=isSimulated;if(dialog.open)status();const chip=document.querySelector('#games-state');if(chip)chip.textContent=value?.active?.name||'Default';}};
}
