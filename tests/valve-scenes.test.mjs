import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {VALVE_SCENES,validateCatalog,layerFrame,createValvePainter} from '../studio/ui/valve-scenes.mjs';
import {profilePreview} from '../studio/ui/game-profiles.mjs';
const raw=JSON.parse(readFileSync(new URL('../studio/ui/valve-scenes.json',import.meta.url),'utf8'));

test('all Valve scene families have bounded shared artwork',()=>{
 const catalog=validateCatalog(raw);assert.deepEqual(Object.keys(catalog.scenes).sort(),Object.keys(VALVE_SCENES).sort());assert.ok(Object.hasOwn(catalog.scenes,'valve-ricochet'));assert.ok(Object.hasOwn(catalog.scenes,'valve-deathmatch'));
 for(const scene of Object.values(catalog.scenes)){assert.ok(scene.layers.length>=3);assert.ok(scene.layers.some(l=>l.dx||l.dy||l.pulse));}
 const bad=structuredClone(raw);Object.values(bad.scenes)[0].layers[0].shapes[0].op='script';assert.throws(()=>validateCatalog(bad));
 const bad2=structuredClone(raw);Object.values(bad2.scenes)[0].layers[0].dx=Infinity;assert.throws(()=>validateCatalog(bad2));
});
test('layer motion is deterministic, eased and frozen by pause or zero intensity',()=>{
 const l={x:5,y:8,dx:20,dy:10,period:12,phase:0,opacity:.8,pulse:.1};
 assert.deepEqual(layerFrame(l,3,100),layerFrame(l,3,100));assert.notDeepEqual(layerFrame(l,0,100),layerFrame(l,3,100));
 assert.deepEqual(layerFrame(l,0,0),layerFrame(l,100,0));assert.deepEqual(layerFrame(l,0,35,true),layerFrame(l,100,35,true));
 assert.deepEqual(layerFrame(l,NaN,35),layerFrame(l,0,35));
 for(let t=0;t<30;t+=.1){const f=layerFrame(l,t,100);assert.ok(Math.abs(f.x-5)<=20.001&&Math.abs(f.y-8)<=10.001&&f.opacity>=0&&f.opacity<=1);}
});
test('unknown artwork falls back and left folds mirror only the backdrop',()=>{
 const calls=[];const ctx=new Proxy({createLinearGradient:()=>({addColorStop(){}}),createRadialGradient:()=>({addColorStop(){}})},{get:(o,k)=>k in o?o[k]:(...a)=>calls.push([k,...a]),set:(o,k,v)=>(o[k]=v,true)});
 const paint=createValvePainter(ctx,raw);assert.equal(paint({scene:'unknown'},0),false);assert.equal(paint({scene:'constructor'},0),false);assert.equal(calls.length,0);
 assert.equal(paint({scene:'valve-half-life',fold:'left',motion:35,paused:false},2),true);assert.ok(calls.some(c=>c[0]==='scale'&&c[1]===-1));
});
test('Valve previews leave the confirmed default and brightness untouched',()=>{
 const base={scene:'orbit',accent:'mint',brightness:85,front:60,bend:22,fold:'right',calibrationConfirmed:true,layout:{version:1,mode:'default',widgets:[]}};
 const before=JSON.stringify(base);
 for(const id of Object.keys(VALVE_SCENES)){const p=profilePreview(base,{scene:id,accent:'amber',layout:null});assert.equal(p.scene,id);assert.equal(p.brightness,85);assert.equal(p.front,60);}
 assert.equal(JSON.stringify(base),before);
});
