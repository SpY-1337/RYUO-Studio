'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const icons = {
 cube:'M8 3 2 6.5v7L8 17l6-3.5v-7L8 3Zm-6 3.5 6 3.6 6-3.6M8 10v7',
 canvas:'M2 2h12v14H2zM5 6h6M5 9h3M5 12h6', layers:'m8 2 7 4-7 4-7-4 7-4Zm-7 8 7 4 7-4M1 14l7 4 7-4',
 activity:'M1 9h3l2-6 4 12 2-6h3', chevron:'m4 6 4 4 4-4', check:'m3 8 3 3 7-7',
 pins:'M3 4h10v10H3zM5 1v3M8 1v3M11 1v3M5 14v3M8 14v3M11 14v3M6 7h4v4H6z',
 gpu:'M1 5h14v9H1zM15 8h2M4 5V3h6v2M6 9a2 2 0 1 0 0 .1M12 8v3',
 cpu:'M4 4h8v8H4zM6 6h4v4H6zM6 1v3M10 1v3M6 12v3M10 12v3M1 6h3M1 10h3M12 6h3M12 10h3',
 board:'M2 2h12v14H2zM5 5h4v4H5zM11 5v7M5 12h3', cloud:'M4 12a3 3 0 0 1-.2-6 4 4 0 0 1 7.6-1A3.5 3.5 0 1 1 13 12H4',
 eye:'M1 8s2-4 7-4 7 4 7 4-2 4-7 4-7-4-7-4Zm7-2a2 2 0 1 0 0 4 2 2 0 0 0 0-4',
 eyeOff:'m2 2 12 12M6 4c5-1 9 4 9 4l-2 2M10 12c-5 1-9-4-9-4l2-2', plus:'M8 3v10M3 8h10',
 device:'M2 3h9l3 3v9H2zM11 3v12M4 6h5M4 9h5M4 12h5', monitor:'M1 2h14v10H1zM8 12v4M5 16h6',
 export:'M8 11V1m-3 3 3-3 3 3M3 8H1v8h14V8h-2', undo:'M5 2 1 6l4 4M1 6h9a5 5 0 0 1 0 10',
 adjust:'M1 4h14M1 12h14M5 1v6M11 9v6', rectangle:'M1 3h14v11H1zM11 3v11', expand:'M1 6V1h5M10 1h5v5M15 10v5h-5M6 15H1v-5',
 pause:'M5 3v10M11 3v10', play:'m5 2 9 6-9 6V2Z', info:'M8 1a7 7 0 1 0 0 14A7 7 0 0 0 8 1ZM8 7v4M8 4v.3',
 arrow:'M2 8h12m-5-5 5 5-5 5', sliders:'M2 1v14M8 1v14M14 1v14M0 5h4M6 10h4M12 6h4', lock:'M3 7h10v8H3zM5 7V4a3 3 0 0 1 6 0v3',
 pin:'M8 16S2 10 2 6a6 6 0 1 1 12 0c0 4-6 10-6 10ZM8 3a2 2 0 1 0 0 4 2 2 0 0 0 0-4',
 spark:'m8 1 2 5 5 2-5 2-2 5-2-5-5-2 5-2 2-5Z', moon:'M13 10A6 6 0 0 1 6 2a6.5 6.5 0 1 0 7 8Z',
 game:'M5 5h6c2 0 3 1 3.5 3l1 5c.3 2-2 3-3 1l-1-2h-7l-1 2c-1 2-3 1-3-1l1-5C2 6 3 5 5 5ZM5 7v4M3 9h4M11 8v.2M13 10v.2',
 close:'m3 3 10 10M13 3 3 13'
};
const iconHTML = key => `<svg class="icon" viewBox="0 0 18 18" aria-hidden="true"><path d="${icons[key] || icons.cube}"/></svg>`;
function paintIcons(root=document){root.querySelectorAll('[data-icon]').forEach(el=>{el.outerHTML=iconHTML(el.dataset.icon);});}
paintIcons();

