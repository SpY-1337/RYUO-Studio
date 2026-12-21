import test from 'node:test';
import assert from 'node:assert/strict';
import '../studio/ui/weather-effects.js';
import {createCompanionPainter} from '../studio/ui/companion-painter.mjs';

function canvas(){
 const texts=[],fills=[];
 const ctx=new Proxy({globalAlpha:1,measureText:s=>({width:String(s).length*10}),fillText:s=>texts.push(String(s)),fillRect:(...args)=>fills.push(args),createLinearGradient:()=>({addColorStop(){}}),createRadialGradient:()=>({addColorStop(){}})}, {get:(target,key)=>key in target?target[key]:()=>{}});
 return {ctx,texts,fills};
}
const settings={accent:'mint',motion:50,weather:{effects:true,location:{timezone:'Europe/London'}}};
const weather={status:'LIVE',locationName:'Bromsgrove',temperature:8,unit:'°C',condition:'Light drizzle',feelsLike:3,high:9,low:3,wind:30,windUnit:'km/h',humidity:88,ageMs:1000,effect:'rain',isDay:false};
const frame={platform:'linux',storage:[{id:'/',totalBytes:100*2**30,usedBytes:40*2**30,freeBytes:60*2**30}],system:{disk:{activityPercent:5}}};

test('custom weather renders full content and subsequent changed sensor frames',()=>{
 const {ctx,texts,fills}=canvas(),painter=createCompanionPainter(ctx),widget={type:'weather',title:'Local weather',textScale:100};
 painter.draw(widget,settings,frame,weather,1);
 assert.ok(texts.includes('Bromsgrove'));assert.ok(texts.includes('8°C'));assert.ok(fills.some(a=>a[2]===580&&a[3]===1080));
 painter.draw(widget,settings,frame,{...weather,temperature:9,status:'STALE',statusLabel:'Stale data'},2);
 assert.ok(texts.includes('9°C'));assert.ok(texts.includes('STALE DATA'));
});

test('tall custom storage renders live mount data across frames',()=>{
 const {ctx,texts}=canvas(),painter=createCompanionPainter(ctx),widget={type:'storage',title:'Storage',textScale:100};
 painter.draw(widget,settings,frame,weather,1);assert.ok(texts.includes('/ DRIVE'));assert.ok(texts.includes('60.0'));
 painter.draw(widget,settings,{...frame,storage:[]},weather,2);assert.ok(texts.includes('NO DRIVE DATA'));
});
