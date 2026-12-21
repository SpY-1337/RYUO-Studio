// PC movies are composed before sensor widgets. No MediaRecorder or game capture.
const finite=(v,lo,hi)=>typeof v==='number'&&Number.isFinite(v)&&v>=lo&&v<=hi;
export function validateVideoCatalog(value){
 if(value?.format!=='ryuo-background-library'||value.version!==1||value.storage!=='pc'||!Array.isArray(value.clips)||value.clips.length>32)throw new TypeError('Invalid movie catalog');
 const seen=new Set();
 for(const c of value.clips){
  if(!c||!(/^(?:valve-[a-z0-9-]{1,40}|orbit|rain|race|crimson|weather)$/).test(c.scene)||seen.has(c.scene)||!/^[a-f0-9]{64}$/.test(c.sha256)||c.url!=='/api/backgrounds/'+c.sha256+'.webm'||!Number.isInteger(c.bytes)||!finite(c.bytes,1,c.program===true?1073741824:536870912)||c.width!==2240||c.height!==1080||!finite(c.fps,1,60)||!finite(c.durationSeconds,1,c.program===true?3600:600)||c.program!==undefined&&typeof c.program!=='boolean'||c.loop!==undefined&&typeof c.loop!=='boolean'||c.startSeconds!==undefined&&!finite(c.startSeconds,0,c.durationSeconds)||c.playbackId!==undefined&&!/^[a-f0-9]{32}$/.test(c.playbackId))throw new TypeError('Invalid movie entry');
  seen.add(c.scene);
 }
 return value.clips.map(c=>Object.freeze({...c}));
}
export class VideoBackdrop{
 constructor({video,clock=()=>performance.now(),catalog=null}={}){
  this.video=video;this.clock=clock;this.clips=new Map();this.scene=null;this.identity=null;this.ready=false;this.failed=false;this.retryAt=0;this.lastProgress=0;this.position=-1;this.generation=0;this.playing=false;this.suspended=false;
  video.muted=true;video.loop=true;video.playsInline=true;video.preload='auto';
  video.addEventListener('loadeddata',()=>{if(this.scene&&!this.failed&&video.videoWidth===2240&&video.videoHeight===1080){if(!this.startApplied){video.currentTime=Math.max(0,Math.min(this.currentClip?.startSeconds||0,(this.currentClip?.durationSeconds||1)-.04));this.startApplied=true;}this.ready=true;this.lastProgress=this.clock();this.fadeStarted=this.clock();this.position=video.currentTime;}});
  video.addEventListener('error',()=>{if(this.scene){console.warn('RYUO background decoder:',video.error?.code,video.error?.message);this.fail();}});
  video.addEventListener('ended',()=>{if(this.scene&&!video.loop){this.ended=true;this.playing=false;video.pause();this.lastProgress=this.clock();}});
  if(catalog)this.install(catalog);
 }
 install(catalog){this.clips=new Map(validateVideoCatalog(catalog).map(c=>[c.scene,c]));}
 clear(){this.generation++;this.video.pause();this.playing=false;this.video.removeAttribute('src');this.video.load();this.ready=false;this.position=-1;this.suspended=false;this.ended=false;this.startApplied=false;this.currentClip=null;}
 fail(){this.failed=true;this.retryAt=this.clock()+5000;this.clear();}
 suspend(){this.video.pause();this.playing=false;this.lastProgress=this.clock();this.suspended=true;}
 dispose(){this.scene=null;this.identity=null;this.clear();}
 draw(ctx,state){
  const clip=this.clips.get(state.scene),now=this.clock();
  if(!clip){if(this.scene){this.scene=null;this.identity=null;this.clear();}return false;}
  const identity=clip.sha256+':'+(clip.playbackId||'');
  if(this.scene!==state.scene||this.identity!==identity||this.failed&&now>=this.retryAt){
   this.clear();this.scene=state.scene;this.identity=identity;this.currentClip=clip;this.video.loop=clip.loop!==false;this.failed=false;this.ready=false;this.lastProgress=now;this.video.src=clip.url;this.video.load();return false;
  }
  if(this.failed)return false;
  if(this.suspended){this.lastProgress=now;this.suspended=false;}
  const moving=!this.ended&&!state.paused&&!state.reducedMotion&&finite(state.motion,.001,100);
  if(this.ready&&this.video.currentTime!==this.position){this.lastProgress=now;this.position=this.video.currentTime;}
  if(!moving&&this.ready)this.lastProgress=now;
  if((moving||!this.ready)&&now-this.lastProgress>3000){this.fail();return false;}
  if(!this.ready||this.video.readyState<2)return false;
  if(moving){
   this.video.playbackRate=clip.program?1:Math.max(.25,Math.min(1.5,state.motion/100*1.5));
   if(!this.playing){this.playing=true;this.lastProgress=now;const generation=this.generation;Promise.resolve(this.video.play()).catch(()=>{if(generation===this.generation)this.fail();});}
  }else this.suspend();
  const fade=moving?Math.min(1,Math.max(0,(now-this.fadeStarted)/900)):1;
  ctx.save();ctx.globalAlpha=(ctx.globalAlpha??1)*fade*fade*(3-2*fade);if(state.fold==='left'){ctx.translate(2240,0);ctx.scale(-1,1);}ctx.drawImage(this.video,0,0,2240,1080);ctx.restore();return true;
 }
}
const EMPTY_CATALOG={format:'ryuo-background-library',version:1,storage:'pc',clips:[]};
export function videoCatalogPath(state){
 if((/^(?:valve-[a-z0-9-]{1,40}|orbit|rain|race|crimson|weather)$/).test(state.scene||'')){
  if(/^[a-f0-9]{64}$/.test(state.backgroundProgram||''))return '/api/shows/preview?scene='+encodeURIComponent(state.scene)+'&program='+state.backgroundProgram;
  if(/^[a-z0-9][a-z0-9-]{0,59}$/.test(state.backgroundPreset||''))return '/api/shows/preview?scene='+encodeURIComponent(state.scene)+'&preset='+state.backgroundPreset;
 }
 return /^[a-z0-9][a-z0-9-]{0,59}$/.test(state.previewProfileId||'')&&(/^(?:valve-[a-z0-9-]{1,40}|orbit|rain|race|crimson|weather)$/).test(state.scene||'')?'/api/backgrounds/preview?profile='+encodeURIComponent(state.previewProfileId)+'&scene='+encodeURIComponent(state.scene)+(/^[a-f0-9]{64}$/.test(state.previewMedia||'')?'&media='+state.previewMedia:''):'/api/backgrounds';
}
export class VideoCatalogLoader{
 constructor({player,read,schedule=(fn,ms)=>setTimeout(fn,ms),cancel=id=>clearTimeout(id),visible=()=>!document.hidden}){
  this.player=player;this.read=read;this.schedule=schedule;this.cancel=cancel;this.visible=visible;this.path=null;this.epoch=0;this.controller=null;this.timer=null;this.stopped=false;
 }
 select(path){
  if(this.stopped||path===this.path)return;
  this.epoch++;this.controller?.abort();this.cancel(this.timer);this.path=path;this.player.install(EMPTY_CATALOG);this.refresh();
 }
 async refresh(){
  if(this.stopped)return;
  if(!this.visible()){this.timer=this.schedule(()=>this.refresh(),1500);return;}
  const epoch=this.epoch,controller=new AbortController();this.controller=controller;
  const deadline=this.schedule(()=>controller.abort(),2500);
  try{const catalog=await this.read(this.path,controller.signal);if(!this.stopped&&epoch===this.epoch)this.player.install(catalog);}
  catch{if(!this.stopped&&epoch===this.epoch)this.player.install(EMPTY_CATALOG);}
  finally{this.cancel(deadline);if(!this.stopped&&epoch===this.epoch){this.controller=null;this.timer=this.schedule(()=>this.refresh(),1500);}}
 }
 wake(){if(!this.stopped&&!this.controller){this.cancel(this.timer);this.refresh();}}
 stop(){this.stopped=true;this.epoch++;this.cancel(this.timer);this.controller?.abort();this.player.dispose();}
}
let shared=null,loader=null;
if(typeof document!=='undefined'){
 const video=document.createElement('video');video.hidden=true;video.setAttribute('aria-hidden','true');video.dataset.ryuoBackground='pc';document.body.append(video);shared=new VideoBackdrop({video});
 loader=new VideoCatalogLoader({player:shared,read:async(path,signal)=>{const response=await fetch(path,{cache:'no-store',signal});if(!response.ok)throw Error('Background library unavailable');return response.json();}});
 loader.select('/api/backgrounds');
 document.addEventListener('visibilitychange',()=>{if(document.hidden)shared.suspend();else loader.wake();});
 window.addEventListener('pagehide',()=>loader.stop());
}
export function drawStreamedBackground(ctx,state){loader?.select(videoCatalogPath(state));return shared?.draw(ctx,{...state,reducedMotion:state.reducedMotion||matchMedia('(prefers-reduced-motion: reduce)').matches})||false;}
