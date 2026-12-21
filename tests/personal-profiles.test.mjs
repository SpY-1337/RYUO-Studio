import test from 'node:test';
import assert from 'node:assert/strict';
import {createPersonalProfile,profileMediaChange} from '../studio/ui/personal-profiles.mjs';
import {profilePreview} from '../studio/ui/game-profiles.mjs';
import {videoCatalogPath,validateVideoCatalog} from '../studio/ui/video-backgrounds.mjs';
import {standaloneDefaults,nightActive,clockOffset,standaloneVeil,paintStandalone} from '../studio/ui/standalone.mjs';

test('both saved legacy and explicit false omit the seconds text; opting in draws it',()=>{
 const original=Date.now;Date.now=()=>Date.parse('2030-01-01T15:12:07Z');
 try{
  for(const showSeconds of [undefined,false,true]){
   const text=[],ctx={save(){},restore(){},fillRect(){},fillText(s){text.push(s);},createLinearGradient(){return {addColorStop(){}};}};
   paintStandalone(ctx,{...standaloneDefaults,showSeconds},{front:60,fold:'right'},0,()=>{});
   assert.equal(text.includes('07'),showSeconds===true);assert.ok(text.includes('15:12'));
  }
 }finally{Date.now=original;}
});

test('clock seconds default off and the character veil has a broad continuous fade',()=>{
 assert.equal(standaloneDefaults.showSeconds,false);
 const {end,stops}=standaloneVeil(1344);assert.equal(end,2240);
 assert.ok(stops.length>=5);assert.equal(stops[0][0],0);assert.equal(stops.at(-1)[0],1);
 assert.ok(stops[1][0]<.4);assert.ok(stops.at(-2)[0]>.7);
});

test('wizard creates an independent profile and keeps inherited layout without editing defaults',()=>{
 const base={accent:'mint',brightness:85,front:60,layout:{version:1,mode:'custom',widgets:[]}},before=structuredClone(base);
 const p=createPersonalProfile({name:'My Portal',processes:'portal2.exe, portal2_linux',scene:'orbit',media:'a'.repeat(64),accent:'blue',capture:false},base,'personal-1');
 assert.equal(p.layout,null);assert.equal(p.media,'a'.repeat(64));assert.deepEqual(p.processes,['portal2.exe','portal2_linux']);assert.deepEqual(base,before);
 assert.throws(()=>createPersonalProfile({name:'Test',processes:'C:\\bad.exe',scene:'orbit',accent:'blue'},base,'personal-1'));
});
test('personal video preview is PC-only and can use a non-Valve fallback scene',()=>{
 const p={id:'personal-1',name:'Test',scene:'orbit',accent:'mint',layout:null,media:'a'.repeat(64)};
 const s=profilePreview({brightness:85,front:60},p);
 assert.equal(s.previewMedia,p.media);assert.equal(s.brightness,85);
 assert.equal(videoCatalogPath(s),'/api/backgrounds/preview?profile=personal-1&scene=orbit&media='+p.media);
 assert.equal(validateVideoCatalog({format:'ryuo-background-library',version:1,storage:'pc',clips:[{scene:'orbit',sha256:p.media,url:'/api/backgrounds/'+p.media+'.webm',bytes:100,width:2240,height:1080,fps:30,durationSeconds:12}]}).length,1);
});
test('standalone defaults and an overnight schedule do not affect online brightness',()=>{
 assert.equal(standaloneDefaults.brightness,30);assert.equal(standaloneDefaults.style,'digital');assert.equal(standaloneDefaults.night.enabled,false);
 assert.equal(nightActive({enabled:true,start:'23:00',end:'07:00'},23*60+20),true);
 assert.equal(nightActive({enabled:true,start:'23:00',end:'07:00'},6*60),true);
 assert.equal(nightActive({enabled:true,start:'23:00',end:'07:00'},12*60),false);
 assert.equal(nightActive({enabled:false,start:'23:00',end:'07:00'},0),false);
});
test('an asynchronous video import retains the profile it started for',()=>{
 let selected='a',saved=null;
 const changed=profileMediaChange((change,id=selected)=>{saved={id,profile:{}};change({},saved.profile);},selected);
 selected='b';changed('a'.repeat(64));assert.equal(saved.id,'a');assert.equal(saved.profile.media,'a'.repeat(64));
});
test('editing another manual-clock preference never rewinds time to dialog opening',()=>{
 const initial='2026-12-19T12:00:00',now=Date.parse(initial+'Z')+60000;
 assert.equal(clockOffset('manual',initial,initial,3600000,now),3600000);
 assert.equal(clockOffset('manual','2026-12-19T14:00:00',initial,3600000,now),7140000);
 assert.equal(clockOffset('computer',initial,initial,3600000,now),0);
});
