import {SCREEN,CALIBRATION,TYPES,defaultLayout,constrain,move,resize,diagnostics,addWidget,parseDraft,history} from './layout-model.mjs';
import {createFoldRenderer} from './fold-renderer.mjs';

const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const icons={
 help:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-1 .5-1 1.2-1 1.7M12 16h.01"/>',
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
const KEY='ryuo-studio.infohub-preview.v1';
let layout=defaultLayout(),saved=null,loadError=false;
try{const raw=localStorage.getItem(KEY);if(raw){layout=parseDraft(JSON.parse(raw));saved=JSON.stringify(layout);}}catch{loadError=true;}
const timeline=history(layout);
let selectedId='pin-1',view='flat',guides=true,motionPaused=matchMedia('(prefers-reduced-motion: reduce)').matches;
let drag=null,mode='unavailable',received=performance.now(),packet=null,normalized=globalThis.RyuoLive.normalize(null,0),presentation=globalThis.RyuoLive.present(normalized,0),weather=globalThis.RyuoWeather.present(null,null,'celsius',0);
let toastTimer,clock=0,lastFrame=performance.now(),lastPaint=0,lastDetail=0;
const canvas=$('#screen-texture'),ctx=canvas.getContext('2d',{alpha:false});
let foldRenderer=null;
try{foldRenderer=createFoldRenderer($('#folded-canvas'),canvas,CALIBRATION);}catch{}

function notify(message){clearTimeout(toastTimer);$('#toast').textContent=message;$('#toast').hidden=false;toastTimer=setTimeout(()=>{$('#toast').hidden=true;},3500);}
function getSelected(){return layout.widgets.find(w=>w.id===selectedId);}
function setControl(selector,value){const control=$(selector);if(document.activeElement!==control)control.value=value;}
function commit(next){timeline.push(next);layout=structuredClone(next);sync();}
function setSelected(id){selectedId=id;showPanel('inspector');sync();}
function patchSelected(patch,transient=false){const selected=getSelected();if(!selected)return;const next={...layout,widgets:layout.widgets.map(w=>w.id===selectedId?constrain({...w,...patch}):w)};if(transient){layout=next;sync();}else commit(next);}
function sync(){
 const selected=getSelected(),warnings=diagnostics(layout.widgets),dirty=JSON.stringify(layout)!==saved;
 $('#draft-state').textContent=dirty?'Unsaved preview':'Draft saved';
 $('#undo').disabled=!timeline.canUndo;$('#redo').disabled=!timeline.canRedo;
 $('#brightness').value=layout.brightness;$('#brightness-value').textContent=layout.brightness+'%';
 $$('.scene-card').forEach(b=>{const active=b.dataset.scene===layout.scene;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
 syncTargets();
 const status=$('#placement-status');status.classList.toggle('warning',warnings.length>0);
 status.children[0].innerHTML=icon(warnings.length?'info':'check');
 status.children[1].textContent=warnings.length?warnings[0].text+(warnings.length>1?' (+'+(warnings.length-1)+' more)':''):'All six pin readings stay on the front.';
 status.title=warnings.map(w=>w.text).join('\n');
 $('#inspector-content').hidden=!selected;$('#empty-selection').hidden=!!selected;
 $('#delete').disabled=!selected;$('#selected-name').textContent=selected?.title||'No widget selected';
 $('#selected-source').textContent=selected?sourceName(selected):'Select one on the canvas';
 if(selected){
  setControl('#widget-title',selected.title);
  for(const key of ['x','y','w','h']){setControl('#widget-'+key,Math.round(selected[key]*100)/100);$('#widget-'+key).max=['x','w'].includes(key)?SCREEN.width:SCREEN.height;}
  $('#widget-w').min=TYPES[selected.type].minW;$('#widget-h').min=TYPES[selected.type].minH;
  $('#text-scale').value=selected.textScale;$('#text-scale-value').value=selected.textScale+'%';
  const offFront=selected.type==='pin'&&selected.x+selected.w>SCREEN.front;
  const conflict=warnings.find(w=>w.id===selected.id&&w.kind==='overlap');
  const advice=$('#position-advice');advice.classList.toggle('warning',offFront||!!conflict);
  advice.querySelector('strong').textContent=offFront?'Crosses the fold':conflict?'Overlapping pin cards':selected.x+selected.w<=SCREEN.front?'On the front face':'On the bend / right face';
  advice.querySelector('p').textContent=offFront?'Allowed, but this pin may be harder to read from your seat.':conflict?conflict.text:selected.type==='pin'?'Critical readings remain visible from your seat.':'Check the folded view to judge visibility.';
 }
 syncReading();
}
function sourceName(w){return {pin:'GPU connector current',temperature:'GPU sensor',power:'GPU sensor',fans:'GPU fan channels',connector:'Six-channel comparison',cpu:'CPU sensor',pump:'Original named pump channel',board:'Motherboard sensor',weather:(weather.locationName||'Local weather')+' · Open-Meteo',storage:'Drive capacity',clock:'Local time'}[w.type];}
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
  node.classList.toggle('selected',w.id===selectedId);node.classList.toggle('bend-warning',w.type==='pin'&&w.x+w.w>SCREEN.front);
  node.setAttribute('aria-label',w.title+' · '+Math.round(w.x)+', '+Math.round(w.y)+' px · '+Math.round(w.w)+' by '+Math.round(w.h)+' px. Arrow keys move; Delete removes.');
  node.querySelector('.widget-caption').textContent=w.title+' · drag to move';node.querySelector('.resize-handle').setAttribute('aria-label','Resize '+w.title);node.querySelector('.resize-handle').title='Resize '+w.title;
 }
 existing.forEach(n=>n.remove());
}
function beginGesture(e){
 if(view!=='flat'||e.button!==0)return;
 const node=e.currentTarget,w=layout.widgets.find(w=>w.id===node.dataset.widgetId);if(!w)return;
 e.preventDefault();setSelected(w.id);node.focus({preventScroll:true});
 drag={pointerId:e.pointerId,id:w.id,kind:e.target.closest('.resize-handle')?'resize':'move',origin:{...w},before:structuredClone(layout),clientX:e.clientX,clientY:e.clientY,rect:$('#flat-surface').getBoundingClientRect()};
 node.setPointerCapture(e.pointerId);
}
function updateGesture(e){
 if(!drag||e.pointerId!==drag.pointerId)return;
 const dx=(e.clientX-drag.clientX)*SCREEN.width/drag.rect.width,dy=(e.clientY-drag.clientY)*SCREEN.height/drag.rect.height,snap=$('#snap').checked?10:0;
 const next=drag.kind==='resize'?resize(drag.origin,dx,dy,snap):move(drag.origin,dx,dy,snap);
 layout={...layout,widgets:layout.widgets.map(w=>w.id===drag.id?next:w)};sync();
}
function endGesture(e){if(!drag||e.pointerId!==drag.pointerId)return;updateGesture(e);drag=null;commit(layout);}
function cancelGesture(e){if(!drag||e&&e.pointerId!==drag.pointerId)return;layout=drag.before;drag=null;sync();}
$('#flat-surface').addEventListener('pointerdown',e=>{if(!e.target.closest('.widget-target')){selectedId=null;sync();}});

function showPanel(name){
 for(const item of ['inspector','library']){const active=item===name;$('#'+item).hidden=!active;$('#'+item+'-tab').classList.toggle('active',active);$('#'+item+'-tab').setAttribute('aria-selected',String(active));$('#'+item+'-tab').tabIndex=active?0:-1;}
}
$('#inspector-tab').addEventListener('click',()=>showPanel('inspector'));$('#library-tab').addEventListener('click',()=>showPanel('library'));$('#open-library').addEventListener('click',()=>showPanel('library'));
$('.property-tabs').addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();const name=e.key==='Home'?'inspector':e.key==='End'?'library':e.target.id==='inspector-tab'?'library':'inspector';showPanel(name);$('#'+name+'-tab').focus();});
function setView(next){
 if(next==='folded'&&!foldRenderer){notify('3D preview is unavailable in this browser. The flat editor still works.');return;}
 view=next;$('#flat-fit').hidden=view!=='flat';$('#folded-canvas').hidden=view!=='folded';$('#folded-note').hidden=view!=='folded';$('#snap').disabled=view!=='flat';
 $('#mode-instruction').textContent=view==='flat'?'Drag a widget to move it. Pull its corner to resize.':'The same layout, wrapped onto your calibrated display.';
 $$('.view-button').forEach(b=>{const active=b.dataset.view===view;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
}
$$('.view-button').forEach(b=>b.addEventListener('click',()=>setView(b.dataset.view)));$('#return-arrange').addEventListener('click',()=>setView('flat'));
$('#show-guides').addEventListener('click',()=>{guides=!guides;$('.preview-area').classList.toggle('guides-off',!guides);$('#show-guides').classList.toggle('active',guides);$('#show-guides').setAttribute('aria-pressed',String(guides));});
for(const key of ['x','y','w','h']){
 const control=$('#widget-'+key);
 control.addEventListener('input',e=>{const value=e.target.valueAsNumber;if(Number.isFinite(value))patchSelected({[key]:value},true);});
 control.addEventListener('change',()=>commit(layout));
 control.addEventListener('blur',()=>{commit(layout);control.value=getSelected()?.[key]??'';});
}
$('#widget-title').addEventListener('input',e=>{const w=getSelected();if(w)patchSelected({title:e.target.value.trim().slice(0,45)||TYPES[w.type].name},true);});
$('#widget-title').addEventListener('change',()=>commit(layout));$('#widget-title').addEventListener('blur',()=>{commit(layout);$('#widget-title').value=getSelected()?.title||'';});
$('#text-scale').addEventListener('input',e=>patchSelected({textScale:Number(e.target.value)},true));$('#text-scale').addEventListener('change',()=>commit(layout));
$('#delete').addEventListener('click',removeSelected);
function removeSelected(){const current=getSelected();if(!current)return;const name=current.title;selectedId=null;commit({...layout,widgets:layout.widgets.filter(w=>w.id!==current.id)});notify(name+' removed. Undo restores it.');}
$('#undo').addEventListener('click',()=>{layout=timeline.undo();sync();});$('#redo').addEventListener('click',()=>{layout=timeline.redo();sync();});
$('#brightness').addEventListener('input',e=>{layout={...layout,brightness:Number(e.target.value)};sync();});$('#brightness').addEventListener('change',()=>commit(layout));
$$('.scene-card').forEach(b=>b.addEventListener('click',()=>commit({...layout,scene:b.dataset.scene})));
function syncMotion(){const b=$('#motion');b.setAttribute('aria-pressed',String(motionPaused));b.querySelector('.icon').innerHTML=icon(motionPaused?'play':'pause');b.lastElementChild.textContent=motionPaused?'Play motion':'Pause motion';}
$('#motion').addEventListener('click',()=>{motionPaused=!motionPaused;syncMotion();});syncMotion();
function save(){try{timeline.push(layout);localStorage.setItem(KEY,JSON.stringify(layout));saved=JSON.stringify(layout);sync();notify('Draft saved in this preview. Your cooler is unchanged.');}catch{notify('This browser could not save the draft. Keep this tab open to retain edits.');}}
$('#save').addEventListener('click',save);
$('#reset').addEventListener('click',()=>{selectedId='pin-1';commit(defaultLayout());notify('Confirmed default restored in the preview. You can undo this.');});
document.addEventListener('keydown',e=>{
 if($('#info-dialog').open)return;
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();save();return;}
 if(e.target.matches('input,textarea,select')||e.target.closest('.property-tabs'))return;
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();layout=e.shiftKey?timeline.redo():timeline.undo();sync();return;}
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='y'){e.preventDefault();layout=timeline.redo();sync();return;}
 if(e.key==='Escape'){if(drag)cancelGesture();else{selectedId=null;sync();}return;}
 if(view!=='flat'||!getSelected())return;
 if(e.key==='Delete'||e.key==='Backspace'){e.preventDefault();removeSelected();return;}
 const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
 if(delta){e.preventDefault();const step=e.shiftKey?10:1;const next=move(getSelected(),delta[0]*step,delta[1]*step);commit({...layout,widgets:layout.widgets.map(w=>w.id===selectedId?next:w)});}
});

