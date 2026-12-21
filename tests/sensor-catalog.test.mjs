import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {SENSOR_CATALOG,sensorReading,fanReading} from '../studio/ui/sensor-catalog.mjs';
import {addWidget,defaultLayout,validateLayout} from '../studio/ui/layout-model.mjs';
const require=createRequire(import.meta.url),live=require('../studio/ui/live-model.js');
const packet={studioSchemaVersion:1,bridgeAgeMs:0,system:{status:'LIVE',sourceAgeMs:100,cpu:{temperatureC:49,packageTemperatureC:60,loadPercent:19,usagePercent:13,voltageV:1.355},motherboard:{chipsetTemperatureC:52},fans:[{name:'CPU',rpm:1125},{name:'AIO Pump',rpm:0}],memory:{loadPercent:31,temperatureC:null},disk:{activityPercent:0,temperatureC:null}}};
test('stock CPU usage and load remain distinct, zero stays real, unavailable stays empty',()=>{
 const p=live.present(live.normalize(packet,0),0);
 assert.equal(sensorReading('cpu-load',p).value,'19');assert.equal(sensorReading('cpu-usage',p).value,'13');
 assert.equal(sensorReading('cpu-temperature',p).value,'49');assert.equal(sensorReading('cpu-voltage',p).value,'1.355');
 assert.equal(sensorReading('disk-activity',p).value,'0');assert.equal(sensorReading('memory-temperature',p).status,'UNAVAILABLE');
 assert.equal(fanReading('AIO Pump',p).value,'0');assert.equal(fanReading('missing',p).status,'UNAVAILABLE');
 const expired=live.present(live.normalize(packet,0),3000);assert.equal(sensorReading('cpu-voltage',expired).value,'—');assert.equal(fanReading('CPU',expired).value,'—');
 p.system.fans.push({name:'CPU',rpm:900});assert.equal(fanReading('CPU',p).status,'UNAVAILABLE');
});
test('every catalog tile survives the strict layout contract; arbitrary paths are rejected',()=>{
 for(const sensor of Object.keys(SENSOR_CATALOG))assert.doesNotThrow(()=>validateLayout(addWidget(defaultLayout(),'metric',sensor)));
 assert.doesNotThrow(()=>validateLayout(addWidget(defaultLayout(),'system-fan','CPU')));
 for(const name of ['cpu.secret','__proto__','toString',null])assert.throws(()=>validateLayout(addWidget(defaultLayout(),'metric',name)));
});
