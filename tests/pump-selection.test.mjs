import test from 'node:test';
import assert from 'node:assert/strict';
import live from '../studio/ui/live-model.js';

test('the confirmed Water Pump channel wins over an unused AIO channel',()=>{
 const aio={name:'AIO Pump',rpm:0},water={name:'Water Pump+ 1',rpm:3146};
 assert.equal(live.preferredPump([aio,water]),water);
 water.rpm=0;aio.rpm=3100;assert.equal(live.preferredPump([aio,water]),water);
});
test('generic Linux pump labels remain usable without inventing a channel',()=>{
 const pump={name:'Cooler pump',rpm:2900};assert.equal(live.preferredPump([{name:'CPU fan',rpm:1000},pump]),pump);
 assert.equal(live.preferredPump([{name:'CPU fan',rpm:1000}]),undefined);
});
