import test from 'node:test';
import assert from 'node:assert/strict';
import {GameClient,GameActions,profileSelection,profilePreview,processAliases,sourceGameFolders,mergeProfiles} from '../studio/ui/game-profiles.mjs';
import {defaultLayout} from '../studio/ui/layout-model.mjs';
const base={scene:'orbit',accent:'mint',brightness:85,front:60,bend:22,fold:'right',calibrationConfirmed:true,layout:defaultLayout()};
const profile={id:'test',name:'Test',enabled:true,processes:['game.exe'],scene:'race',accent:'blue',layout:null};

test('game preview changes only appearance and never modifies saved defaults',()=>{
 const before=structuredClone(base),p={...profile,brightness:100,front:76};
 const preview=profilePreview(base,p);assert.equal(preview.scene,'race');assert.equal(preview.accent,'blue');assert.equal(preview.previewProfileId,'test');assert.equal(preview.brightness,85);assert.equal(preview.front,60);assert.equal(preview.calibrationConfirmed,true);assert.deepEqual(base,before);
 assert.throws(()=>profilePreview(base,{...profile,layout:{version:1,mode:'bad',widgets:[]}}));
});
test('process aliases stay exact and reject paths and wildcards',()=>{
 assert.deepEqual(processAliases('game.exe, native-game'),['game.exe','native-game']);assert.deepEqual(processAliases(''),[]);
 for(const bad of ['*.exe','C:\\Game\\game.exe','foo.exe,foo.exe','a,b,c,d,e'])assert.throws(()=>processAliases(bad));
});
test('shared engine folders stay optional and reject ambiguous or invalid identities',()=>{
 assert.deepEqual(sourceGameFolders(''),[]);
 assert.deepEqual(sourceGameFolders('valve, gearbox, bshift'),['valve','gearbox','bshift']);
 for(const bad of ['../valve','valve,valve','VALVE','a,b,c,d,e,f,g,h,i'])assert.throws(()=>sourceGameFolders(bad));
 const merged=mergeProfiles({enabled:true,profiles:[profile]},{profiles:[{...profile,sourceGames:['cstrike']}]});
 assert.deepEqual(merged.profiles[0].sourceGames,['cstrike']);assert.equal(profile.sourceGames,undefined);
});
test('import merges profiles without enabling automatic switching or deleting unrelated games',()=>{
 const existing={enabled:false,profiles:[profile,{...profile,id:'keep',name:'Keep me'}]},incoming={enabled:true,profiles:[{...profile,name:'Updated'}]};
 const merged=mergeProfiles(existing,incoming);assert.equal(merged.enabled,false);assert.equal(merged.profiles.length,2);assert.equal(merged.profiles[0].name,'Updated');assert.equal(merged.profiles[1].name,'Keep me');assert.equal(existing.profiles[0].name,'Test');
});
test('profile changes publish only after successful save and report conflicts without overwriting',async()=>{
 const record={format:'ryuo-game-profiles',version:1,revision:2,settings:{enabled:false,profiles:[profile]}};
 let reject=false;
 const client={post:async(path,body)=>{if(reject)throw Object.assign(new Error('changed elsewhere'),{status:409});return{...record,revision:3,settings:body.settings};}};
 const games=new GameClient({client,request:async()=>structuredClone(record)});await games.load();
 assert.equal(await games.save({enabled:true,profiles:[profile]}),true);assert.equal(games.record.revision,3);
 reject=true;const original=structuredClone(games.record);assert.equal(await games.save({enabled:false,profiles:[]}),false);assert.deepEqual(games.record,original);assert.match(games.error,/changed elsewhere/);
});
test('native close flush waits for an in-flight profile save',async()=>{
 let finish;const record={format:'ryuo-game-profiles',version:1,revision:0,settings:{enabled:false,profiles:[]}};
 const client={post:()=>new Promise(resolve=>finish=resolve)},games=new GameClient({client,request:async()=>record});await games.load();
 const save=games.save({enabled:true,profiles:[profile]});let closed=false;const flush=games.flush().then(ok=>{closed=ok;});await Promise.resolve();assert.equal(closed,false);
 finish({...record,revision:1,settings:{enabled:true,profiles:[profile]}});await save;await flush;assert.equal(closed,true);
});
test('successful reload resolves a previous profile-save failure for native close',async()=>{
 const record={format:'ryuo-game-profiles',version:1,revision:0,settings:{enabled:false,profiles:[]}};
 const games=new GameClient({client:{post:async()=>{throw new Error('temporary service failure');}},request:async()=>structuredClone(record)});
 await games.load();assert.equal(await games.save({enabled:true,profiles:[profile]}),false);assert.equal(await games.flush(),false);
 await games.load();assert.equal(games.error,null);assert.equal(await games.flush(),true);
});
test('adding a second profile retains its selection through the pending save',async()=>{
 const first={...profile,id:'first'},second={...profile,id:'second'},record={format:'ryuo-game-profiles',version:1,revision:0,settings:{enabled:false,profiles:[first]}};
 let selected='first';const games=new GameClient({client:{post:async(path,body)=>({...record,revision:1,settings:body.settings})},request:async()=>structuredClone(record),onChange:()=>{selected=profileSelection(games.record?.settings.profiles||[],selected,games.busy);}});
 await games.load();selected='second';const saved=games.save({enabled:false,profiles:[first,second]});assert.equal(selected,'second');await saved;assert.equal(selected,'second');
 assert.equal(profileSelection([first],'missing',false),'first');
});
test('quick profile actions wait for the preceding save and close waits for the queue',async()=>{
 let finish;const record={format:'ryuo-game-profiles',version:1,revision:0,settings:{enabled:false,profiles:[profile]}};
 const revisions=[];const games=new GameClient({client:{post:async(path,body)=>{revisions.push(body.revision);if(body.revision===0)await new Promise(resolve=>finish=resolve);return{...record,revision:body.revision+1,settings:body.settings};}},request:async()=>structuredClone(record)});await games.load();
 const actions=new GameActions(games),order=[];
 const first=actions.enqueue(async()=>{order.push('first');return games.save({enabled:true,profiles:[profile]});});
 const second=actions.enqueue(async()=>{order.push('second');assert.equal(games.record.revision,1);return games.save({enabled:false,profiles:[profile]});});
 await new Promise(resolve=>setTimeout(resolve,0));assert.deepEqual(order,['first']);let closed=false;const closing=actions.flush().then(ok=>closed=ok);assert.equal(closed,false);
 finish();await first;await second;await closing;assert.deepEqual(order,['first','second']);assert.deepEqual(revisions,[0,1]);assert.equal(closed,true);assert.equal(games.record.settings.enabled,false);
});