const defaults={scene:'orbit',view:'folded',accent:'mint',contrast:76,brightness:85,weather:{location:null,units:'celsius',effects:true},motion:35,paused:matchMedia('(prefers-reduced-motion: reduce)').matches,side:'storage',front:66,bend:8,angle:40,pitch:5,fold:'right',guides:false,calibrationConfirmed:false,widgets:{pins:true,gpu:true,cpu:true,board:true,side:true}};
let state=structuredClone(defaults),editorPage='studio',selectedWidget='pins';
const scenes={orbit:{name:'Observatory',profile:'Desktop scene'},rain:{name:'Rain room',profile:'Quiet scene'},race:{name:'Trackside',profile:'Gaming scene'}};
const colors={mint:'#7de9cb',blue:'#91baff',amber:'#ffc488'};
const widgetInfo={pins:['GPU pin currents','Six readings. One clear view.','All six currents stay together, before the bend.'],gpu:['GPU overview','Temperature, power and two fans.','Main GPU readings remain on the front face.'],cpu:['CPU & cooling','CPU package and named fan channel.','ASUS source names are retained; physical headers are uncalibrated.'],board:['Motherboard','Board and chipset telemetry.','Available motherboard readings come from ASUS InfoHub.'],side:['Side companion','Useful around the corner.','Local weather, Windows storage, clock or an ambient scene.']};
let latestFrame=RyuoLive.normalize(null,0),receivedAt=performance.now(),presentation=RyuoLive.present(latestFrame,0);
let animationTime=0,lastTime=performance.now(),toastTimer,revision=0,sessionToken='',settingsReady=false;
let dirty=false,saving=false,saveTimer,saveError=false,saveConflict=false,editorSession=null,recoveryDraft=null;
let sensorCategory='gpu',lastSourcePaint=0;
let displayPacket=null,displayReceivedAt=performance.now(),displayTransitMs=0,previewOnly=false;
function toast(message){$('#toast').textContent=message;$('#toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').hidden=true,4500);}
function saveLabel(message,error=false){$('#save-status').innerHTML='<i></i>';$('#save-status').append(document.createTextNode(message));$('#save-status').classList.toggle('save-error',error);}
async function readJSON(path,options={},timeoutMs=1800){const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeoutMs);try{const response=await fetch(path,{cache:'no-store',...options,signal:controller.signal});const body=await response.json();if(!response.ok){const error=new Error(body.error||'Local service unavailable');error.status=response.status;throw error;}return body;}finally{clearTimeout(timer);}}
function sessionChanged(snapshot){state=snapshot.settings;revision=snapshot.revision;dirty=snapshot.dirty;saving=snapshot.status==='saving';saveError=snapshot.status==='error';saveConflict=snapshot.status==='conflict';sync();const labels={ready:'Saved on this PC',dirty:'Unsaved changes',saving:'Saving…',error:'Not saved · Retry',conflict:'Settings conflict · Reload'};saveLabel(labels[snapshot.status],saveError||saveConflict);}
function installSettings(data){previewOnly=data.previewOnly===true;sessionToken=data.sessionToken||sessionToken;recoveryDraft=data.recoveryDraft||null;editorSession=new RyuoEditor.EditorSession(data,request=>readJSON('/api/settings',{method:'POST',headers:{'Content-Type':'application/json','X-Ryuo-Session':sessionToken},body:JSON.stringify(request)}),sessionChanged);settingsReady=true;sessionChanged(editorSession.snapshot());$('#recovery-banner').hidden=!recoveryDraft;if(data.settingsError){saveLabel('Settings need attention',true);toast(data.settingsError);}}
async function bootstrap(){try{installSettings(await readJSON('/api/bootstrap'));}catch(error){saveLabel('Settings unavailable · Retry',true);toast(error.message);}}
function edit(patch){if(!settingsReady)return toast('Wait for local settings to load.');if(recoveryDraft){sync();return toast('Restore the recovered draft or keep saved settings first.');}editorSession.edit(patch);clearTimeout(saveTimer);if(!saveConflict&&!saveError)saveTimer=setTimeout(flushSettings,350);}
async function flushSettings(){clearTimeout(saveTimer);if(!editorSession)return false;const ok=await editorSession.flush();if(!ok&&editorSession.error)toast(editorSession.error);return ok;}
async function recoverDraft(action){try{installSettings(await readJSON('/api/recovery',{method:'POST',headers:{'Content-Type':'application/json','X-Ryuo-Session':sessionToken},body:JSON.stringify({revision,action})}));toast(action==='restore'?'Recovered settings restored.':'Saved settings retained.');}catch(error){toast(error.message);}}
function currentView(){return RyuoLive.previewView(state.view,webglReady);}
window.RyuoStudio={captureDraft:()=>RyuoEditor.captureEditorDraft(editorSession,recoveryDraft),flushForClose:async()=>{const ok=await flushSettings();return{ok,draft:window.RyuoStudio.captureDraft()};}};
let closeCompletion=null;
window.RyuoStudio.beginClose=()=>{closeCompletion=null;window.RyuoStudio.flushForClose().then(result=>{closeCompletion=result;}).catch(error=>{closeCompletion={ok:false,error:error.message,draft:window.RyuoStudio.captureDraft()};});return true;};
window.RyuoStudio.closeResult=()=>closeCompletion;
async function poll(){const started=performance.now();try{const data=await readJSON('/api/snapshot');const transit=performance.now()-started;latestFrame=RyuoLive.normalize(data,transit);receivedAt=performance.now();displayPacket=data.display||null;displayReceivedAt=receivedAt;displayTransitMs=transit;acceptWeather(data.weather||null,transit);}catch(error){latestFrame=RyuoLive.normalize(null,0);latestFrame.error='Studio service disconnected';receivedAt=performance.now();displayPacket=null;displayReceivedAt=receivedAt;displayTransitMs=0;acceptWeather(null,0);}paintSourceStatus();setTimeout(poll,500);}
function paintBrightness(){
 const p=RyuoDisplay.present(displayPacket,state.brightness,performance.now()-displayReceivedAt+displayTransitMs,{ready:settingsReady,revision,dirty,saving,error:saveError,conflict:saveConflict});
 $('#brightness-status').textContent=p.message+' · Android: '+p.actual+' · panel readback: '+p.driver;
 $('#brightness-retry').disabled=!p.retry||!settingsReady||saving||!!recoveryDraft||saveConflict;
 $('#brightness').disabled=!settingsReady||!!recoveryDraft||saveConflict;
}
function sync(){
 const scene=scenes[state.scene],accent=colors[state.accent];document.documentElement.style.setProperty('--accent',accent);
 $$('[data-scene]').forEach(e=>{e.classList.toggle('active',e.dataset.scene===state.scene);if(e.classList.contains('scene-item')){e.querySelector('svg')?.remove();if(e.dataset.scene===state.scene)e.insertAdjacentHTML('beforeend',iconHTML('check'));}});
 $$('[data-accent]').forEach(e=>{e.classList.toggle('active',e.dataset.accent===state.accent);e.setAttribute('aria-pressed',e.dataset.accent===state.accent);});
 $$('[data-view]').forEach(e=>{e.classList.toggle('active',e.dataset.view===currentView());e.setAttribute('aria-pressed',e.dataset.view===currentView());e.disabled=e.dataset.view==='folded'&&!webglReady;});
 $$('[data-page]').forEach(e=>e.classList.toggle('active',e.dataset.page===editorPage));
 ['studio','profiles','sensors'].forEach(p=>$('#'+p+'-panel').hidden=p!==editorPage);
 const copy={studio:['Scene studio','Your display, from every angle.','Live readings in sight. A little atmosphere around the corner.'],profiles:['Profiles','A scene for every kind of session.','Choose a scene manually. Automatic game profiles come later.'],sensors:['Sensor library','Your system, with the sources in view.','Real values, named channels and explicit availability.']}[editorPage];
 $('#breadcrumb-page').textContent=copy[0];$('#page-title').textContent=copy[1];$('#page-description').textContent=copy[2];$('#scene-title').textContent=scene.name;$('#context-dot').className='scene-dot '+state.scene;$('#profile-tag').textContent=scene.profile;
 $('#folded-canvas').hidden=currentView()!=='folded';$('#flat-canvas').hidden=currentView()==='folded';$('#stage-mode').textContent=currentView()==='folded'?'Folded surface model':currentView()==='flat'?'Unwrapped display':'Front readability';$('.stage-caption').style.opacity=currentView()==='folded'?'1':'0';
 $('#guides').checked=state.guides;$('#pause-indicator').hidden=!state.paused;$('#motion-toggle').innerHTML=iconHTML(state.paused?'play':'pause')+(state.paused?'Resume motion':'Pause motion');
 $('#bend-width').max=Math.min(24,88-state.front);for(const[id,key,unit]of[['contrast','contrast','%'],['brightness','brightness','%'],['motion','motion','%'],['front-width','front','%'],['bend-width','bend','%'],['view-angle','angle','°'],['view-pitch','pitch','°']]){const el=$('#'+id);el.value=state[key];$('#'+id+'-value').textContent=state[key]+unit;el.style.setProperty('--fill',`${(el.value-el.min)/(el.max-el.min)*100}%`);}
 $('#side-content').value=state.side;$('#fold-side').value=state.fold;$('#widget-count').textContent=Object.values(state.widgets).filter(Boolean).length;
 $$('.widget-row').forEach(e=>{const key=e.dataset.widget;e.classList.toggle('off',!state.widgets[key]);e.classList.toggle('selected',key===selectedWidget);const toggle=e.querySelector('.visibility');toggle.setAttribute('aria-checked',state.widgets[key]);toggle.innerHTML=iconHTML(state.widgets[key]?'eye':'eyeOff');});
 const info=widgetInfo[selectedWidget];$('#selected-widget-title').textContent=info[0];$('#selected-widget-subtitle').textContent=info[1];$('#placement-help').textContent=info[2];$('.selected-icon').innerHTML=iconHTML(selectedWidget==='side'?'cloud':selectedWidget);
 $('.placement').innerHTML=iconHTML('lock')+(selectedWidget==='side'?'Side companion':'Front safe area');$('.map-front').style.width=state.front+'%';$('.map-bend').style.width=state.bend+'%';$('.placement-map').style.flexDirection=state.fold==='left'?'row-reverse':'row';
 const confirmed=editorSession?.snapshot().persistedCalibration===true,pending=state.calibrationConfirmed&&!confirmed;
 $('#geometry-status').innerHTML='<span></span>'+(confirmed?'PC alignment confirmed':pending?'Alignment not saved':'Geometry not calibrated');$('#calibration-message').textContent=confirmed?'Saved as your default view. Geometry edits clear confirmation.':pending?'Alignment is a draft until saving succeeds. Use Retry if saving failed.':'Match the physical front boundary and viewing angle, then confirm. Geometry changes clear confirmation.';$('#confirm-calibration').textContent=confirmed?'Alignment confirmed':pending?'Retry confirmation':'Confirm alignment';$('#confirm-calibration').disabled=confirmed||saving;
 paintBrightness();
 if(typeof syncWeather==='function')syncWeather();
 if(typeof rebuildMesh==='function')rebuildMesh();renderSensors();
}
function fmt(value,digits=0){return typeof value==='number'&&Number.isFinite(value)?value.toLocaleString('en-GB',{minimumFractionDigits:digits,maximumFractionDigits:digits}):'—';}
function paintSourceStatus(){
 paintBrightness();syncWeather();
 presentation=RyuoLive.present(latestFrame,performance.now()-receivedAt);
 const p=presentation;$('#gpu-source-status').textContent=p.gpuStatus;$('#host-source-status').textContent=p.hostStatus;$('#source-age').textContent=p.gpuAgeMs===null?'—':fmt(p.gpuAgeMs/1000,1)+' s';
 $('#connection-status').textContent=p.gpuStatus==='LIVE'?'Live sensors':p.hostStatus==='LIVE'?'InfoHub live · GPU unavailable':'Sources unavailable';
 $('.sample-pill').classList.toggle('live',p.gpuStatus==='LIVE');$('#source-error').textContent=p.gpuStatus==='LIVE'?'':p.error||'Waiting for the existing GPU collector.';
 const c=p.diagnosticConfig;$('#diagnostic-settings').textContent=c?`Collector diagnostics: mean ≥ ${fmt(c.minimumMeanA,1)} A, deviation ≥ ${fmt(c.deviationPct)}%, spread ≥ ${fmt(c.spreadA,1)} A, sustained ${fmt(c.persistSeconds)} s. Read-only in Studio.`:'Waiting for collector diagnostic settings.';
 const description=p.gpuStatus==='LIVE'?`Live GPU pin currents, amperes: ${p.pins.map(v=>fmt(v.currentA,2)).join(', ')}. GPU ${fmt(p.gpu.temperatureC,1)} degrees Celsius. ${p.imbalance.state}.`:'GPU '+p.gpuStatus+'. Pin current values cleared.';
 $('#folded-canvas').setAttribute('aria-label',description);$('#flat-canvas').setAttribute('aria-label',description);$('.preview-panel').dataset.sequence=p.sequence??'';
 renderSensors();
}
function sensorRow(title,value,description,status){const row=document.createElement('div');row.className='sensor-detail';const content=document.createElement('span'),name=document.createElement('strong'),sub=document.createElement('small'),badge=document.createElement('span');name.textContent=title+' · '+value;sub.textContent=description;content.append(name,sub);badge.className='source-badge '+(status==='LIVE'?'':status==='Later'?'planned':'unavailable');badge.textContent=status;row.append(content,badge);return row;}
function renderSensors(){
 if(!$('#sensor-details'))return;
 $$('[data-category]').forEach(e=>e.classList.toggle('active',e.dataset.category===sensorCategory));
 const p=presentation,s=p.system,rows=[];
 const add=(title,value,unit,description,status,digits=0)=>rows.push([title,fmt(value,digits)+unit,description,RyuoLive.metricStatus(status,value)]);
 if(sensorCategory==='gpu'){
  for(const pin of p.pins)add('Pin '+pin.pin,pin.currentA,' A',fmt(pin.voltageV,2)+' V · peak '+fmt(pin.peakA,2)+' A',p.gpuStatus,2);
  add('GPU',p.gpu.temperatureC,' °C','Existing NVAPI / NVML collector',p.gpuStatus,1);
  add('Board power',p.gpu.powerW,' W','Whole-board measurement; separate from connector power',p.gpuStatus,1);
  for(const fan of p.gpu.fans)add('GPU fan '+fan.fan,fan.rpm,' RPM',fmt(fan.percent)+'% · driver channel',p.gpuStatus);
  add('Memory temperature',p.gpu.memoryTemperatureC,' °C','Optional driver reading',p.gpuStatus);
  add('Hotspot temperature',p.gpu.hotspotTemperatureC,' °C','Optional driver reading',p.gpuStatus);
 }else if(sensorCategory==='cpu'){
  add('CPU package',s.cpu.packageTemperatureC,' °C','ASUS InfoHub STATE',p.hostStatus);
  add('CPU sensor',s.cpu.temperatureC,' °C','Separate vendor CPU reading',p.hostStatus);
  add('CPU load',s.cpu.loadPercent,'%','ASUS InfoHub STATE',p.hostStatus);
  add('CPU power',s.cpu.powerW,' W','ASUS InfoHub STATE',p.hostStatus);
  for(const f of s.fans)add(f.name,f.rpm,' RPM','Vendor name; physical header not calibrated',p.hostStatus);
 }else if(sensorCategory==='board'){
  add('Motherboard',s.motherboard.temperatureC,' °C','ASUS InfoHub STATE',p.hostStatus);
  add('Chipset',s.motherboard.chipsetTemperatureC,' °C','ASUS InfoHub STATE',p.hostStatus);
  add('Memory load',s.memory.loadPercent,'%','ASUS InfoHub STATE',p.hostStatus);
 }else if(sensorCategory==='storage'){
  for(const d of p.storage)add(d.id,d.freeBytes/2**30,' GiB free',fmt(d.totalBytes/2**30,1)+' GiB total · Windows fixed drive','LIVE',1);
  add('Disk activity',s.disk.activityPercent,'%','ASUS aggregate activity',p.hostStatus);
  rows.push(['Read / write speed','—','Vendor speed units not yet verified','Unavailable']);
 }else{const w=weatherPresentation();rows.push(['Local weather',w.locationName+' · '+w.condition,w.status==='LIVE'?fmt(w.temperature,1)+w.unit+' · Open-Meteo forecast':w.statusLabel,w.status],['Game detection','Not connected','Manual scenes work; game integrations follow later','Later']);}
 $('#sensor-details').replaceChildren(...rows.map(r=>sensorRow(...r)));
}
$$('[data-scene]').forEach(e=>e.addEventListener('click',()=>edit({scene:e.dataset.scene})));
$$('[data-profile]').forEach(e=>e.addEventListener('click',()=>edit({scene:e.dataset.profile})));
$$('[data-page]').forEach(e=>e.addEventListener('click',()=>{editorPage=e.dataset.page;sync();}));
$$('[data-view]').forEach(e=>e.addEventListener('click',()=>edit({view:e.dataset.view})));
$$('[data-accent]').forEach(e=>e.addEventListener('click',()=>edit({accent:e.dataset.accent})));
$$('.widget-row').forEach(e=>e.addEventListener('click',event=>{if(event.target.closest('.visibility'))edit({widgets:{...state.widgets,[e.dataset.widget]:!state.widgets[e.dataset.widget]}});else{selectedWidget=e.dataset.widget;sync();}}));
$$('.visibility').forEach(e=>{e.tabIndex=0;e.addEventListener('keydown',event=>{if(event.key===' '||event.key==='Enter'){event.preventDefault();e.click();}});});
for(const[id,key]of[['contrast','contrast'],['brightness','brightness'],['motion','motion'],['front-width','front'],['bend-width','bend'],['view-angle','angle'],['view-pitch','pitch']])$('#'+id).addEventListener('input',e=>edit({[key]:Number(e.target.value)}));
$('#brightness-retry').addEventListener('click',async()=>{if(!settingsReady||saving||saveConflict||recoveryDraft)return;edit({brightness:state.brightness});await flushSettings();});
$('#guides').addEventListener('change',e=>edit({guides:e.target.checked}));
$('#motion-toggle').addEventListener('click',()=>edit({paused:!state.paused}));
$('#side-content').addEventListener('change',e=>{selectedWidget='side';edit({side:e.target.value,widgets:{...state.widgets,side:true}});});
$('#fold-side').addEventListener('change',e=>edit({fold:e.target.value}));
$('#open-calibration').addEventListener('click',()=>{$('#calibration').open=!$('#calibration').open;$('#calibration').scrollIntoView({block:'nearest',behavior:'smooth'});});
$('#confirm-calibration').addEventListener('click',async()=>{await flushSettings();if(saving||dirty||saveError){toast('Save the geometry first, then confirm alignment.');return;}edit({calibrationConfirmed:true});await flushSettings();});
$('#browse-widgets').addEventListener('click',()=>{editorPage='sensors';sync();});
$('.brand').addEventListener('click',e=>{e.preventDefault();editorPage='studio';sync();});
$('#about').addEventListener('click',()=>$('#about-dialog').showModal());$('.dialog-close').addEventListener('click',()=>$('#about-dialog').close());$('#about-done').addEventListener('click',()=>$('#about-dialog').close());
$('#fullscreen').addEventListener('click',()=>{document.body.classList.toggle('enlarged');$('#fullscreen').setAttribute('aria-label',document.body.classList.contains('enlarged')?'Close enlarged preview':'Enlarge preview');});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){document.body.classList.remove('enlarged');$('#fullscreen').setAttribute('aria-label','Enlarge preview');}});
$('#reset').addEventListener('click',()=>edit({scene:'orbit',accent:'mint',contrast:76,motion:35,paused:defaults.paused,widgets:structuredClone(defaults.widgets)}));
$('#save-status').addEventListener('click',()=>{if(saveConflict||!settingsReady)bootstrap();else if(dirty){saveError=false;flushSettings();}});
$('#restore-draft').addEventListener('click',()=>recoverDraft('restore'));$('#discard-draft').addEventListener('click',()=>recoverDraft('discard'));
$('#export').addEventListener('click',async()=>{await flushSettings();if(dirty||saving||saveError)return toast('Save your current settings before exporting.');const link=document.createElement('a');link.href='/api/export';link.download='ryuo-studio-settings.json';link.click();});
$$('[data-category]').forEach(e=>e.addEventListener('click',()=>{sensorCategory=e.dataset.category;renderSensors();}));
window.addEventListener('DOMContentLoaded',()=>{bootstrap();poll();});
