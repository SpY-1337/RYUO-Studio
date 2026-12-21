import test from 'node:test';
import assert from 'node:assert/strict';
import {VideoBackdrop,validateVideoCatalog} from '../studio/ui/video-backgrounds.mjs';
import * as videoApi from '../studio/ui/video-backgrounds.mjs';
const sha='a'.repeat(64),entry={scene:'valve-portal',url:'/api/backgrounds/'+sha+'.webm',sha256:sha,bytes:2000,width:2240,height:1080,fps:30,durationSeconds:12};
const catalog={format:'ryuo-background-library',version:1,storage:'pc',clips:[entry]};
const config={scene:'valve-portal',fold:'right',paused:false,motion:35};
test('decoded movie fades in without fading widgets, and reduced motion skips the fade',()=>{
 const m=mock(),alphas=[],stack=[];m.ctx.globalAlpha=1;m.ctx.save=()=>stack.push(m.ctx.globalAlpha);m.ctx.restore=()=>{m.ctx.globalAlpha=stack.pop();};m.ctx.drawImage=()=>alphas.push(m.ctx.globalAlpha);
 m.player.draw(m.ctx,config);m.handlers.loadeddata();m.player.draw(m.ctx,config);
 m.tick(450);m.video.currentTime=.45;m.player.draw(m.ctx,config);
 m.tick(900);m.video.currentTime=.9;m.player.draw(m.ctx,config);
 assert.deepEqual(alphas,[0,.5,1]);assert.equal(m.ctx.globalAlpha,1);
 m.player.draw(m.ctx,{...config,reducedMotion:true});assert.equal(alphas.at(-1),1);
});
function mock(){let now=0;const handlers={};const video={muted:false,loop:false,playsInline:false,readyState:4,videoWidth:2240,videoHeight:1080,currentTime:0,playbackRate:1,play(){this.played=true;return Promise.resolve();},pause(){this.played=false;},load(){},removeAttribute(){this.src='';},addEventListener(k,f){handlers[k]=f;}};const draw=[];const ctx={save(){},restore(){},translate(...x){draw.push(['translate',...x]);},scale(...x){draw.push(['scale',...x]);},drawImage(...x){draw.push(['draw',...x]);}};return{video,handlers,ctx,draw,player:new VideoBackdrop({video,clock:()=>now,catalog}),tick(v){now=v;}};}
test('video catalog accepts only immutable local native-resolution clips',()=>{
 assert.equal(validateVideoCatalog(catalog).length,1);
 for(const patch of [{url:'https://example.com/movie.webm'},{url:entry.url+'?x=1'},{width:4096},{sha256:'bad'},{bytes:Infinity},{fps:0}])assert.throws(()=>validateVideoCatalog({...catalog,clips:[{...entry,...patch}]}));
});
test('video is behind the widgets and mirrors the scene only',()=>{
 const m=mock();assert.equal(m.player.draw(m.ctx,config),false);m.handlers.loadeddata();assert.equal(m.player.draw(m.ctx,{...config,fold:'left'}),true);assert.equal(m.video.muted,true);assert.equal(m.video.loop,true);assert.ok(m.draw.some(x=>x[0]==='scale'&&x[1]===-1));
});
test('pause, motion zero and reduced motion retain a still frame',()=>{
 const m=mock();m.player.draw(m.ctx,config);m.handlers.loadeddata();m.player.draw(m.ctx,config);assert.equal(m.video.played,true);
 for(const state of [{...config,paused:true},{...config,motion:0},{...config,reducedMotion:true}]){assert.equal(m.player.draw(m.ctx,state),true);assert.equal(m.video.played,false);}
 m.player.draw(m.ctx,config);assert.equal(m.video.played,true);
});
test('error or stalled stream falls back, with bounded retry',()=>{
 const m=mock();m.player.draw(m.ctx,config);m.handlers.loadeddata();m.player.draw(m.ctx,config);m.tick(3100);assert.equal(m.player.draw(m.ctx,config),false);assert.equal(m.video.played,false);
 m.tick(3500);assert.equal(m.player.draw(m.ctx,config),false);m.tick(9000);m.player.draw(m.ctx,config);m.handlers.loadeddata();assert.equal(m.player.draw(m.ctx,config),true);m.handlers.error();assert.equal(m.player.draw(m.ctx,config),false);
});
test('leaving a game releases media and never changes settings',()=>{
 const m=mock(),before=JSON.stringify(config);m.player.draw(m.ctx,config);m.handlers.loadeddata();assert.equal(m.player.draw(m.ctx,{...config,scene:'orbit'}),false);assert.equal(m.video.src,'');assert.equal(JSON.stringify(config),before);
});

test('a new original-character hash reloads within the same game family',()=>{
 const m=mock();m.player.draw(m.ctx,config);m.handlers.loadeddata();m.player.draw(m.ctx,config);
 const next={...entry,sha256:'b'.repeat(64),url:'/api/backgrounds/'+'b'.repeat(64)+'.webm'};
 m.player.install({...catalog,clips:[next]});
 assert.equal(m.player.draw(m.ctx,config),false);
 assert.equal(m.video.src,next.url);
 m.handlers.loadeddata();assert.equal(m.player.draw(m.ctx,config),true);
});

test('refreshing unchanged media preserves the current decoded movie',()=>{
 const m=mock();m.player.draw(m.ctx,config);m.handlers.loadeddata();m.player.draw(m.ctx,config);m.video.currentTime=3;
 m.player.install(structuredClone(catalog));assert.equal(m.player.draw(m.ctx,config),true);assert.equal(m.video.currentTime,3);
});

