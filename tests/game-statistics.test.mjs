import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const live=createRequire(import.meta.url)('../studio/ui/live-model.js');
test('game telemetry ages with transit and receipt and discards stale rows',()=>{
 const envelope={studioSchemaVersion:1,gameStatistics:{schemaVersion:1,appId:730,enabled:true,game:'Counter-Strike 2',subtitle:'de_dust2',status:'LIVE',sourceAgeMs:1000,rows:[{label:'HEALTH',value:'83',unit:'HP'}]}};
 const first=live.present(live.normalize(envelope,200),1000);
 assert.equal(first.gameStatistics.status,'LIVE');assert.equal(first.gameStatistics.rows[0].value,'83');
 const later=live.present(live.normalize(envelope,200),2000);
 assert.equal(later.gameStatistics.status,'STALE');assert.deepEqual(later.gameStatistics.rows,[]);
 envelope.gameStatistics.rows[0].value='malformed <script>';assert.equal(live.normalize(envelope,0).gameStatistics.status,'WAITING');
});
test('saved maxima never replace live currents or session peaks',()=>{
 const envelope={studioSchemaVersion:1,bridgeAgeMs:0,gpuSnapshot:{schemaVersion:1,status:'LIVE',pinSourceOk:true,sourceAgeMs:0,pins:Array.from({length:6},(_,i)=>({pin:i+1,currentA:.5,voltageV:12,peakA:1,historicalPeakA:4,historicalPeakAtMs:1800000000000}))}};
 const first=live.present(live.normalize(envelope,0),0).pins[0];
 assert.equal(first.currentA,.5);assert.equal(first.peakA,1);assert.equal(first.historicalPeakA,4);
 assert.equal(live.present(live.normalize(envelope,0),3001).pins[0].currentA,null);
});
