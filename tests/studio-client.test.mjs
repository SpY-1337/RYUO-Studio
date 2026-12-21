import test from 'node:test';
import assert from 'node:assert/strict';
import editor from '../studio/ui/editor-session.js';
import {StudioClient,flushStudioClose,coolerLinkLabel} from '../studio/ui/studio-client.mjs';
const settings=()=>({front:60,bend:22,fold:'right',angle:56,pitch:30,calibrationConfirmed:true,brightness:85,layout:{version:1,mode:'default',widgets:[]}});

test('closing is blocked during a firmware operation without changing the saved draft',async()=>{
 let saved=false;
 const client={firmwareBusy:true,save:async()=>{saved=true;return true;},captureDraft:()=>({pending:false})};
 const result=await flushStudioClose(client);
 assert.equal(result.firmwareBusy,true);assert.equal(result.ok,false);assert.equal(saved,false);
});

test('firmware controls use the private session without writing the layout',async()=>{
 const calls=[];const client=new StudioClient({request:async(path,options)=>{calls.push({path,options});return {state:'IDLE'};}});client.token='private';
 assert.equal(typeof client.getFirmware,'function');
 await client.getFirmware();await client.firmwareAction({action:'check'});
 assert.equal(calls[0].options.headers['X-Ryuo-Session'],'private');assert.equal(calls[1].path,'/api/firmware');assert.equal(client.session,null);
});

test('login startup uses a separate private action without editing the display draft',async()=>{
 const calls=[];const client=new StudioClient({request:async(path,options)=>{calls.push({path,options});return {enabled:true};}});client.token='private-session';
 assert.equal(typeof client.getStartup,'function','startup controls cannot read Windows registration');
 await client.getStartup();await client.setStartup(true);
 assert.deepEqual(calls,[{path:'/api/startup',options:{headers:{'X-Ryuo-Session':'private-session'}}},{path:'/api/startup',options:{method:'POST',headers:{'Content-Type':'application/json','X-Ryuo-Session':'private-session'},body:'{"enabled":true}'}}]);
 assert.equal(client.session,null);
});

test('cooler status distinguishes an owned current link from sensors and stale or missing forwarding',()=>{
 assert.equal(coolerLinkLabel(null),'cooler syncs when connected');
 assert.equal(coolerLinkLabel({status:'READY',ageMs:5},100),'cooler link ready');
 assert.equal(coolerLinkLabel({status:'READY',ageMs:6000},1000),'cooler link stale');
 assert.equal(coolerLinkLabel({status:'READY',ageMs:null}),'cooler link unavailable');
 assert.equal(coolerLinkLabel({status:'UNAVAILABLE',ageMs:20}),'cooler link unavailable');
 assert.equal(coolerLinkLabel({status:'CONNECTING',ageMs:20}),'connecting cooler');
});
test('reboot recovery is visible while its status is fresh and expires honestly',()=>{
 assert.equal(coolerLinkLabel({status:'RESTORING',ageMs:500},100),'restoring cooler');
 assert.equal(coolerLinkLabel({status:'RESTORING',ageMs:6400},200),'cooler link stale');
 assert.equal(coolerLinkLabel({status:'RESTORING',ageMs:null}),'cooler link unavailable');
});
test('native close always saves independent layout edits after a game-save failure',async()=>{
 for(const profiles of [{flush:async()=>false},{flush:async()=>{throw new Error('profile service unavailable');}}]){
  let saved=0;const client={save:async()=>{saved++;return true;},captureDraft:()=>({format:'ryuo-studio-draft',pending:false})};
  const result=await flushStudioClose(client,profiles);assert.equal(saved,1);assert.equal(result.ok,false);assert.equal(result.draft.pending,false);
 }
});
function setup(){let record={format:'ryuo-studio',version:1,revision:25,settings:settings(),sessionToken:'test-token'},writes=[];
 const request=async(path,options={})=>{if(path==='/api/bootstrap')return structuredClone(record);if(path==='/api/settings'){const data=JSON.parse(options.body);writes.push({data,headers:options.headers});if(data.revision!==record.revision){const e=new Error('Conflict');e.status=409;throw e;}record={...record,revision:record.revision+1,settings:structuredClone(data.settings)};return structuredClone(record);}throw new Error('Unexpected request');};
 const client=new StudioClient({request,makeSession:(...args)=>new editor.EditorSession(...args)});return{client,writes,get record(){return record;},conflict(){record.revision++;}};
}
test('loading never writes settings and apply uses revision and private session token',async()=>{
 const {client,writes}=setup();await client.load();assert.equal(writes.length,0);client.edit({layout:{version:1,mode:'custom',widgets:[]}});assert.equal(writes.length,0);assert.ok(client.snapshot().dirty);assert.ok(await client.save());assert.equal(writes[0].data.revision,25);assert.equal(writes[0].headers['X-Ryuo-Session'],'test-token');assert.equal(client.snapshot().settings.brightness,85);assert.equal(client.snapshot().settings.calibrationConfirmed,true);
});
test('conflicts retain custom edits for recovery rather than overwriting another writer',async()=>{
 const s=setup();await s.client.load();s.client.edit({layout:{version:1,mode:'custom',widgets:[]}});s.conflict();assert.equal(await s.client.save(),false);assert.equal(s.client.snapshot().status,'conflict');assert.equal(s.client.captureDraft().pending,true);assert.equal(s.record.settings.layout.mode,'default');
});
test('native close capture includes current layout and completion becomes a plain result',async()=>{
 const {client}=setup();await client.load();client.edit({layout:{version:1,mode:'custom',widgets:[]}});assert.equal(client.captureDraft().settings.layout.mode,'custom');assert.equal(client.beginClose(),true);assert.equal(client.closeResult(),null);await new Promise(resolve=>setImmediate(resolve));assert.equal(client.closeResult().ok,true);assert.equal(client.closeResult().draft.pending,false);
});

test('stale recovery needs explicit replacement intent and preserves the draft when declined',async()=>{
 const calls=[],draft={format:'ryuo-studio-draft',version:1,pending:true,revision:25,settings:settings()};
 const record={format:'ryuo-studio',version:1,revision:26,settings:{...settings(),brightness:72},sessionToken:'token',recoveryDraft:draft,previewOnly:true};
 const client=new StudioClient({makeSession:(...args)=>new editor.EditorSession(...args),request:async(path,options)=>{if(!options)return record;calls.push(JSON.parse(options.body));const {previewOnly,...saved}=record;return {...saved,revision:27,settings:draft.settings,recoveryDraft:null};}});
 await client.load();assert.equal(client.snapshot().recoveryConflict,true);
 await assert.rejects(()=>client.recover('restore'),/newer/i);assert.equal(calls.length,0);assert.deepEqual(client.captureDraft(),draft);assert.equal(client.snapshot().settings.brightness,72);
 await client.recover('replace');assert.deepEqual(calls,[{revision:26,action:'replace'}]);assert.equal(client.snapshot().recovery,null);assert.equal(client.snapshot().previewOnly,true);
});
