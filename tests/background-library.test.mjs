import test from 'node:test';
import assert from 'node:assert/strict';
import {videoCatalogPath} from '../studio/ui/video-backgrounds.mjs';
let api=null;try{api=await import('../studio/ui/show-model.mjs');}catch{}
const settings={scene:'weather',accent:'mint',brightness:100,front:60,calibrationConfirmed:true,layout:{widgets:[{id:'gpu-pins',type:'pin-group',x:470,y:110,w:820,h:610}]}};
test('a video and photo queue can reorder without changing saved settings',()=>{
 assert.ok(api,'Background Library queue model is missing');
 const original=structuredClone(settings),empty=api.newShow('my-show','My show');
 let draft=api.addItem(empty,{kind:'video',source:'a'.repeat(64),duration:20});draft=api.addItem(draft,{kind:'photo',source:'b'.repeat(64),duration:8});
 const next=api.moveItem(draft,1,0);assert.equal(next.items[0].kind,'photo');assert.equal(draft.items[0].kind,'video');assert.equal(empty.items.length,0);assert.deepEqual(settings,original);
 assert.equal(api.removeItem(next,0).items.length,1);assert.throws(()=>api.addItem(draft,{kind:'photo',source:'../bad',duration:8}));
});
test('show preview preserves widget geometry and uses a separate catalog route',()=>{
 assert.ok(api,'Background Library preview model is missing');const before=structuredClone(settings);
 const preview=api.previewAppearance(settings,{preset:'orbital-earth'},'Orbital Earth');assert.equal(preview.layout,null);assert.equal(preview.backgroundPreset,'orbital-earth');assert.equal(preview.scene,'weather');assert.deepEqual(settings,before);
 assert.equal(videoCatalogPath({...settings,backgroundPreset:'orbital-earth'}),'/api/shows/preview?scene=weather&preset=orbital-earth');
 assert.equal(videoCatalogPath({...settings,backgroundProgram:'c'.repeat(64)}),'/api/shows/preview?scene=weather&program='+('c'.repeat(64)));
});
test('late library reads cannot replace a newer revision and drafts survive refresh',()=>{
 assert.ok(api,'Background Library save session is missing');
 const session=new api.LibrarySession(async()=>{});session.accept({revision:1,error:null,settings:{selected:null,shows:[api.newShow('test','First')]}});
 session.pick('test');session.edit({name:'Unsent draft'});session.accept({revision:2,error:null,settings:{selected:null,shows:[api.newShow('test','Other save')]}});
 session.accept({revision:1,error:null,settings:{selected:null,shows:[]}});assert.equal(session.record.revision,2);assert.equal(session.draft().name,'Unsent draft');
});
test('a second queued save keeps the later edit and uses the returned revision',async()=>{
 assert.ok(api,'Background Library save session is missing');const sent=[];const resolvers=[];
 const session=new api.LibrarySession(body=>{sent.push(body);return new Promise(resolve=>resolvers.push(resolve));});
 let row=api.addItem(api.newShow('test','First'),{kind:'photo',source:'a'.repeat(64),duration:8});session.accept({revision:0,error:null,settings:{selected:null,shows:[row]}});session.pick('test');
 session.edit({name:'One'});const first=session.save();await new Promise(r=>setTimeout(r,0));session.edit({name:'Two'});const second=session.save();
 resolvers[0]({revision:1,error:null,settings:sent[0].settings});await first;await new Promise(r=>setTimeout(r,0));assert.equal(sent[1].revision,1);assert.equal(sent[1].settings.shows[0].name,'Two');
 resolvers[1]({revision:2,error:null,settings:sent[1].settings});await second;assert.equal(session.draft().name,'Two');assert.equal(session.dirty(),false);
});
test('shuffle and transition controls reject invalid values before saving',()=>{
 assert.ok(api,'Background Library validation is missing');const row=api.addItem(api.newShow('test','Test'),{kind:'photo',source:'a'.repeat(64),duration:8});
 assert.equal(api.validateShow({...row,shuffle:true}).shuffle,true);assert.throws(()=>api.validateShow({...row,transitionSeconds:3}));assert.throws(()=>api.validateShow({...row,items:Array.from({length:33},()=>row.items[0])}));
});
test('failed or cancelled imports release their upload so the next file can start',async()=>{
 const events=[],file={name:'test.webm',size:1,slice:()=>new Blob(['x'])};
 assert.equal(typeof api.importMediaFiles,'function');
 const callbacks={cancelled:()=>false,start:async()=>({id:'owned-upload'}),chunk:async()=>{throw Error('Connection interrupted');},finish:async()=>{},status:async()=>({id:'owned-upload',state:'READY'}),cancel:async id=>events.push(id)};
 await assert.rejects(api.importMediaFiles([file],callbacks),/Connection interrupted/);assert.deepEqual(events,['owned-upload']);
 let cancelled=false;events.length=0;
 await api.importMediaFiles([file],{...callbacks,start:async()=>{cancelled=true;return{id:'second'};},cancelled:()=>cancelled});assert.deepEqual(events,['second']);
 let completed=0;await api.importMediaFiles([file,file],{...callbacks,chunk:async()=>{},ready:async()=>completed++});assert.equal(completed,2);
});
test('saving a show retains imported asset names and preparation metadata until the next poll',async()=>{
 const row=api.addItem(api.newShow('test','First'),{kind:'photo',source:'a'.repeat(64),duration:8});
 const session=new api.LibrarySession(async body=>({revision:1,error:null,settings:body.settings,active:null}));
 session.accept({revision:0,error:null,settings:{selected:null,shows:[row]},photos:[{sha256:'a'.repeat(64),name:'ocean.jpg'}],preparation:{state:'IDLE'}});
 session.pick('test');session.edit({name:'Saved'});await session.save();assert.equal(session.record.photos[0].name,'ocean.jpg');assert.equal(session.record.preparation.state,'IDLE');
});
test('preset preview links carry only a validated preset identifier',()=>{
 assert.equal(typeof api.presetFromSearch,'function');assert.equal(api.presetFromSearch('?preset=orbital-earth'),'orbital-earth');
 for(const search of ['?preset=../file','?preset=a&preset=b','?preset=https://example.com','?preset=','?brightness=5'])assert.equal(api.presetFromSearch(search),null);
});
test('dirty show conflicts cannot overwrite a newer writer while unrelated revisions remain safe',async()=>{
 const row=api.addItem(api.newShow('one','Original'),{kind:'photo',source:'a'.repeat(64),duration:8}),sent=[];
 const session=new api.LibrarySession(async body=>{sent.push(body);return{revision:body.revision+1,error:null,settings:body.settings};});
 session.accept({revision:1,error:null,settings:{selected:null,shows:[row]}});session.pick('one');session.edit({name:'My draft'});
 session.accept({revision:2,error:null,settings:{selected:null,shows:[{...row,name:'Other writer'}]}});
 await assert.rejects(session.flush(),/changed|conflict/i);assert.equal(sent.length,0);session.revert();await session.flush();
 session.edit({name:'New edit'});await session.save();assert.equal(sent.at(-1).settings.shows[0].name,'New edit');
});
test('flush preserves the selected show and a reverted failed save does not poison closing',async()=>{
 const a=api.addItem(api.newShow('one','A'),{kind:'photo',source:'a'.repeat(64),duration:8}),b={...structuredClone(a),id:'two',name:'B'};let fail=true;
 const session=new api.LibrarySession(async body=>{if(fail)throw Error('Offline');return{revision:body.revision+1,error:null,settings:body.settings};});session.accept({revision:0,error:null,settings:{selected:null,shows:[a,b]}});
 session.pick('one');session.edit({name:'A edited'});await assert.rejects(session.save(),/Offline/);session.revert();await session.flush();
 fail=false;session.edit({name:'A changed'});session.pick('two');await session.flush();assert.equal(session.current,'two');assert.equal(session.draft().name,'B');
});
test('an import batch retains ownership through start, refresh and mismatched status',async()=>{
 assert.equal(typeof api.ImportBatch,'function');const batch=new api.ImportBatch();assert.equal(batch.begin(),true);assert.equal(batch.begin(),false);batch.finish();assert.equal(batch.begin(),true);batch.finish();
 const cancelled=[];await assert.rejects(api.importMediaFiles([{size:1,slice:()=>new Blob(['x'])}],{start:async()=>({id:'mine'}),chunk:async()=>{},finish:async()=>{},status:async()=>({id:'other',state:'READY'}),cancel:async id=>cancelled.push(id)}),/expired|changed|another/i);assert.deepEqual(cancelled,['mine']);
});
test('a late save acknowledgement leaves a later conflicting revision recoverable',async()=>{
 const row=api.addItem(api.newShow('one','Original'),{kind:'photo',source:'a'.repeat(64),duration:8});let resolve,sent;
 const session=new api.LibrarySession(body=>{sent=body;return new Promise(r=>resolve=r);});session.accept({revision:0,error:null,settings:{selected:null,shows:[row]}});session.pick('one');session.edit({name:'My change'});
 const pending=session.save();await new Promise(setImmediate);session.accept({revision:2,error:null,settings:{selected:null,shows:[{...row,name:'Later writer'}]}});resolve({revision:1,error:null,settings:sent.settings});await pending;
 assert.equal(session.dirty(),true);await assert.rejects(session.flush(),/changed|conflict/i);session.revert();assert.equal(session.dirty(),false);assert.equal(session.draft().name,'Later writer');
});
test('a second import request cannot replace the task awaited by close',async()=>{
 const batch=new api.ImportBatch();let finish;const first=batch.run(()=>new Promise(resolve=>finish=resolve));
 const second=batch.run(()=>{throw Error('A second batch started');});assert.equal(second,first);assert.equal(batch.active,true);finish();await second;assert.equal(batch.active,false);
});