const groups=[['GPU connector',[...Array.from({length:6},(_,i)=>['pin','Pin '+(i+1),i+1]),['connector','Connector status']]],['GPU sensors',[['temperature','Temperature'],['power','Board power'],['fans','Fan speeds']]],['System & cooling',[['cpu','CPU package'],['pump','Pump channel'],['board','Motherboard'],['storage','Storage capacity']]],['Everyday',[['weather','Local weather'],['clock','Clock']]]];
for(const[name,items]of groups){const section=document.createElement('div');section.className='library-group';const title=document.createElement('h3');title.textContent=name;section.append(title);const pinGroup=document.createElement('div');pinGroup.className='pin-library';
 for(const[type,label,pin]of items){const b=document.createElement('button');b.className='add-item';b.setAttribute('aria-label','Add '+label);b.innerHTML='<span></span><span class="icon">'+icon('plus')+'</span>';b.firstElementChild.textContent=label;b.addEventListener('click',()=>{if(layout.widgets.length>=40){notify('This preview supports up to 40 widgets.');return;}const next=addWidget(layout,type,pin);selectedId=next.widgets.at(-1).id;commit(next);showPanel('inspector');setView('flat');notify(label+' added. Drag it into place.');});if(type==='pin')pinGroup.append(b);else section.append(b);}
 if(pinGroup.children.length)section.insertBefore(pinGroup,section.children[1]||null);$('#library-items').append(section);
}
function showDialog(title,body){$('#dialog-title').textContent=title;$('#dialog-content').innerHTML=body;$('#info-dialog').showModal();}
$('#help').addEventListener('click',()=>showDialog('Arrange it your way.','<p>Drag a widget anywhere on the flat canvas. Pull the lower-right corner to resize, or enter exact position and size values. Folded view shows the same layout from your normal seat.</p><table><tr><td>Move a widget</td><td><kbd>Arrow keys</kbd></td></tr><tr><td>Move by 10 pixels</td><td><kbd>Shift</kbd> + <kbd>Arrow</kbd></td></tr><tr><td>Remove</td><td><kbd>Delete</kbd></td></tr><tr><td>Undo / redo</td><td><kbd>Ctrl+Z</kbd> / <kbd>Ctrl+Shift+Z</kbd></td></tr><tr><td>Save preview draft</td><td><kbd>Ctrl+S</kbd></td></tr></table><p>Saved drafts belong to this preview. Nothing is sent to the cooler.</p>'));
$('#platform-info').addEventListener('click',()=>showDialog('One interface. Both platforms.','<p>This preview uses shared HTML, CSS and browser controls, with system fonts for Windows, Ubuntu and Linux Mint. It does not depend on the Windows desktop shell.</p><p>The live readings here come from your existing Windows service. Linux sensor and USB adapters still need native hardware testing, including all six independently measured pin currents. A Linux release will report unsupported channels clearly.</p><p>The cooler retains its confirmed layout and 85% brightness. The verified stock restore remains untouched.</p>'));
$('#close-dialog').addEventListener('click',()=>$('#info-dialog').close());$('#dialog-done').addEventListener('click',()=>$('#info-dialog').close());

