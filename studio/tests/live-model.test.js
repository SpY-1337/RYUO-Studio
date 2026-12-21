'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const live=require('../ui/live-model.js');
test('photo geometry keeps a side and elevation invalidates alignment',()=>{
 const old={front:60,bend:22,angle:56,pitch:30,fold:'right',calibrationConfirmed:true};
 assert.equal(live.calibrationAfterEdit(old,{...old,pitch:31}).calibrationConfirmed,false);
 const wider=live.calibrationAfterEdit(old,{...old,front:76});
 assert.equal(wider.bend,12);assert.equal(wider.calibrationConfirmed,false);
 assert.equal(live.calibrationAfterEdit(old,{...old,accent:'blue'}).calibrationConfirmed,true);
});
test('camera follows target-relative seated yaw and elevation, mirrored left',()=>{
 const eye=live.cameraEye(56,30,'right'),relative=[eye[0],eye[1],eye[2]+.16];
 assert.ok(Math.abs(Math.hypot(...relative)-2.63)<1e-10);
 assert.ok(Math.abs(Math.atan2(relative[0],relative[2])*180/Math.PI-56)<1e-10);
 assert.ok(Math.abs(Math.asin(relative[1]/2.63)*180/Math.PI-30)<1e-10);
 const left=live.cameraEye(56,30,'left');assert.equal(left[0],-eye[0]);assert.equal(left[1],eye[1]);assert.equal(left[2],eye[2]);
});
test('projection fits every mesh and bezel corner at seated and extreme geometry',()=>{
 const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=v=>v.map(x=>x/Math.hypot(...v));
 for(const [front,bend,angle,pitch]of[[60,22,56,30],[76,12,75,45],[52,24,0,0],[64,24,75,45]])for(const fold of['right','left'])for(const aspect of[.6,1,1.9,3.6]){
  const distance=live.cameraDistance(front,bend,angle,pitch,fold,aspect),eye=live.cameraEye(angle,pitch,fold,distance),forward=unit([0-eye[0],0-eye[1],-.16-eye[2]]),right=unit(cross(forward,[0,1,0])),up=cross(right,forward);
  for(const p of live.surfacePoints(front,bend,fold))for(const y of[-.5,.5]){
   const offset=[p.x*1.029-eye[0],y*1.029-eye[1],p.z-eye[2]],depth=dot(offset,forward);
   assert.ok(depth>.1);assert.ok(Math.abs(dot(offset,right)/(depth*Math.tan(.55/2)*aspect))<=.900001);
   assert.ok(Math.abs(dot(offset,up)/(depth*Math.tan(.55/2)))<=.900001);
  }
 }
});
function envelope(){return {studioSchemaVersion:1,bridgeAgeMs:200,storageAgeMs:200,
 gpuSnapshot:{schemaVersion:1,status:'LIVE',pinSourceOk:true,sequence:42,sourceAgeMs:400,
 pins:[1,2,3,4,5,6].map((pin)=>({pin,currentA:pin/10,voltageV:12,peakA:1})),
 gpu:{name:'Actual GPU',temperatureC:48.24,memoryTemperatureC:null,powerW:48.38,fans:[{fan:1,rpm:0,percent:0},{fan:2,rpm:1320,percent:30}]},
 imbalance:{state:'LOW_LOAD',meanA:.35,spreadA:.5,maxDeviationPct:null,worstPin:6},diagnosticConfig:{minimumMeanA:1,deviationPct:20,spreadA:.5,persistSeconds:3}},
 system:{status:'LIVE',sourceAgeMs:500,cpu:{packageTemperatureC:59,temperatureC:48,loadPercent:12},motherboard:{temperatureC:29},fans:[{name:'Water Pump+ 1',rpm:3146}],memory:{loadPercent:46},disk:{activityPercent:0}},
 storage:[{id:'C:',path:'C:\\',totalBytes:1000,usedBytes:400,freeBytes:600}]};}
