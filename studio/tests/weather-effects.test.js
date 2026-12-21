const test=require('node:test');
const assert=require('node:assert/strict');
require('../ui/weather-effects.js');

test('rain and storm drops remain in the side region after sustained uptime',()=>{
 for(const effect of ['rain','storm'])for(const time of [0,4000,200000,1000000]){
  const drops=[];
  const context=new Proxy({
   createLinearGradient(){return{addColorStop(){}};},
   moveTo(x,y){this.start=[x,y];},
   stroke(){if(this.strokeStyle.startsWith('rgba(175,215,237,'))drops.push(this.start);}
  },{get(object,key){return key in object?object[key]:()=>{};}});
  globalThis.RyuoAtmosphere.draw(context,{x:1344,width:896,height:1080},{effect,isDay:true},time,35);
  assert.equal(drops.length,effect==='rain'?62:100);
  assert.ok(drops.every(([x])=>x>=0&&x<896),`${effect} escaped the clip at ${time}`);
 }
});
