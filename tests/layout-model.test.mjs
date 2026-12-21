import test from 'node:test';
import assert from 'node:assert/strict';
import {defaultLayout,defaultWidgets,validateLayout,move,resize,diagnostics,history} from '../studio/ui/layout-model.mjs';
const settings={front:60,bend:22,fold:'right',side:'weather',widgets:{pins:true,gpu:true,cpu:true,board:true,side:true}};
test('default wire mode is canonical while effective geometry preserves the confirmed screen',()=>{
 assert.deepEqual(defaultLayout(),{version:1,mode:'default',widgets:[]});
 const ws=defaultWidgets(settings),pins=ws.filter(w=>w.type==='pin');
 assert.equal(pins.length,6);assert.ok(Math.abs(Math.max(...pins.map(w=>w.x+w.w))-1238.533)<.02);assert.deepEqual(diagnostics(ws,settings),[]);
 assert.deepEqual(validateLayout({version:1,mode:'custom',widgets:ws}).widgets,ws);
});
test('left fold and alternate valid geometry generate valid panel rectangles',()=>{
 for(const s of [{...settings,front:52,bend:24,fold:'left'},{...settings,front:76,bend:12}]){
  const ws=defaultWidgets(s);assert.doesNotThrow(()=>validateLayout({version:1,mode:'custom',widgets:ws}));assert.deepEqual(diagnostics(ws,s),[]);
 }
});
test('moving, resizing and diagnostics permit free placement but explain obscured pins',()=>{
 const ws=defaultWidgets(settings),pin=ws.find(w=>w.id==='pin-1');
 assert.equal(move(pin,17,-1000,10).y,0);const enlarged=resize(pin,9000,9000);assert.ok(enlarged.x+enlarged.w<=2240.01);
 const crossing=ws.map(w=>w.id==='pin-1'?move(w,1100,0):w);assert.ok(diagnostics(crossing,settings).some(w=>w.kind==='bend'));
 const covered=[...ws,{...pin,id:'duplicate',type:'cpu',title:'CPU',pin:undefined}];assert.ok(diagnostics(covered,settings).some(w=>w.kind==='overlap'));
});
test('schema rejects non-finite, duplicate, extra, default rectangles and wrong pin types',()=>{
 const pin=defaultWidgets(settings).find(w=>w.id==='pin-1'),custom=widget=>({version:1,mode:'custom',widgets:[widget]});
 for(const patch of [{x:NaN},{x:true},{pin:0},{pin:1.5},{w:1},{title:'bad\nlabel'},{extra:1}])assert.throws(()=>validateLayout(custom({...pin,...patch})));
 assert.throws(()=>validateLayout({...custom(pin),widgets:[pin,pin]}));assert.throws(()=>validateLayout({...custom(pin),mode:'default'}));
});

test('widget type validation accepts own supported types only',()=>{
 const pin=defaultWidgets(settings).find(w=>w.id==='pin-1');
 const {pin:ignored,...ordinary}=pin;
 for(const type of ['constructor','toString','__proto__'])assert.throws(()=>validateLayout({version:1,mode:'custom',widgets:[{...ordinary,type}]}));
});
test('history isolates layout snapshots for one complete gesture and redo is discarded by a new edit',()=>{
 const initial={...defaultLayout(),mode:'custom',widgets:defaultWidgets(settings)},h=history(initial),next=structuredClone(initial);next.widgets[0].x=200;h.push(next);assert.deepEqual(h.undo(),initial);assert.deepEqual(h.redo(),next);h.undo();h.push({...initial,widgets:[]});assert.equal(h.canRedo,false);
});
