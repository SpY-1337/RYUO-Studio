import test from 'node:test';
import assert from 'node:assert/strict';
let actions;
try{({firmwareActions:actions}=await import('../studio/ui/firmware-controls.mjs'));}catch{}
test('firmware controls remain disabled without a selected compatible device',()=>{
 assert.equal(typeof actions,'function','The guided installer UI is not implemented');
 const result=actions({enabled:false,state:'IDLE'},'');
 for(const key of ['check','prepare','recovery','install','cancel'])assert.equal(result[key],false,key);
});
test('installation needs a current recovery receipt and exact typed target',()=>{
 assert.equal(typeof actions,'function');
 const state={enabled:true,busy:false,state:'READY',canInstall:true,serial:'COOLER-123',id:'receipt'};
 assert.equal(actions(state,'').install,false);assert.equal(actions(state,'ANOTHER').install,false);
 assert.equal(actions(state,'COOLER-123').install,true);
 assert.equal(actions({...state,canInstall:false},'COOLER-123').install,false);
 assert.equal(actions({...state,busy:true},'COOLER-123').install,false);
 assert.equal(actions({...state,state:'PREPARED',canInstall:false},'').recovery,true);
});
test('write and readback phases cannot be cancelled or reconfigured',()=>{
 assert.equal(typeof actions,'function');
 const busy={enabled:true,busy:true,state:'WRITING',canCancel:false};
 for(const key of ['check','prepare','recovery','install','cancel','configure'])assert.equal(actions(busy,'')[key],false,key);
 assert.equal(actions({...busy,state:'BACKING_UP',canCancel:true},'').cancel,true);
});