test('repair replaces matching media in one show while retaining queue order and timing',()=>{
 assert.equal(typeof api.repairMediaReference,'function');
 const original={...api.newShow('repair','Repair me'),items:[{kind:'photo',source:'a'.repeat(64),duration:4},{kind:'video',source:'a'.repeat(64),duration:9},{kind:'photo',source:'a'.repeat(64),duration:12},{kind:'preset',source:'orbital-earth',duration:10}]};
 const before=structuredClone(original),repaired=api.repairMediaReference(original,{kind:'photo',source:'a'.repeat(64)},{kind:'photo',source:'b'.repeat(64)});
 assert.deepEqual(repaired.items,[{kind:'photo',source:'b'.repeat(64),duration:4},{kind:'video',source:'a'.repeat(64),duration:9},{kind:'photo',source:'b'.repeat(64),duration:12},{kind:'preset',source:'orbital-earth',duration:10}]);
 assert.deepEqual(original,before);assert.equal(repaired.transition,'dissolve');assert.equal(repaired.name,'Repair me');
});

test('invalid, wrong-type or stale repairs cannot modify a show',()=>{
 assert.equal(typeof api.repairMediaReference,'function');
 const original=api.addItem(api.newShow('repair'),{kind:'video',source:'a'.repeat(64),duration:5}),before=structuredClone(original);
 for(const [target,replacement] of [[{kind:'video',source:'a'.repeat(64)},{kind:'photo',source:'b'.repeat(64)}],[{kind:'video',source:'c'.repeat(64)},{kind:'video',source:'b'.repeat(64)}],[{kind:'video',source:'a'.repeat(64)},{kind:'video',source:'../file'}]])assert.throws(()=>api.repairMediaReference(original,target,replacement));
 assert.deepEqual(original,before);
});

test('repair imports receive the validated clip only after conversion is ready',async()=>{
 const file={name:'replacement.webm',size:1,slice:()=>new Blob(['x'])},clip={sha256:'d'.repeat(64),name:'replacement.webm',durationSeconds:5};let ready=null;
 await api.importMediaFiles([file],{start:async()=>({id:'repair'}),chunk:async()=>{},finish:async()=>{},status:async()=>({id:'repair',state:'READY',clip}),cancel:async()=>{},ready:async value=>{ready=value;}});
 assert.deepEqual(ready,clip);
});

test('unreadable-media findings refresh repair controls even when the catalogue is unchanged',()=>{
 assert.equal(typeof api.libraryMediaKey,'function');
 const record={presets:[],videos:[{sha256:'a'.repeat(64),name:'video.webm'}],photos:[],preparation:{showId:'test',state:'PREPARING',progress:0}};
 const baseline=api.libraryMediaKey(record),progress=structuredClone(record);progress.preparation.progress=30;
 assert.equal(api.libraryMediaKey(progress),baseline);
 const failed=structuredClone(record);failed.preparation.missingMedia=[{index:0,kind:'video',source:'a'.repeat(64)}];
 assert.notEqual(api.libraryMediaKey(failed),baseline);
});
