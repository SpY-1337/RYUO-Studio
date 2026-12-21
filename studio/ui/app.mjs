import {createWidgetPainter,widgetValue as metricValue} from './widget-painter.mjs';
import {SCREEN,TYPES,defaultLayout,defaultWidgets,constrain,move,resize,diagnostics,addWidget,validateLayout,history} from './layout-model.mjs';
import {createFoldRenderer} from './fold-renderer.mjs';
import {StudioClient,readJSON,flushStudioClose,coolerLinkLabel} from './studio-client.mjs';
import {createLegacyPainter} from './legacy-painter.mjs';
import {installSettingsControls} from './settings-controls.mjs';
import {installFirmwareControls} from './firmware-controls.mjs';
import {installGameProfiles,profilePreview} from './game-profiles.mjs';
import {installStandalone,paintStandalone} from './standalone.mjs';
import {VALVE_SCENES} from './valve-scenes.mjs';
import {PIN_STYLES} from './pin-styles.mjs';
import {groupPinWidgets,expandPinGroups,restylePinGroup} from './pin-group-model.mjs';
import {SENSOR_CATALOG} from './sensor-catalog.mjs';
import {installBackgroundLibrary} from './background-library.mjs';
import {presetFromSearch} from './show-model.mjs';

const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
for(const [id,title] of Object.entries(VALVE_SCENES))$('#scene-choice').append(new Option(title,id));
const icons={
 help:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-1 .5-1 1.2-1 1.7M12 16h.01"/>',
 settings:'<path d="M4 7h16M4 17h16M9 3v8M15 13v8"/>',
 reset:'<path d="M4 10a8 8 0 1 1 1 7M4 4v6h6"/>',
 save:'<path d="M4 3h13l4 4v14H3V3h1Zm3 0v7h10V3M7 21v-7h10v7M14 3v4"/>',
 undo:'<path d="m8 5-5 5 5 5M3 10h11a6 6 0 0 1 6 6v2"/>',
 redo:'<path d="m16 5 5 5-5 5m5-5H10a6 6 0 0 0-6 6v2"/>',
 layout:'<rect x="2" y="5" width="20" height="14" rx="1"/><path d="M14 5v14M17 5v14"/>',
 fold:'<path d="M3 5h11l7 4v12l-7-4H3ZM14 5v12M3 9h11l7 4"/>',
 guides:'<rect x="5" y="5" width="14" height="14" stroke-dasharray="2 3"/><path d="M12 2v20M2 12h20"/>',
 sun:'<circle cx="12" cy="12" r="4"/><path d="M12 1v2m0 18v2M1 12h2m18 0h2M4.2 4.2l1.4 1.4m12.8 12.8 1.4 1.4M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/>',
 check:'<path d="m5 12 4 4L20 5"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
 pins:'<path d="M5 6h14v12H5ZM8 2v4m4-4v4m4-4v4M8 18v4m4-4v4m4-4v4M9 10v4m3-4v4m3-4v4"/>',
 shield:'<path d="m12 2 8 3v7c0 4-4 7-8 10-4-3-8-6-8-10V5ZM8 12l3 3 5-6"/>',
 move:'<path d="M12 2v20M2 12h20M8 6l4-4 4 4m-8 12 4 4 4-4M6 8l-4 4 4 4m12-8 4 4-4 4"/>',
 info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
 desktop:'<rect x="2" y="3" width="20" height="14" rx="1"/><path d="M8 21h8m-4-4v4"/>',
 close:'<path d="m5 5 14 14M5 19 19 5"/>',
 pause:'<path d="M8 4v16M16 4v16"/>',
 play:'<path d="m8 4 12 8-12 8Z"/>',
 seat:'<path d="M7 3v12h11M6 8H4v11h15v-7M7 19v3m10-3v3"/>'
};
function icon(name){return '<svg viewBox="0 0 24 24" aria-hidden="true">'+(icons[name]||icons.layout)+'</svg>';}
function fillIcons(root=document){root.querySelectorAll('[data-icon]').forEach(n=>{n.innerHTML=icon(n.dataset.icon);});}
fillIcons();
let settings={scene:'orbit',view:'flat',accent:'mint',contrast:76,motion:35,paused:false,front:60,bend:22,fold:'right',angle:56,pitch:30,guides:true,calibrationConfirmed:false,brightness:85,side:'weather',widgets:{pins:true,gpu:true,cpu:true,board:true,side:true},weather:{location:null,units:'celsius',effects:true},layout:defaultLayout()};
function visualModel(s){return{version:1,mode:s.layout.mode,scene:s.scene,brightness:s.brightness,widgets:groupPinWidgets(s.layout.mode==='default'?defaultWidgets(s):s.layout.widgets)};}
let layout=visualModel(settings),saved=null,clientState=null,loaded=false,gamePreview=null;
const timeline=history(layout);
let selectedId='gpu-pins',view='flat',guides=true,motionPaused=matchMedia('(prefers-reduced-motion: reduce)').matches;
let drag=null,mode='unavailable',received=performance.now(),transitMs=0,packet=null,normalized=globalThis.RyuoLive.normalize(null,0),presentation=globalThis.RyuoLive.present(normalized,0),weather=globalThis.RyuoWeather.present(null,null,'celsius',0);
let toastTimer,clock=0,lastFrame=performance.now(),lastPaint=0,lastDetail=0;
const canvas=$('#screen-texture'),ctx=canvas.getContext('2d',{alpha:false});
let foldRenderer=null;
const calibration={front:60,bend:22,fold:'right',angle:56,pitch:30},legacyPainter=createLegacyPainter(ctx);
try{foldRenderer=createFoldRenderer($('#folded-canvas'),canvas,calibration);}catch{}
const client=new StudioClient({onChange:acceptSettings});
const settingsControls=installSettingsControls({client,getSettings:()=>settings,getSnapshot:()=>clientState,notify,save});
const syncSettingsControls=()=>settingsControls.sync();
const firmwareControls=installFirmwareControls({client,notify});
const games=installGameProfiles({client,getSettings:()=>settings,onPreview:setGamePreview,notify});
const standalone=installStandalone({client,onPreview:setGamePreview,notify});
const backgrounds=installBackgroundLibrary({client,getSettings:()=>settings,onPreview:setGamePreview,notify});
const allEditors={flush:async()=>{await backgrounds.flush();return games.flush();}};
window.RyuoStudio={isFirmwareBusy:()=>firmwareControls.isBusy(),captureDraft:()=>client.captureDraft(),beginClose:()=>{client.completion=null;flushStudioClose(client,allEditors).then(result=>{client.completion=result;}).catch(()=>{client.completion={ok:false,draft:client.captureDraft(),firmwareBusy:firmwareControls.isBusy()};});return true;},closeResult:()=>client.closeResult(),flushForClose:()=>flushStudioClose(client,allEditors)};
function setGamePreview(profile){gamePreview=profile;$('#game-preview-banner').hidden=!profile;$('#game-preview-label').textContent=profile?'Previewing '+profile.name+' · saved layout and cooler unchanged':'';document.body.classList.toggle('preview-mode',!!profile);for(const selector of ['.properties','.scene-section','#widget-targets'])$(selector).inert=!!profile;if(profile)setView('folded',false);sync();}
$('#game-preview-end').addEventListener('click',()=>setGamePreview(null));
$('#save-preview-image').addEventListener('click',()=>{
 const source=view==='folded'?$('#folded-canvas'):canvas;if(view==='folded')foldRenderer?.draw();
 source.toBlob(blob=>{if(!blob)return notify('Preview image could not be saved.');const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='ryuo-'+(gamePreview?.name||'preview').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')+'-'+view+'.png';link.click();setTimeout(()=>URL.revokeObjectURL(url),5000);},'image/png');
});
function acceptSettings(snapshot){
 clientState=snapshot;if(!snapshot.settings)return;
 const sameDraft=loaded&&layout.mode==='custom'&&snapshot.settings.layout.mode==='custom'&&JSON.stringify(validateLayout({version:1,mode:'custom',widgets:expandPinGroups(layout.widgets)}))===JSON.stringify(snapshot.settings.layout);
 settings=snapshot.settings;layout=sameDraft?{...layout,scene:settings.scene,brightness:settings.brightness}:visualModel(settings);saved=JSON.stringify(visualModel(snapshot.saved));
 Object.assign(calibration,{front:settings.front,bend:settings.bend,fold:settings.fold,angle:settings.angle,pitch:settings.pitch});
 if(!loaded){loaded=true;selectedId=layout.widgets.find(w=>w.type==='pin-group')?.id||layout.widgets[0]?.id||null;timeline.reset(layout);setView(settings.view==='folded'?'folded':'flat',false);}
 motionPaused=settings.paused||matchMedia('(prefers-reduced-motion: reduce)').matches;guides=settings.guides;sync();syncMotion();syncSettingsControls();
}
function wireLayout(){return validateLayout({version:1,mode:layout.mode,widgets:layout.mode==='default'?[]:expandPinGroups(layout.widgets)});}
function stage(){if(gamePreview)return;try{client.edit({layout:wireLayout(),scene:layout.scene,brightness:Math.round(layout.brightness)});}catch(error){notify(error.message);}}
function editSettings(patch){if(gamePreview)return;try{client.edit(patch);}catch(error){notify(error.message);}}

function notify(message){clearTimeout(toastTimer);$('#toast').textContent=message;$('#toast').hidden=false;toastTimer=setTimeout(()=>{$('#toast').hidden=true;},3500);}
function getSelected(){return layout.widgets.find(w=>w.id===selectedId);}
function setControl(selector,value){const control=$(selector);if(document.activeElement!==control)control.value=value;}
function commit(next,forceDefault=false){if(gamePreview)return;if(!loaded)return notify('Wait for settings to load.');if(!forceDefault&&JSON.stringify(next.widgets)!==JSON.stringify(layout.widgets))next={...next,mode:'custom'};timeline.push(next);layout=structuredClone(next);stage();sync();}
function setSelected(id){selectedId=id;showPanel('inspector');sync();}
function patchSelected(patch,transient=false){const selected=getSelected();if(!selected)return;const next={...layout,mode:'custom',widgets:layout.widgets.map(w=>w.id===selectedId?constrain({...w,...patch}):w)};if(transient){layout=next;stage();sync();}else commit(next);}
function sync(){
 const selected=getSelected(),visible=gamePreview?visualModel(profilePreview(settings,gamePreview)):layout,warnings=diagnostics(visible.widgets,settings),dirty=!!clientState?.dirty;
 $('#layout-title').textContent=gamePreview?gamePreview.name+' · preview':layout.mode==='default'?'Confirmed default':'Custom layout';
 $('#draft-state').textContent=!loaded?'Loading settings':clientState?.status==='conflict'?'Conflict · reload':clientState?.status==='error'?'Not saved · retry':clientState?.status==='saving'?'Saving…':dirty?'Changes not applied':'Saved on this computer';
 const blocked=!loaded||!!gamePreview||!!clientState?.recovery||!!clientState?.settingsError||clientState?.status==='conflict';
 $('#open-games').disabled=!loaded;$('#open-settings').disabled=!!gamePreview;
 $('#save').disabled=$('#apply-settings').disabled=blocked||clientState?.status==='saving';$('#reset').disabled=blocked;$('#brightness').disabled=blocked||client.previewOnly;
 $('#notice-banner').hidden=!clientState?.recovery&&!clientState?.settingsError&&!['error','conflict'].includes(clientState?.status)&&!client.previewOnly;
 $('#notice-text').textContent=clientState?.recovery?(clientState.recoveryConflict?'A recovered draft conflicts with newer saved settings. Keep the saved settings or explicitly replace them.':'A draft was recovered from the last session.'):clientState?.settingsError||clientState?.error||(client.previewOnly?'Desktop preview · device settings and brightness are unchanged.':'');
 $('#recover-draft').textContent=clientState?.recoveryConflict?'Replace newer settings…':'Restore draft';
 $('#recover-draft').hidden=$('#discard-draft').hidden=!clientState?.recovery;$('#reload-settings').hidden=clientState?.status!=='conflict';
 $('#undo').disabled=!timeline.canUndo;$('#redo').disabled=!timeline.canRedo;
 $('#brightness').value=layout.brightness;$('#brightness-value').textContent=layout.brightness+'%';
 $$('.scene-card').forEach(b=>{const active=b.dataset.scene===layout.scene;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
 syncTargets();
 const status=$('#placement-status');status.classList.toggle('warning',warnings.length>0);
 status.children[0].innerHTML=icon(warnings.length?'info':'check');
 status.children[1].textContent=warnings.length?warnings[0].text+(warnings.length>1?' (+'+(warnings.length-1)+' more)':''):'All six pin readings stay on the front.';
 status.title=warnings.map(w=>w.text).join('\n');status.querySelector('.subtle').textContent='Front '+settings.front+'% · bend '+settings.bend+'%';
 $('#calibration-status').textContent=clientState?.persistedCalibration?'Fold calibration confirmed':settings.calibrationConfirmed?'Confirmation not applied':'Calibration needs checking';
 $('.preview-area').classList.toggle('guides-off',!guides);$('#show-guides').classList.toggle('active',guides);$('#show-guides').setAttribute('aria-pressed',String(guides));
 const f=settings.front,b=settings.bend,left=settings.fold==='left',boundary=left?100-f:f,bendBoundary=left?100-f-b:f+b;
 $('.surface-labels').style.gridTemplateColumns=(left?[100-f-b,b,f]:[f,b,100-f-b]).map(v=>v+'%').join(' ');$('.surface-labels').children[0].textContent=left?'Left face':'Front · critical readings';$('.surface-labels').children[2].textContent=left?'Front · critical readings':'Right face';
 $('.front-guide').style.left=boundary+'%';$('.bend-guide').style.left=bendBoundary+'%';$('.surface-ruler').children[1].style.left=boundary+'%';$('.surface-ruler').children[1].textContent=Math.round(2240*boundary/100);$('.surface-ruler').children[2].style.left=bendBoundary+'%';$('.surface-ruler').children[2].textContent=Math.round(2240*bendBoundary/100);
 $('#folded-note > div > span').textContent=(left?'Left':'Right')+' fold · '+settings.angle+'° view · '+settings.pitch+'° elevation';
 $('#inspector-content').hidden=!selected;$('#empty-selection').hidden=!!selected;
 $('#delete').disabled=!selected;$('#selected-name').textContent=selected?.title||'No widget selected';
 $('#selected-source').textContent=selected?sourceName(selected):'Select one on the canvas';
 if(selected){
  setControl('#widget-title',selected.title);
  $('#widget-title').disabled=!!selected.legacy;
  $('#pin-style-field').hidden=selected.type!=='pin-group';
  $('#pin-style').value=selected.legacy?'confirmed':selected.style;
  $('#pin-style-note').textContent=selected.legacy?'Your confirmed positions are preserved. Choose a style to replace the six cards with one panel.':PIN_STYLES[selected.style]?.description||'';
  syncSensorControls(selected);
  for(const key of ['x','y','w','h']){setControl('#widget-'+key,Math.round(selected[key]*100)/100);$('#widget-'+key).max=['x','w'].includes(key)?SCREEN.width:SCREEN.height;}
  $('#widget-w').min=TYPES[selected.type].minW;$('#widget-h').min=TYPES[selected.type].minH;
  $('#text-scale').value=selected.textScale;$('#text-scale-value').value=selected.textScale+'%';
  const frontWidth=2240*settings.front/100,frontStart=settings.fold==='left'?2240-frontWidth:0,offFront=['pin','pin-group'].includes(selected.type)&&(selected.x<frontStart||selected.x+selected.w>frontStart+frontWidth);
  const conflict=warnings.find(w=>w.id===selected.id&&w.kind==='overlap');
  const advice=$('#position-advice');advice.classList.toggle('warning',offFront||!!conflict);
  advice.querySelector('strong').textContent=offFront?'Crosses the fold':conflict?'Overlapping widgets':selected.x>=frontStart&&selected.x+selected.w<=frontStart+frontWidth?'On the front face':'On the bend / side face';
  advice.querySelector('p').textContent=offFront?'Allowed, but this pin may be harder to read from your seat.':conflict?conflict.text:selected.type==='pin'?'Critical readings remain visible from your seat.':'Check the folded view to judge visibility.';
 }
 syncReading();
}
function sourceName(w){return {pin:'GPU connector current','pin-group':'Six measured GPU pin currents',metric:'Optional system sensor','system-fan':'Exact named motherboard channel',temperature:'GPU sensor',power:'GPU sensor',fans:'GPU fan channels',connector:'Six-channel comparison',cpu:'CPU sensor',pump:'Original named pump channel',board:'Motherboard sensor',weather:(weather.locationName||'Local weather')+' · Open-Meteo',storage:'Drive capacity',clock:'Local time'}[w.type];}
function syncSensorControls(w){
 $('#sensor-choice-field').hidden=w?.type!=='metric';$('#fan-channel-field').hidden=w?.type!=='system-fan';
 if(w?.type==='metric')$('#sensor-choice').value=w.sensor;
 if(w?.type==='system-fan'){
  const names=[...new Set([w.channel,...presentation.system.fans.map(f=>f.name)])].filter(Boolean),control=$('#fan-channel');
  if(control.dataset.names!==JSON.stringify(names)){control.replaceChildren(...names.map(name=>new Option(name,name)));control.dataset.names=JSON.stringify(names);}
  control.value=w.channel;
 }
}
function syncTargets(){
 const root=$('#widget-targets'),existing=new Map([...root.children].map(n=>[n.dataset.widgetId,n]));
 for(const w of layout.widgets){
  let node=existing.get(w.id);
  if(!node){node=document.createElement('div');node.className='widget-target';node.dataset.widgetId=w.id;node.tabIndex=0;node.setAttribute('role','group');
   const caption=document.createElement('span');caption.className='widget-caption';node.append(caption);
   const handle=document.createElement('button');handle.type='button';handle.className='resize-handle';node.append(handle);
   node.addEventListener('pointerdown',beginGesture);node.addEventListener('pointermove',updateGesture);node.addEventListener('pointerup',endGesture);node.addEventListener('pointercancel',cancelGesture);
   node.addEventListener('focus',()=>{if(selectedId!==w.id)setSelected(w.id);});root.append(node);
  }
  existing.delete(w.id);Object.assign(node.style,{left:w.x/SCREEN.width*100+'%',top:w.y/SCREEN.height*100+'%',width:w.w/SCREEN.width*100+'%',height:w.h/SCREEN.height*100+'%'});
  node.classList.toggle('selected',w.id===selectedId);node.classList.toggle('bend-warning',diagnostics([w],settings).some(d=>d.kind==='bend'));node.setAttribute('aria-disabled',String(!loaded));
  node.setAttribute('aria-label',w.title+' · '+Math.round(w.x)+', '+Math.round(w.y)+' px · '+Math.round(w.w)+' by '+Math.round(w.h)+' px. Arrow keys move; Delete removes.');
  node.querySelector('.widget-caption').textContent=w.title+' · drag to move';node.querySelector('.resize-handle').setAttribute('aria-label','Resize '+w.title);node.querySelector('.resize-handle').title='Resize '+w.title;
 }
 existing.forEach(n=>n.remove());
}
function beginGesture(e){
 if(gamePreview||view!=='flat'||e.button!==0||!loaded||clientState?.recovery||clientState?.settingsError||clientState?.status==='conflict')return;
 const node=e.currentTarget,w=layout.widgets.find(w=>w.id===node.dataset.widgetId);if(!w)return;
 e.preventDefault();setSelected(w.id);node.focus({preventScroll:true});
 drag={pointerId:e.pointerId,id:w.id,kind:e.target.closest('.resize-handle')?'resize':'move',origin:{...w},before:structuredClone(layout),clientX:e.clientX,clientY:e.clientY,rect:$('#flat-surface').getBoundingClientRect(),moved:false};
 node.setPointerCapture(e.pointerId);
}
function updateGesture(e){
 if(!drag||e.pointerId!==drag.pointerId)return;
 const dx=(e.clientX-drag.clientX)*SCREEN.width/drag.rect.width,dy=(e.clientY-drag.clientY)*SCREEN.height/drag.rect.height,snap=$('#snap').checked?10:0;
 if(!drag.moved&&Math.hypot(dx,dy)<1)return;drag.moved=true;
 const next=drag.kind==='resize'?resize(drag.origin,dx,dy,snap):move(drag.origin,dx,dy,snap);
 layout={...layout,mode:'custom',widgets:layout.widgets.map(w=>w.id===drag.id?next:w)};stage();sync();
}
function endGesture(e){if(!drag||e.pointerId!==drag.pointerId)return;updateGesture(e);const moved=drag.moved;drag=null;if(moved)commit(layout);}
function cancelGesture(e){if(!drag||e&&e.pointerId!==drag.pointerId)return;layout=drag.before;drag=null;stage();sync();}
$('#flat-surface').addEventListener('pointerdown',e=>{if(!e.target.closest('.widget-target')){selectedId=null;sync();}});

function showPanel(name){
 for(const item of ['inspector','library']){const active=item===name;$('#'+item).hidden=!active;$('#'+item+'-tab').classList.toggle('active',active);$('#'+item+'-tab').setAttribute('aria-selected',String(active));$('#'+item+'-tab').tabIndex=active?0:-1;}
}
$('#inspector-tab').addEventListener('click',()=>showPanel('inspector'));$('#library-tab').addEventListener('click',()=>showPanel('library'));$('#open-library').addEventListener('click',()=>showPanel('library'));
$('.property-tabs').addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();const name=e.key==='Home'?'inspector':e.key==='End'?'library':e.target.id==='inspector-tab'?'library':'inspector';showPanel(name);$('#'+name+'-tab').focus();});
function setView(next,persist=true){
 if(next==='folded'&&!foldRenderer){notify('3D preview is unavailable in this browser. The flat editor still works.');return;}
 view=next;$('#flat-fit').hidden=view!=='flat';$('#folded-canvas').hidden=view!=='folded';$('#folded-note').hidden=view!=='folded';$('#snap').disabled=view!=='flat';
 $('#mode-instruction').textContent=view==='flat'?'Drag a widget to move it. Pull its corner to resize.':'The same layout, wrapped onto your calibrated display.';
 $$('.view-button').forEach(b=>{const active=b.dataset.view===view;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
 if(persist&&loaded)editSettings({view:next});
}
$$('.view-button').forEach(b=>b.addEventListener('click',()=>setView(b.dataset.view)));$('#return-arrange').addEventListener('click',()=>setView('flat'));
$('#show-guides').addEventListener('click',()=>editSettings({guides:!guides}));
for(const key of ['x','y','w','h']){
 const control=$('#widget-'+key);
 control.addEventListener('input',e=>{const value=e.target.valueAsNumber;if(Number.isFinite(value))patchSelected({[key]:value},true);});
 control.addEventListener('change',()=>commit(layout));
 control.addEventListener('blur',()=>{commit(layout);control.value=getSelected()?.[key]??'';});
}
$('#widget-title').addEventListener('input',e=>{const w=getSelected();if(w)patchSelected({title:e.target.value.trim().slice(0,45)||TYPES[w.type].name},true);});
$('#widget-title').addEventListener('change',()=>commit(layout));$('#widget-title').addEventListener('blur',()=>{commit(layout);$('#widget-title').value=getSelected()?.title||'';});
$('#text-scale').addEventListener('input',e=>patchSelected({textScale:Number(e.target.value)},true));$('#text-scale').addEventListener('change',()=>commit(layout));
for(const [value,spec] of Object.entries(PIN_STYLES))$('#pin-style').append(new Option(spec.name,value));
$('#pin-style').addEventListener('change',e=>{const w=getSelected();if(w?.type!=='pin-group'||!Object.hasOwn(PIN_STYLES,e.target.value))return;commit({...layout,mode:'custom',widgets:layout.widgets.map(item=>item.id===w.id?restylePinGroup(w,e.target.value):item)});});
for(const [value,spec] of Object.entries(SENSOR_CATALOG))$('#sensor-choice').append(new Option(spec.name,value));
$('#sensor-choice').addEventListener('change',e=>{if(getSelected()?.type==='metric')patchSelected({sensor:e.target.value,title:SENSOR_CATALOG[e.target.value].name});});
$('#fan-channel').addEventListener('change',e=>{if(getSelected()?.type==='system-fan')patchSelected({channel:e.target.value});});
$('#delete').addEventListener('click',removeSelected);
function removeSelected(){const current=getSelected();if(!current)return;const name=current.title;selectedId=null;commit({...layout,widgets:layout.widgets.filter(w=>w.id!==current.id)});notify(name+' removed. Undo restores it.');}
function undo(){if(gamePreview)return;layout=timeline.undo();stage();sync();}function redo(){if(gamePreview)return;layout=timeline.redo();stage();sync();}
$('#undo').addEventListener('click',undo);$('#redo').addEventListener('click',redo);
$('#brightness').addEventListener('input',e=>{layout={...layout,brightness:Number(e.target.value)};stage();sync();});$('#brightness').addEventListener('change',()=>commit(layout));
$$('.scene-card').forEach(b=>b.addEventListener('click',()=>commit({...layout,scene:b.dataset.scene})));
function syncMotion(){const b=$('#motion');b.setAttribute('aria-pressed',String(motionPaused));b.querySelector('.icon').innerHTML=icon(motionPaused?'play':'pause');b.lastElementChild.textContent=motionPaused?'Play motion':'Pause motion';}
$('#motion').addEventListener('click',()=>editSettings({paused:!settings.paused}));syncMotion();
async function save(){timeline.push(layout);const ok=await client.save();notify(ok?(client.previewOnly?'Saved in this desktop preview. Cooler unchanged.':'Saved. The cooler syncs your saved layout when connected.'):(clientState?.error||'Changes have not been saved.'));return ok;}
$('#save').addEventListener('click',save);
$('#recover-draft').addEventListener('click',async()=>{const conflict=clientState?.recoveryConflict;if(conflict&&!confirm('Replace the newer saved settings with this older recovered draft? This replaces layout, weather and brightness preferences. Cancel keeps both the saved settings and the draft.'))return;try{loaded=false;await client.recover(conflict?'replace':'restore');notify('Recovered settings restored.');}catch(error){notify(error.message);}});
$('#discard-draft').addEventListener('click',async()=>{try{loaded=false;await client.recover('discard');notify('Saved settings retained.');}catch(error){notify(error.message);}});
$('#reload-settings').addEventListener('click',async()=>{try{loaded=false;await client.load();notify('Saved settings reloaded.');}catch(error){notify(error.message);}});
$('#reset').addEventListener('click',()=>{selectedId='gpu-pins';commit(visualModel({...settings,layout:defaultLayout()}),true);notify('Confirmed default restored in the preview. Apply to save it.');});
document.addEventListener('keydown',e=>{
 if(document.querySelector('dialog[open]')||gamePreview)return;
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();save();return;}
 if(e.target.matches('input,textarea,select')||e.target.closest('.property-tabs'))return;
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();e.shiftKey?redo():undo();return;}
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='y'){e.preventDefault();redo();return;}
 if(e.key==='Escape'){if(drag)cancelGesture();else{selectedId=null;sync();}return;}
 if(view!=='flat'||!getSelected())return;
 if(e.key==='Delete'||e.key==='Backspace'){e.preventDefault();removeSelected();return;}
 const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
 if(delta){e.preventDefault();const step=e.shiftKey?10:1;const next=move(getSelected(),delta[0]*step,delta[1]*step);commit({...layout,widgets:layout.widgets.map(w=>w.id===selectedId?next:w)});}
});

const groups=[['GPU connector',[['pin-group','All six pin currents']]],['GPU sensors',[['temperature','Temperature'],['power','Board power'],['fans','Fan speeds']]],['System & cooling',[['cpu','CPU package'],['pump','Pump channel'],['board','Motherboard'],['system-fan','Named motherboard fan'],['storage','Storage capacity']]],['More sensors',Object.entries(SENSOR_CATALOG).map(([sensor,spec])=>['metric',spec.name,sensor])],['Everyday',[['weather','Local weather'],['clock','Clock']]]];
for(const[name,items]of groups){const section=document.createElement('div');section.className='library-group';const title=document.createElement('h3');title.textContent=name;section.append(title);const pinGroup=document.createElement('div');pinGroup.className='pin-library';
 for(const[type,label,pin]of items){const b=document.createElement('button');b.className='add-item';b.setAttribute('aria-label','Add '+label);b.innerHTML='<span></span><span class="icon">'+icon('plus')+'</span>';b.firstElementChild.textContent=label;b.addEventListener('click',()=>{if(type==='pin-group'&&layout.widgets.some(w=>w.type==='pin-group')){setSelected(layout.widgets.find(w=>w.type==='pin-group').id);notify('All six currents are already together. Choose a style in Selected widget.');return;}if(type==='system-fan'&&!presentation.system.fans.length){notify('No named motherboard fan channels are available from the current source.');return;}if(expandPinGroups(layout.widgets).length>=40){notify('This preview supports up to 40 widgets.');return;}const next=addWidget(layout,type,type==='system-fan'?presentation.system.fans[0].name:pin);selectedId=next.widgets.at(-1).id;commit(next);showPanel('inspector');setView('flat');notify(label+' added. Drag it into place.');});section.append(b);}
 if(pinGroup.children.length)section.insertBefore(pinGroup,section.children[1]||null);$('#library-items').append(section);
}
function showDialog(title,body){$('#dialog-title').textContent=title;$('#dialog-content').innerHTML=body;$('#info-dialog').showModal();}
$('#help').addEventListener('click',()=>showDialog('Arrange it your way.','<p>Drag a widget anywhere on the flat canvas. Pull the lower-right corner to resize, or enter exact position and size values. Folded view shows the same layout from your normal seat.</p><table><tr><td>Move a widget</td><td><kbd>Arrow keys</kbd></td></tr><tr><td>Move by 10 pixels</td><td><kbd>Shift</kbd> + <kbd>Arrow</kbd></td></tr><tr><td>Remove</td><td><kbd>Delete</kbd></td></tr><tr><td>Undo / redo</td><td><kbd>Ctrl+Z</kbd> / <kbd>Ctrl+Shift+Z</kbd></td></tr><tr><td>Apply changes</td><td><kbd>Ctrl+S</kbd></td></tr></table><p>Changes stay in the preview until applied. Apply edits before closing a browser tab. The Windows app also saves pending edits on close, with recovery if saving fails. The cooler syncs saved settings while connected.</p>'));
$('#platform-info').addEventListener('click',()=>showDialog('One interface. Both platforms.','<p>The same interface and saved layout are used on Windows, Ubuntu and Linux Mint.</p><p>Available sensors depend on the platform and hardware. Linux per-pin current and USB hardware acceptance still need native testing; unsupported channels show a dash, never an estimate.</p><p>Current source: '+(packet?.capabilities?.platform==='linux'?'Linux sensors':'Windows sensors')+'. Sensor/header names are retained until physically verified.</p>'));
$('#close-dialog').addEventListener('click',()=>$('#info-dialog').close());$('#dialog-done').addEventListener('click',()=>$('#info-dialog').close());

const fmt=(value,decimals=0)=>typeof value==='number'&&Number.isFinite(value)?value.toFixed(decimals):'—';
const widgetValue=w=>metricValue(w,presentation,weather);
function syncReading(){const selected=getSelected();if(!selected)return;const v=widgetValue(selected),read=$('#selected-reading');read.replaceChildren(document.createTextNode(v.value+' '));const unit=document.createElement('small');unit.textContent=v.unit;read.append(unit);const status=RyuoLive.metricStatus(v.status,v.value==='—'?null:0);$('#reading-status').textContent=mode==='sample'?'Sample':status==='LIVE'?'Live':status.toLowerCase().replaceAll('_',' ');$('#reading-status').style.color=v.value==='—'?'#929ba7':'';$('#reading-detail').textContent=selected.type==='pin'&&v.status!=='LIVE'&&presentation.error?presentation.error:v.detail;}

async function poll(){
 const started=performance.now();
 try{packet=await readJSON('/api/snapshot');received=performance.now();transitMs=received-started;mode='live';normalized=globalThis.RyuoLive.normalize(packet,transitMs);}catch{packet=null;mode='unavailable';received=performance.now();transitMs=0;normalized=globalThis.RyuoLive.normalize(null,0);}
 setTimeout(poll,500);
}
function updatePresentation(time){
 presentation=globalThis.RyuoLive.present(normalized,Math.max(0,time-received));
 games.updateRuntime(packet?.gameProfile,packet?.capabilities?.simulated===true);$('#simulation-banner').hidden=packet?.capabilities?.simulated!==true;$('#simulation-banner').textContent=packet?.capabilities?.simulationKind==='illustration'?'DESIGN PREVIEW · illustrative values · cooler and installed settings unchanged.':'SIMULATION · recorded Windows frames · physical Linux GPU verification pending · cooler controls disabled.';
 weather=globalThis.RyuoWeather.present(packet?.weather,settings.weather.location,settings.weather.units,Math.max(0,time-received)+transitMs);
 const simulated=packet?.capabilities?.simulated===true,online=!simulated&&mode==='live'&&presentation.gpuStatus==='LIVE',feed=$('#feed-state');feed.className='feed-state '+(online?'live':'');feed.lastElementChild.textContent=RyuoLive.feedLabel(presentation,simulated);feed.title=presentation.error||'';
 $('#save-note').textContent=client.previewOnly?'Desktop preview · cooler unchanged':clientState?.dirty?(window.chrome?.webview?'Changes not applied · close saves pending edits':'Changes not applied · Apply to save'):'Saved settings · '+coolerLinkLabel(packet?.deviceLink,Math.max(0,time-received)+transitMs);$('#save-note').title=packet?.deviceLink?.error||'';
 const brightnessDirty=clientState?.settings?.brightness!==clientState?.saved?.brightness;
 const bright=globalThis.RyuoDisplay.present(packet?.display,settings.brightness,Math.max(0,time-received)+transitMs,{ready:loaded,revision:clientState?.revision,dirty:brightnessDirty,saving:clientState?.status==='saving'&&brightnessDirty,error:clientState?.status==='error',conflict:clientState?.status==='conflict'});
 $('#brightness-status').textContent=client.previewOnly?'Cooler unchanged':brightnessDirty?'Apply to change':bright.actual==='—'?'Waiting for cooler':'Cooler '+bright.actual;$('#brightness-status').title=bright.message;
 $('#weather-status').textContent=weather.statusLabel+(weather.status==='LIVE'?' · '+Math.floor(weather.ageMs/60000)+' min old':'');syncSensorControls(getSelected());syncReading();
}

function rect(x,y,w,h,color,r=0){ctx.fillStyle=color;ctx.beginPath();if(r)ctx.roundRect(x,y,w,h,r);else ctx.rect(x,y,w,h);ctx.fill();}
function line(x1,y1,x2,y2,color,width=1){ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
function text(value,x,y,size,color='#d8e6e0',weight=500,maxWidth){ctx.font=weight+' '+size+'px "Segoe UI","Ubuntu","Noto Sans",sans-serif';ctx.fillStyle=color;ctx.textBaseline='alphabetic';let out=String(value);if(maxWidth)while(ctx.measureText(out).width>maxWidth&&out.length>1)out=out.slice(0,-2)+'…';ctx.fillText(out,x,y);}
const widgetPainter=createWidgetPainter(ctx);
function drawWidget(w,t){widgetPainter.draw(w,settings,presentation,weather,t);}

function paint(t){
 const originalSettings=settings,originalLayout=layout;
 try{if(gamePreview){settings=profilePreview(settings,gamePreview);layout=visualModel(settings);}paintContent(t);if(packet?.capabilities?.simulated===true){rect(30,1030,1280,35,'#33270ee8');text(packet?.capabilities?.simulationKind==='illustration'?'DESIGN PREVIEW / EXAMPLE VALUES / COOLER UNCHANGED':'SIMULATION / RECORDED WINDOWS FRAMES / PHYSICAL LINUX GPU TEST PENDING',45,1055,17,'#f0d491',600);}}
 finally{settings=originalSettings;layout=originalLayout;}
}
function paintContent(t){
 if(gamePreview?.standalone){paintStandalone(ctx,gamePreview.standalone,settings,t);return;}
 if(layout.mode==='default'){legacyPainter.draw(settings,presentation,weather,t,settings.weather.effects?t:0);return;}
 legacyPainter.customBackground(settings,t);const accent={mint:'#7de9cb',blue:'#91baff',amber:'#ffc488'}[settings.accent],frontWidth=2240*settings.front/100,frontStart=settings.fold==='left'?2240-frontWidth:0;
 if(settings.scene==='weather'&&settings.weather.effects&&!layout.widgets.some(w=>w.type==='weather'))RyuoAtmosphere.draw(ctx,{x:settings.fold==='left'?0:frontWidth,y:0,width:2240-frontWidth,height:1080},weather,t,settings.motion);
 text('RYUO',frontStart+63,81,24,accent,650);text('Custom layout',frontStart+190,80,18,'#a4baad',450);line(frontStart+63,112,frontStart+frontWidth-65,112,'#93b6a332');
 const label=mode==='sample'?'Sample readings':presentation.gpuStatus==='LIVE'?'GPU live':'GPU unavailable';rect(frontStart+frontWidth-230,52,9,9,presentation.gpuStatus==='LIVE'?accent:'#858f93',4);text(label,frontStart+frontWidth-210,64,15,accent,500,180);
 text('Your system, at a glance',frontStart+64,177,20,'#a8c4b5',450);
 line(frontStart+63,850,frontStart+frontWidth-65,850,'#8db6a332');
 for(const w of layout.widgets)drawWidget(w,w.type==='weather'&&!settings.weather.effects?0:t);
  if(guides&&view==='folded'){
   ctx.save();ctx.setLineDash([9,8]);const boundary=settings.fold==='left'?frontStart:frontWidth,bendEdge=boundary+(settings.fold==='left'?-1:1)*2240*settings.bend/100;line(boundary,0,boundary,1080,'#a7e7cb99',2);line(bendEdge,0,bendEdge,1080,'#a7d9d166',2);ctx.restore();
   text('Front boundary',(settings.fold==='left'?frontStart:frontWidth)+16,57,17,'#b0dac9',500);text('Front · critical readings',530,1040,17,'#83b19b',450);
  }
  // Brightness is a real panel preference, never a dimming overlay in the preview.
}
function frame(time){
 const delta=Math.min(100,time-lastFrame);lastFrame=time;if(!motionPaused&&!document.hidden)clock+=delta/1000*settings.motion/100*1.5;
 if(time-lastDetail>400){updatePresentation(time);lastDetail=time;}
 if(time-lastPaint>33&&!document.hidden){paint(clock);if(view==='folded'&&foldRenderer&&!foldRenderer.draw()){foldRenderer=null;setView('flat');notify('3D preview was lost. Showing the flat editor.');}lastPaint=time;}
 requestAnimationFrame(frame);
}
sync();paint(0);client.load().then(()=>{const preset=presetFromSearch(location.search);if(preset)return backgrounds.previewPreset(preset);}).catch(error=>{$('#notice-banner').hidden=false;$('#notice-text').textContent=error.message;notify(error.message);});poll();requestAnimationFrame(frame);
window.addEventListener('beforeunload',event=>{if(clientState?.dirty&&!window.chrome?.webview){event.preventDefault();event.returnValue='';}});
