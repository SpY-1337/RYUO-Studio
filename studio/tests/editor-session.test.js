'use strict';
const{test}=require('node:test');const assert=require('node:assert/strict');
const{EditorSession,captureEditorDraft}=require('../ui/editor-session.js');
const config=()=>({accent:'mint',front:66,bend:8,angle:40,fold:'right',calibrationConfirmed:false});
const record=()=>({revision:0,settings:config()});
const clone=v=>structuredClone(v);
test('elevation edits revoke persisted physical alignment',()=>{
 const saved={...config(),pitch:5,calibrationConfirmed:true};
 const s=new EditorSession({revision:3,settings:saved},async()=>{});
 assert.equal(s.snapshot().persistedCalibration,true);
 s.edit({pitch:30});assert.equal(s.snapshot().settings.calibrationConfirmed,false);
 assert.equal(s.snapshot().persistedCalibration,false);
});
test('close before bootstrap cannot replace an existing pending recovery draft',()=>{
 assert.deepEqual(captureEditorDraft(null,null),{format:'ryuo-studio-not-ready',version:1});
 const pending={format:'ryuo-studio-draft',version:1,pending:true,revision:4,settings:{...config(),accent:'amber'}};
 assert.deepEqual(captureEditorDraft(null,pending),pending);
 const session=new EditorSession(record(),async()=>{});session.edit({accent:'blue'});
 const current=captureEditorDraft(session,null);assert.equal(current.pending,true);assert.equal(current.settings.accent,'blue');
});
test('conflict stays visible after further edits and retains the current draft',async()=>{
 const s=new EditorSession(record(),async()=>{const error=new Error('conflict');error.status=409;throw error;});
 s.edit({accent:'blue'});assert.equal(await s.flush(),false);s.edit({accent:'amber'});
 assert.equal(s.snapshot().status,'conflict');assert.equal(s.snapshot().settings.accent,'amber');assert.equal(s.captureDraft().pending,true);
});
test('failed confirmation never claims persisted alignment and can be retried',async()=>{
 let fail=true;const s=new EditorSession(record(),async r=>{if(fail)throw new Error('offline');return{revision:r.revision+1,settings:clone(r.settings)};});
 s.edit({calibrationConfirmed:true});assert.equal(s.snapshot().persistedCalibration,false);
 assert.equal(await s.flush(),false);assert.equal(s.snapshot().persistedCalibration,false);assert.equal(s.snapshot().status,'error');
 fail=false;assert.equal(await s.flush(),true);assert.equal(s.snapshot().persistedCalibration,true);
});
test('immediate close flushes the latest edit before returning a clean recovery record',async()=>{
 const s=new EditorSession(record(),async r=>({revision:r.revision+1,settings:clone(r.settings)}));
 s.edit({accent:'blue'});assert.equal(s.captureDraft().pending,true);
 const result=await s.flushForClose();assert.equal(result.ok,true);assert.equal(result.draft.pending,false);assert.equal(result.draft.settings.accent,'blue');
});
test('close waits for an in-flight write and then persists edits made during it',async()=>{
 let release,first=true;const s=new EditorSession(record(),r=>{if(first){first=false;return new Promise(resolve=>release=()=>resolve({revision:1,settings:clone(r.settings)}));}return Promise.resolve({revision:r.revision+1,settings:clone(r.settings)});});
 s.edit({accent:'blue'});const saving=s.flush();s.edit({angle:44});const closing=s.flushForClose();release();await saving;
 const result=await closing;assert.equal(result.ok,true);assert.equal(result.draft.settings.angle,44);assert.equal(result.draft.settings.accent,'blue');assert.equal(result.draft.pending,false);
});
test('failed close preserves the unsaved configuration for native recovery',async()=>{
 const s=new EditorSession(record(),async()=>{throw new Error('offline');});s.edit({accent:'amber'});
 const result=await s.flushForClose();assert.equal(result.ok,false);assert.equal(result.draft.pending,true);assert.equal(result.draft.settings.accent,'amber');assert.equal(result.draft.format,'ryuo-studio-draft');
});