test('six actual current identities, null temperature and true zero fans survive normalization',()=>{
 const view=live.present(live.normalize(envelope(),100),0);
 assert.equal(view.gpuStatus,'LIVE');assert.deepEqual(view.pins.map(p=>p.currentA),[.1,.2,.3,.4,.5,.6]);
 assert.equal(view.gpu.memoryTemperatureC,null);assert.equal(view.gpu.fans[0].rpm,0);
 assert.equal(view.gpu.fans[1].rpm,1320);assert.equal(view.imbalance.state,'LOW_LOAD');assert.equal(view.imbalance.maxDeviationPct,null);
 assert.equal(view.system.cpu.packageTemperatureC,59);assert.equal(view.storage[0].freeBytes,600);
});
test('source, bridge, transport and elapsed ages all count; expired pins clear',()=>{
 const frame=live.normalize(envelope(),100);
 assert.equal(live.present(frame,2300).gpuStatus,'LIVE');
 const old=live.present(frame,2301);assert.equal(old.gpuStatus,'STALE');assert.ok(old.pins.every(p=>p.currentA===null));
 assert.equal(old.gpu.temperatureC,null);assert.equal(old.imbalance.state,'UNAVAILABLE');
});
test('duplicate and missing pin identities and invalid current values cannot produce live pins',()=>{
 for(const mutate of [e=>e.gpuSnapshot.pins[5].pin=5,e=>e.gpuSnapshot.pins.pop(),e=>e.gpuSnapshot.pins[0].currentA=true,e=>e.gpuSnapshot.pins[0].currentA=NaN,e=>e.gpuSnapshot.pins[0].currentA=-1]){
  const data=envelope();mutate(data);const view=live.present(live.normalize(data,0),0);
  assert.notEqual(view.gpuStatus,'LIVE');assert.ok(view.pins.every(p=>p.currentA===null));
 }
});
test('GPU outage leaves fresh CPU and drive capacity available',()=>{
 const data=envelope();data.gpuSnapshot=null;const view=live.present(live.normalize(data,0),0);
 assert.equal(view.gpuStatus,'UNAVAILABLE');assert.equal(view.hostStatus,'LIVE');assert.equal(view.system.cpu.packageTemperatureC,59);assert.equal(view.storage[0].freeBytes,600);
});
test('stale host source clears host fields while GPU remains live',()=>{
 const data=envelope();data.system.sourceAgeMs=3001;const view=live.present(live.normalize(data,0),0);
 assert.equal(view.gpuStatus,'LIVE');assert.equal(view.hostStatus,'STALE');assert.equal(view.system.cpu.packageTemperatureC,null);assert.deepEqual(view.system.fans,[]);
});
test('optional invalid metrics stay null rather than becoming invented zero',()=>{
 const data=envelope();data.gpuSnapshot.gpu.temperatureC=true;data.gpuSnapshot.gpu.powerW=Infinity;
 data.gpuSnapshot.gpu.fans[0].rpm=-1;const view=live.present(live.normalize(data,0),0);
 assert.equal(view.gpuStatus,'LIVE');assert.equal(view.gpu.temperatureC,null);assert.equal(view.gpu.powerW,null);assert.equal(view.gpu.fans[0].rpm,null);
});
test('invalid envelopes or timing never appear live',()=>{
 for(const data of [null,{}, {...envelope(),studioSchemaVersion:true},{...envelope(),bridgeAgeMs:null}]){
  assert.notEqual(live.present(live.normalize(data,0),0).gpuStatus,'LIVE');
 }
 assert.notEqual(live.present(live.normalize(envelope(),NaN),0).gpuStatus,'LIVE');
 assert.notEqual(live.present(live.normalize(envelope(),0),-1).gpuStatus,'LIVE');
});
test('any physical geometry edit invalidates calibration; appearance does not',()=>{
 const old={front:66,bend:8,angle:40,fold:'right',calibrationConfirmed:true,accent:'mint'};
 for(const [key,value]of [['front',70],['bend',9],['angle',42],['fold','left']])assert.equal(live.calibrationAfterEdit(old,{...old,[key]:value}).calibrationConfirmed,false);
 assert.equal(live.calibrationAfterEdit(old,{...old,accent:'blue'}).calibrationConfirmed,true);
});
test('empty host data is unavailable and per-metric availability preserves true zero',()=>{
 const data=envelope();data.system={status:'LIVE',sourceAgeMs:0,cpu:{},motherboard:{},fans:[]};
 assert.equal(live.present(live.normalize(data,0),0).hostStatus,'UNAVAILABLE');
 assert.equal(live.metricStatus('LIVE',null),'UNAVAILABLE');assert.equal(live.metricStatus('LIVE',false),'UNAVAILABLE');
 assert.equal(live.metricStatus('LIVE',0),'LIVE');assert.equal(live.metricStatus('STALE',0),'STALE');
});
test('unavailable WebGL always uses a drawable view after loading a folded preference',()=>{
 assert.equal(live.previewView('folded',false),'flat');assert.equal(live.previewView('folded',true),'folded');
 assert.equal(live.previewView('front',false),'front');
});
