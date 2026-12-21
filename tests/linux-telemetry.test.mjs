import test from 'node:test';
import assert from 'node:assert/strict';
import live from '../studio/ui/live-model.js';
test('Linux conventional GPU data remains live with all six pin currents unavailable',()=>{
 const raw={studioSchemaVersion:1,bridgeAgeMs:null,gpuSnapshot:null,gpuSensors:{status:'LIVE',sourceAgeMs:100,gpu:{name:'Linux GPU',temperatureC:55,powerW:150,utilizationPercent:10}},system:{status:'UNAVAILABLE'},storageAgeMs:0,storage:[{id:'/home',totalBytes:1000,usedBytes:400,freeBytes:500}]};
 const frame=live.present(live.normalize(raw,10),20);assert.equal(frame.gpuStatus,'UNAVAILABLE');assert.equal(frame.gpuSensorStatus,'LIVE');assert.equal(frame.gpu.temperatureC,55);assert.ok(frame.pins.every(p=>p.currentA===null));assert.equal(frame.storage[0].id,'/home');
 const expired=live.present(live.normalize(raw,10),3000);assert.equal(expired.gpu.temperatureC,null);assert.equal(expired.gpuSensorStatus,'STALE');
});

test('native Linux pins and conventional GPU measurements keep independent freshness',()=>{
 const raw={studioSchemaVersion:1,capabilities:{platform:'linux'},bridgeAgeMs:0,
  gpuSnapshot:{schemaVersion:1,status:'LIVE',pinSourceOk:true,sourceAgeMs:0,sequence:1,gpu:{name:'Astral pins'},pins:Array.from({length:6},(_,i)=>({pin:i+1,currentA:2,voltageV:12}))},
  gpuSensors:{status:'LIVE',sourceAgeMs:2800,gpu:{name:'Astral GPU',temperatureC:58,powerW:250}},system:{status:'UNAVAILABLE'}};
 const frame=live.present(live.normalize(raw,0),0);assert.equal(frame.gpuStatus,'LIVE');assert.equal(frame.gpu.temperatureC,58);
 const later=live.present(live.normalize(raw,0),250);assert.equal(later.gpuStatus,'LIVE');assert.equal(later.pins[5].currentA,2);assert.equal(later.gpuSensorStatus,'STALE');assert.equal(later.gpu.temperatureC,null);
});

test('stale and failed pin feeds retain a useful visible status and source reason',()=>{
 const raw={studioSchemaVersion:1,capabilities:{platform:'linux'},gpuSnapshot:{schemaVersion:1,status:'SOURCE_ERROR',errors:['Permission denied on selected adapter']},system:{status:'UNAVAILABLE'}};
 const p=live.normalize(raw,0);assert.match(p.error,/Permission denied/);assert.match(live.feedLabel(p),/source error/i);
 assert.match(live.feedLabel({...p,gpuStatus:'STALE'}),/stale/i);assert.match(live.feedLabel({...p,gpuStatus:'STALE'},true),/Simulation.*stale/i);
 assert.equal(live.metricStatus('STALE',null),'STALE');
});

test('another GPU cannot supply temperatures beside a native six-pin frame',()=>{
 const raw={studioSchemaVersion:1,capabilities:{platform:'linux'},bridgeAgeMs:0,
  gpuSnapshot:{schemaVersion:1,status:'LIVE',pinSourceOk:true,sourceAgeMs:10,gpu:{name:'Astral',pciBusId:'0000:01:00.0',temperatureC:55},pins:Array.from({length:6},(_,i)=>({pin:i+1,currentA:2,voltageV:12}))},
  gpuSensors:{status:'LIVE',sourceAgeMs:0,gpu:{name:'Other GPU',pciBusId:'00000000:02:00.0',temperatureC:90}},system:{status:'UNAVAILABLE'}};
 const p=live.normalize(raw,0);assert.equal(p.gpu.temperatureC,55);assert.equal(p.gpuStatus,'LIVE');
 raw.gpuSensors.gpu.pciBusId='00000000:01:00.0';assert.equal(live.normalize(raw,0).gpu.temperatureC,90);
});