const fmt=(value,decimals=0)=>typeof value==='number'&&Number.isFinite(value)?value.toFixed(decimals):'—';
function widgetValue(w){
 const p=presentation;
 if(w.type==='pin'){const pin=p.pins[w.pin-1];return{value:fmt(pin.currentA,2),unit:'A',detail:fmt(pin.voltageV,2)+' V / peak '+fmt(pin.peakA,2)+' A',status:p.gpuStatus};}
 if(w.type==='temperature')return{value:fmt(p.gpu.temperatureC),unit:'°C',detail:'GPU temperature',status:p.gpuStatus};
 if(w.type==='power')return{value:fmt(p.gpu.powerW),unit:'W',detail:'GPU board power',status:p.gpuStatus};
 if(w.type==='fans')return{value:fmt(p.gpu.fans[0].rpm),unit:'RPM',detail:'Fan 2: '+fmt(p.gpu.fans[1].rpm)+' RPM',status:p.gpuStatus};
 if(w.type==='cpu')return{value:fmt(p.system.cpu.packageTemperatureC),unit:'°C',detail:'CPU package sensor',status:p.hostStatus};
 if(w.type==='pump'){const f=p.system.fans.find(f=>/water\s*pump/i.test(f.name));return{value:fmt(f?.rpm),unit:'RPM',detail:f?.name||'Pump channel unavailable',status:p.hostStatus};}
 if(w.type==='board')return{value:fmt(p.system.motherboard.temperatureC),unit:'°C',detail:'Motherboard sensor',status:p.hostStatus};
 if(w.type==='connector')return{value:fmt(p.imbalance.meanA,2),unit:'A avg',detail:'Spread '+fmt(p.imbalance.spreadA,2)+' A',status:p.gpuStatus};
 if(w.type==='weather')return{value:fmt(weather.temperature),unit:weather.unit,detail:weather.condition,status:weather.status};
 if(w.type==='storage'){const d=p.storage[0];return{value:d?fmt(d.usedBytes/d.totalBytes*100):'—',unit:'%',detail:d?d.id+' · '+(d.freeBytes/1e12).toFixed(2)+' TB free':'Storage unavailable',status:d?'LIVE':'UNAVAILABLE'};}
 return{value:new Date().toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'}),unit:'',detail:'Local time',status:'LIVE'};
}
function syncReading(){const selected=getSelected();if(!selected)return;const v=widgetValue(selected),read=$('#selected-reading');read.replaceChildren(document.createTextNode(v.value+' '));const unit=document.createElement('small');unit.textContent=v.unit;read.append(unit);$('#reading-status').textContent=mode==='sample'?'Sample':v.value==='—'?'Unavailable':v.status==='LIVE'?'Live':v.status.toLowerCase().replaceAll('_',' ');$('#reading-status').style.color=v.value==='—'?'#929ba7':'';$('#reading-detail').textContent=v.detail;}

async function poll(){
 const started=performance.now();
 try{const response=await fetch('/api/preview',{cache:'no-store',signal:AbortSignal.timeout(2500)});if(!response.ok)throw new Error('Unavailable');const envelope=await response.json();received=performance.now();mode=['sample','live'].includes(envelope.mode)?envelope.mode:'unavailable';packet=envelope.snapshot;normalized=globalThis.RyuoLive.normalize(packet,received-started);}catch{packet=null;mode='unavailable';received=performance.now();normalized=globalThis.RyuoLive.normalize(null,0);}
 setTimeout(poll,1000);
}
function updatePresentation(time){
 presentation=globalThis.RyuoLive.present(normalized,Math.max(0,time-received));
 weather=globalThis.RyuoWeather.present(packet?.weather,packet?.weather?.location,'celsius',Math.max(0,time-received));
 const online=mode==='live'&&presentation.gpuStatus==='LIVE',feed=$('#feed-state');feed.className='feed-state '+(mode==='sample'?'sample':online?'live':'');feed.lastElementChild.textContent=mode==='sample'?'Sample sensor readings':online?'Live Windows sensors':'Sensors unavailable';
 $('#save-note').textContent=mode==='sample'?'Sample preview · cooler unchanged':'Preview only · cooler layout unchanged';syncReading();
}

function rect(x,y,w,h,color,r=0){ctx.fillStyle=color;ctx.beginPath();if(r)ctx.roundRect(x,y,w,h,r);else ctx.rect(x,y,w,h);ctx.fill();}
function line(x1,y1,x2,y2,color,width=1){ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
function text(value,x,y,size,color='#d8e6e0',weight=500,maxWidth){ctx.font=weight+' '+size+'px "Segoe UI","Ubuntu","Noto Sans",sans-serif';ctx.fillStyle=color;ctx.textBaseline='alphabetic';let out=String(value);if(maxWidth)while(ctx.measureText(out).width>maxWidth&&out.length>1)out=out.slice(0,-2)+'…';ctx.fillText(out,x,y);}
function background(t){
 const crimson=layout.scene==='crimson',weatherScene=layout.scene==='weather';rect(0,0,SCREEN.width,SCREEN.height,crimson?'#140810':'#061418');
 const cx=1470,cy=485,gradient=ctx.createRadialGradient(cx,cy,10,cx,cy,1150);gradient.addColorStop(0,crimson?'#6d1534':weatherScene?'#315166':'#28594f');gradient.addColorStop(.5,crimson?'#2a0c20':weatherScene?'#162d3b':'#102b2a');gradient.addColorStop(1,crimson?'#0a060c':'#040d12');ctx.fillStyle=gradient;ctx.fillRect(0,0,SCREEN.width,SCREEN.height);
 if(crimson){for(let j=0;j<7;j++){ctx.save();ctx.translate(1510,550);ctx.rotate(-.5+Math.sin(t*.15+j)*.1);ctx.beginPath();ctx.ellipse(0,Math.sin(t*.2+j)*60,500+j*90,110+j*22,0,0,Math.PI*2);ctx.strokeStyle=['#ff7d9c55','#e8235945','#b8153a44'][j%3];ctx.lineWidth=j%2?20:4;ctx.stroke();ctx.restore();}}
 else if(weatherScene){globalThis.RyuoAtmosphere.draw(ctx,{x:0,y:0,width:2240,height:1080},weather,t,80);}
 else{for(let j=0;j<4;j++){ctx.save();ctx.translate(cx,cy);ctx.rotate(-.5+j*.48+Math.sin(t*.12)*.15);ctx.beginPath();ctx.ellipse(0,0,390+j*65,130+j*36,0,0,Math.PI*2);ctx.strokeStyle=j%2?'#96dbb745':'#b6e6d36b';ctx.lineWidth=j===0?3:1.8;ctx.stroke();ctx.restore();}const g=ctx.createRadialGradient(cx-60,cy-75,10,cx,cy,180);g.addColorStop(0,'#98bb9e');g.addColorStop(.25,'#477960');g.addColorStop(.7,'#0c2d2d');g.addColorStop(1,'#041c22');ctx.fillStyle=g;ctx.beginPath();ctx.arc(cx,cy,180,0,Math.PI*2);ctx.fill();}
 line(0,850,2240,850,crimson?'#d6517722':'#94baa31c');for(let i=-6;i<9;i++)line(1440+i*55,850,1440+i*350,1080,crimson?'#d6517711':'#94baa30b');
 const shade=ctx.createLinearGradient(0,0,1500,0);shade.addColorStop(0,'#020a0eb8');shade.addColorStop(.8,'#020a0e78');shade.addColorStop(1,'#020a0e05');ctx.fillStyle=shade;ctx.fillRect(0,0,2240,1080);
}
function drawWidget(w,t){
 const v=widgetValue(w),accent=layout.scene==='crimson'?'#ff849f':'#8edec3';
 ctx.save();ctx.translate(w.x,w.y);ctx.beginPath();ctx.rect(0,0,w.w,w.h);ctx.clip();
 // All widget drawing uses a logical design size; resize and text scale are independent.
 const design=TYPES[w.type],sx=w.w/design.w,sy=w.h/design.h;ctx.scale(sx,sy);
 const ww=design.w,hh=design.h,scale=w.textScale/100;
 if(w.type==='pin'){
  const outlier=presentation.imbalance.state==='IMBALANCE'&&presentation.imbalance.worstPin===w.pin;
  rect(0,0,ww,hh,outlier?'#5b302dcb':'#17312ec9',8);ctx.strokeStyle=outlier?'#ffb29777':'#8baea332';ctx.lineWidth=1;ctx.strokeRect(.5,.5,ww-1,hh-1);
  text(w.title,16,30,16*scale,'#a1c6b5',500,ww-30);const font=Math.min(71*scale,(ww-52)*1.4/Math.max(v.value.length,3));text(v.value,15,101,font,'#f0f9f3',600,ww-45);text('A',ww-36,99,19*scale,'#a2c7b4',400);
  rect(17,113,ww-34,3,'#8baea326',1);const pin=presentation.pins[w.pin-1],max=Math.max(2,...presentation.pins.map(p=>(p.currentA||0)*1.2));if(pin.currentA!==null)rect(17,113,(ww-34)*pin.currentA/max,3,outlier?'#ffb39a':accent,1);
  text(v.detail,17,143,12*scale,'#88ae9d',450,ww-30);
 }else if(w.type==='temperature'){
  text(w.title,8,28,21*scale,'#a4bfb2',500,ww-10);text(v.value,0,188,Math.min(154*scale,180),'#f2faf5',400,ww-65);text('°',ww-65,116,64*scale,accent,300);text(v.status==='LIVE'?'GPU temperature':'GPU '+v.status.toLowerCase(),8,242,15*scale,'#89a89a',400,ww-12);
 }else if(w.type==='connector'){
  const states={LOW_LOAD:'Low load',BALANCED:'Balanced',IMBALANCE:'Current imbalance',DEVIATION_PENDING:'Deviation pending',RECOVERING:'Recovering',UNAVAILABLE:'No live pin data'},attention=presentation.imbalance.state==='IMBALANCE';
  rect(0,0,ww,hh,attention?'#59302bb8':'#416b5327',5);text(states[presentation.imbalance.state]||'No live pin data',18,30,18*scale,attention?'#ffc4a7':accent,600,ww*.6);text(v.detail,18,57,13*scale,'#99b3a8',400,ww*.6);text(v.value+' A avg',ww-180,49,24*scale,'#cde3d6',400,175);
 }else if(w.type==='weather'){
  globalThis.RyuoAtmosphere.draw(ctx,{x:-30,y:0,width:ww+60,height:hh},weather,t,80);
  text('Local weather',20,28,16*scale,'#a8c3b9',500,ww-35);text(weather.locationName,20,64,27*scale,'#e3efe8',550,ww-35);
  globalThis.RyuoAtmosphere.emblem(ctx,ww*.5,hh*.27,130,weather,t);
  text(v.value+'°',20,hh*.49,96*scale,'#f1f8f4',400,ww-30);text(weather.condition,22,hh*.56,22*scale,'#bfd4ca',500,ww-35);
  line(20,hh*.61,ww-20,hh*.61,'#badfca33');text('Feels like '+fmt(weather.feelsLike)+'°',22,hh*.67,18*scale,'#b4cec0',400,ww-40);
  text('High / low',22,hh*.74,14*scale,'#779d91',500);text(fmt(weather.high)+'° / '+fmt(weather.low)+'°',22,hh*.79,26*scale,'#e1efe6',400);
  text('Wind '+fmt(weather.wind)+' '+weather.windUnit,22,hh*.88,18*scale,'#a6c5b9',400,ww-35);text(mode==='sample'?'Sample weather':'Open-Meteo · '+weather.status.toLowerCase(),22,hh-12,12,'#719587',400,ww-35);
 }else if(w.type==='storage'){
  rect(0,0,ww,hh,'#17312ecc',6);text(w.title,18,30,17*scale,'#a7c7b9',500,ww-35);text(v.value+'%',18,87,46*scale,'#edf7f1',500,ww-35);rect(18,105,ww-36,4,'#8bad9e22');if(v.value!=='—')rect(18,105,(ww-36)*Number(v.value)/100,4,accent);text(v.detail,18,hh-18,14*scale,'#8bad9e',400,ww-35);
 }else{
  text(w.title,7,25,17*scale,'#8eaf9f',500,ww-12);const size=(w.type==='fans'?51:w.type==='power'?55:42)*scale;text(v.value,7,83,size,'#e6f4eb',500,ww-70);ctx.font='500 '+size+'px "Segoe UI","Ubuntu",sans-serif';const len=ctx.measureText(v.value).width;text(v.unit,Math.min(len+15,ww-62),81,17*scale,'#a4c6b4',400,65);
  if(w.type==='fans')text(v.detail,7,128,15*scale,'#80a38f',450,ww-10);else if(w.type==='pump')text(v.detail,7,hh-8,11*scale,'#779d88',400,ww-10);
  if(['power','fans'].includes(w.type))line(7,hh-2,ww-6,hh-2,'#9dc4ab28');
 }
 ctx.restore();
}
function paint(t){
 background(t);const accent=layout.scene==='crimson'?'#ff849f':'#8edec3';
 text('RYUO',63,81,24,accent,650);text('My default layout',183,80,18,'#a4baad',450);line(63,112,1277,112,'#93b6a332');
 const label=mode==='sample'?'Sample readings':presentation.gpuStatus==='LIVE'?'GPU live':'GPU unavailable';rect(1135,52,9,9,presentation.gpuStatus==='LIVE'?accent:'#858f93',4);text(label,1155,64,15,accent,500,180);
 text('Your system, at a glance',64,177,20,'#a8c4b5',450);text('GPU connector',435,258,18,'#a2c4b1',500);text('6 × current',1100,257,15,'#8aac99',450);
 line(63,850,1277,850,'#8db6a332');
 for(const w of layout.widgets)drawWidget(w,t);
  if(guides&&view==='folded'){
   ctx.save();ctx.setLineDash([9,8]);line(SCREEN.front,0,SCREEN.front,1080,'#a7e7cb99',2);line(SCREEN.bendEnd,0,SCREEN.bendEnd,1080,'#a7d9d166',2);ctx.restore();
   text('Front boundary',SCREEN.front+16,57,17,'#b0dac9',500);text('Front · critical readings',530,1040,17,'#83b19b',450);
  }
  if(layout.brightness<100)rect(0,0,2240,1080,'rgba(0,0,0,'+((100-layout.brightness)/100*.48)+')');
}
function frame(time){
 const delta=Math.min(100,time-lastFrame);lastFrame=time;if(!motionPaused&&!document.hidden)clock+=delta/1000;
 if(time-lastDetail>400){updatePresentation(time);lastDetail=time;}
 if(time-lastPaint>33&&!document.hidden){paint(clock);if(view==='folded'&&foldRenderer&&!foldRenderer.draw()){foldRenderer=null;setView('flat');notify('3D preview was lost. Showing the flat editor.');}lastPaint=time;}
 requestAnimationFrame(frame);
}
sync();paint(0);poll();requestAnimationFrame(frame);
if(loadError)notify('The saved preview draft was invalid. Showing the confirmed default.');
