import {createFoldRenderer} from '/fold-renderer.mjs';
import {createReviewPainter,previewDisclosure} from '/art/character-hud.mjs';
import {paintStandalone,standaloneDefaults} from '/ui/standalone.mjs';
const $=s=>document.querySelector(s),canvas=$('#texture'),ctx=canvas.getContext('2d'),video=$('#movie');
let settings=null,fold=null,selected=null,catalog=[],image=new Image(),showHud=true,view='folded',paused=false,packet=null,received=performance.now(),transit=0;
let normalized=RyuoLive.normalize(null,0),clock=0,last=performance.now(),lastDraw=0;
let standby=false;
async function read(path){const c=new AbortController(),timer=setTimeout(()=>c.abort(),3000);try{const r=await fetch(path,{cache:'no-store',signal:c.signal});if(!r.ok)throw Error('Preview unavailable');return await r.json();}finally{clearTimeout(timer);}}
function backdrop(target){
 target.fillStyle='#080b10';target.fillRect(0,0,2240,1080);
 if(video.readyState>=2&&!video.error)target.drawImage(video,0,0,2240,1080);
 else if(image.complete&&image.naturalWidth)target.drawImage(image,0,0,2240,1080);
 return true;
}
const painter=createReviewPainter(ctx,backdrop);
function updateDetails(){
 if(!settings)return;
 $('#calibration').textContent=settings.fold.toUpperCase()+' FOLD  /  '+settings.front+'% FRONT  /  '+(standby?standaloneDefaults.brightness:settings.brightness)+'% BRIGHTNESS';
 $('#delivery').textContent=(standby?'Local companion cache':'PC stream')+'  /  2240 x 1080';
 $('#front-content').textContent=standby?'Clock and date':showHud?'All six live pin currents':'Artwork only';
 $('#hud').disabled=standby;
}
$('#standby').addEventListener('click',()=>{standby=!standby;$('#standby').classList.toggle('active',standby);$('#standby').setAttribute('aria-pressed',String(standby));if(standby)select(catalog.find(r=>r.slug==='portal-2'));updateDetails();});
function setView(next){view=next;$('#texture').classList.toggle('flat',view==='flat');$('#fold').hidden=view==='flat';for(const id of ['folded','flat']){const active=(id==='folded')===(view==='folded');$('#'+id).classList.toggle('active',active);$('#'+id).setAttribute('aria-pressed',String(active));}}
function select(row){
 selected=row;$('#title').textContent=row.title;$('#character').textContent=row.character;$('#source-name').textContent=row.character;$('#motion').textContent=row.motionLabel||(row.motion==='native'?'Original skeletal animation + scene effects':'Authored rig motion + scene effects');
 for(const b of $('#games').children){const active=b.dataset.slug===row.slug;b.classList.toggle('active',active);b.setAttribute('aria-current',active?'true':'false');}
 image=new Image();image.src='/media/'+row.slug+'/'+(row.curved?'preview-curved.png':'preview.png');video.pause();video.removeAttribute('src');video.load();
 if(row.movie){video.src='/media/'+row.slug+'/movie.webm';video.load();if(!paused)video.play().catch(()=>{});}
 $('#play-state').textContent=row.movie?'ANIMATED  /  12 SECOND LOOP':row.still?'CHARACTER STILL  /  MOVIE RENDERING':'IMPORT IN PROGRESS';
}
async function poll(){const started=performance.now();try{packet=await read('/api/snapshot');received=performance.now();transit=received-started;normalized=RyuoLive.normalize(packet,transit);}catch{packet=null;normalized=RyuoLive.normalize(null,0);received=performance.now();transit=0;}setTimeout(poll,700);}
async function refresh(){try{catalog=(await read('/api/catalog')).titles;$('#count').textContent=catalog.filter(r=>r.movie).length+' / 27';$('#games').replaceChildren(...catalog.map(row=>{const b=document.createElement('button');b.dataset.slug=row.slug;b.append(document.createTextNode(row.title));const sub=document.createElement('small');sub.textContent=row.character;b.append(sub);b.addEventListener('click',()=>select(row));if(row.slug===selected?.slug)b.classList.add('active');return b;}));const next=catalog.find(r=>r.slug===selected?.slug)||catalog.find(r=>r.slug==='portal');if(!selected||next.movie!==selected.movie||next.curved!==selected.curved||next.videoRevision!==selected.videoRevision)select(next);}catch{}setTimeout(refresh,7000);}
$('#folded').addEventListener('click',()=>setView('folded'));$('#flat').addEventListener('click',()=>setView('flat'));$('#hud').addEventListener('click',()=>{showHud=!showHud;$('#hud').textContent=showHud?'Sensors on':'Artwork only';$('#hud').classList.toggle('active',showHud);$('#hud').setAttribute('aria-pressed',String(showHud));updateDetails();});$('#pause').addEventListener('click',()=>{paused=!paused;$('#pause').textContent=paused?'Play':'Pause';$('#pause').setAttribute('aria-pressed',String(paused));if(paused)video.pause();else if(selected?.movie)video.play().catch(()=>{});});
function frame(now){const dt=Math.min(100,now-last);last=now;if(!paused)clock+=dt/1000;if(settings&&now-lastDraw>33&&!document.hidden){const age=Math.max(0,now-received),presentation=RyuoLive.present(normalized,age),weather=RyuoWeather.present(packet?.weather,settings.weather.location,settings.weather.units,age+transit);if(standby)paintStandalone(ctx,standaloneDefaults,settings,clock,backdrop);else if(showHud)painter.draw(settings,presentation,weather,clock,packet);else backdrop(ctx);if(view==='folded'&&fold&&!fold.draw())setView('flat');$('#live-state').textContent=standby?'STANDALONE PREVIEW  /  30%':previewDisclosure(packet,presentation).label;lastDraw=now;}requestAnimationFrame(frame);}
try{settings=(await read('/api/settings')).settings;settings={...settings,guides:false};updateDetails();fold=createFoldRenderer($('#fold'),canvas,settings);if(!fold)setView('flat');await refresh();poll();requestAnimationFrame(frame);}catch(error){$('#play-state').textContent=error.message;}
document.addEventListener('visibilitychange',()=>{if(document.hidden)video.pause();else if(!paused&&selected?.movie)video.play().catch(()=>{});});window.addEventListener('pagehide',()=>{video.pause();video.removeAttribute('src');video.load();});