test('profile preview requests its own movie and ignores a late runtime catalog',async()=>{
 assert.equal(typeof videoApi.VideoCatalogLoader,'function');assert.equal(typeof videoApi.videoCatalogPath,'function');
 const m=mock();let resolveRuntime;const next={...entry,sha256:'c'.repeat(64),url:'/api/backgrounds/'+'c'.repeat(64)+'.webm'};
 const path=videoApi.videoCatalogPath({...config,previewProfileId:'steam-620'});
 assert.equal(path,'/api/backgrounds/preview?profile=steam-620&scene=valve-portal');
 const loader=new videoApi.VideoCatalogLoader({player:m.player,read:p=>p==='/api/backgrounds'?new Promise(r=>{resolveRuntime=r;}):Promise.resolve({...catalog,clips:[next]}),schedule:()=>0,cancel:()=>{},visible:()=>true});
 try{
  loader.select('/api/backgrounds');loader.select(path);await new Promise(setImmediate);
  m.player.draw(m.ctx,config);m.handlers.loadeddata();assert.equal(m.player.draw(m.ctx,config),true);assert.equal(m.video.src,next.url);
  resolveRuntime(catalog);await new Promise(setImmediate);assert.equal(m.player.draw(m.ctx,config),true);assert.equal(m.video.src,next.url);
 }finally{loader.stop();}
});

test('leaving a profile preview clears its character until the runtime catalog returns',async()=>{
 assert.equal(typeof videoApi.VideoCatalogLoader,'function');
 const m=mock();let resolve;const loader=new videoApi.VideoCatalogLoader({player:m.player,read:()=>new Promise(r=>{resolve=r;}),schedule:()=>0,cancel:()=>{},visible:()=>true});
 try{
  m.player.draw(m.ctx,config);m.handlers.loadeddata();assert.equal(m.player.draw(m.ctx,config),true);
  loader.select('/api/backgrounds');assert.equal(m.player.draw(m.ctx,config),false);assert.equal(m.video.src,'');
  resolve(catalog);await new Promise(setImmediate);m.player.draw(m.ctx,config);m.handlers.loadeddata();assert.equal(m.player.draw(m.ctx,config),true);
 }finally{loader.stop();}
});

test('default catalog timers do not bind browser functions to the loader',()=>{
 const savedSchedule=globalThis.setTimeout,savedCancel=globalThis.clearTimeout,m=mock();let loader;
 const timer=function(){assert.ok(this===undefined||this===globalThis,'Browser timers reject an unrelated receiver');return 0;};
 try{globalThis.setTimeout=timer;globalThis.clearTimeout=timer;loader=new videoApi.VideoCatalogLoader({player:m.player,read:()=>new Promise(()=>{}),visible:()=>true});loader.select('/api/backgrounds');}
 finally{try{loader?.stop();}finally{globalThis.setTimeout=savedSchedule;globalThis.clearTimeout=savedCancel;}}
});
test('intentional long hidden pause resumes without a stall or reload',()=>{
 const m=mock();m.player.draw(m.ctx,config);m.handlers.loadeddata();m.player.draw(m.ctx,config);m.tick(100);m.player.suspend();m.tick(10100);assert.equal(m.player.draw(m.ctx,config),true);assert.equal(m.player.failed,false);assert.equal(m.video.played,true);
});
test('first-frame deadline applies while paused, motion-zero and reduced motion',()=>{
 for(const state of [{...config,paused:true},{...config,motion:0},{...config,reducedMotion:true}]){const m=mock();m.player.draw(m.ctx,state);m.tick(4000);assert.equal(m.player.draw(m.ctx,state),false);assert.equal(m.player.failed,true);}
});
test('prepared programs keep real seconds, seek once, hold their final frame and restart only on apply',()=>{
 const m=mock(),program={...entry,program:true,loop:false,startSeconds:3,playbackId:'1'.repeat(32),durationSeconds:2400,bytes:800000000};
 m.player.install({...catalog,clips:[program]});m.player.draw(m.ctx,config);m.handlers.loadeddata();m.player.draw(m.ctx,config);
 assert.equal(m.video.currentTime,3);assert.equal(m.video.playbackRate,1);assert.equal(m.video.loop,false);
 m.video.currentTime=5;m.player.install({...catalog,clips:[{...program,startSeconds:6}]});m.player.draw(m.ctx,config);assert.equal(m.video.currentTime,5,'Polling must not keep seeking');
 m.handlers.ended();m.tick(10000);assert.equal(m.player.draw(m.ctx,config),true);assert.equal(m.player.failed,false);assert.equal(m.video.played,false);
 m.player.install({...catalog,clips:[{...program,playbackId:'2'.repeat(32),startSeconds:0}]});assert.equal(m.player.draw(m.ctx,config),false);m.handlers.loadeddata();m.player.draw(m.ctx,config);assert.equal(m.video.currentTime,0);
});
test('personal clips and long programs have explicit bounded playback metadata',()=>{
 assert.equal(validateVideoCatalog({...catalog,clips:[{...entry,durationSeconds:600,bytes:536870912}]}).length,1);
 for(const bad of [{durationSeconds:601},{bytes:536870913},{program:true,durationSeconds:3601},{program:true,bytes:1073741825},{loop:'yes'},{program:'true'},{startSeconds:-1},{startSeconds:13},{playbackId:'../bad'}])assert.throws(()=>validateVideoCatalog({...catalog,clips:[{...entry,...bad}]}));
});
