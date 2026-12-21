import test from 'node:test';
import assert from 'node:assert/strict';
import {SCREEN,TYPES,defaultLayout,constrain,move,resize,diagnostics,parseDraft,addWidget,history} from './layout-model.mjs';

test('confirmed default keeps six separately editable pins on the front',()=>{
 const d=defaultLayout(),pins=d.widgets.filter(w=>w.type==='pin');
 assert.equal(pins.length,6);assert.deepEqual(pins.map(w=>w.pin),[1,2,3,4,5,6]);
 assert.ok(Math.abs(Math.max(...pins.map(w=>w.x+w.w))-1238.54)<.02);
 assert.deepEqual(diagnostics(d.widgets),[]);assert.equal(d.brightness,85);
});
test('moving snaps in panel pixels and clamps without scaling dimensions',()=>{
 const w=defaultLayout().widgets[3],m=move(w,17,-500,10);
 assert.equal(m.x,450);assert.equal(m.y,0);assert.equal(m.w,w.w);
 assert.equal(move(w,99999,99999).x,Math.round((SCREEN.width-w.w)*100)/100);
});
test('resize honours minimums and does not slide the widget at a screen edge',()=>{
 const w=constrain({...defaultLayout().widgets[3],x:1900,y:800});
 const big=resize(w,9000,9000);assert.equal(big.x,w.x);assert.equal(big.y,w.y);
 assert.equal(big.x+big.w,SCREEN.width);assert.equal(big.y+big.h,SCREEN.height);
 const small=resize(w,-9000,-9000);assert.equal(small.w,TYPES.pin.minW);assert.equal(small.h,TYPES.pin.minH);
});
test('free placement is allowed with specific bend and overlap diagnostics',()=>{
 const d=defaultLayout();d.widgets[3]=move(d.widgets[3],1000,0);
 assert.ok(d.widgets[3].x+d.widgets[3].w>SCREEN.front);
 assert.ok(diagnostics(d.widgets).some(w=>w.kind==='bend'&&w.id==='pin-1'));
 d.widgets[3]={...d.widgets[4],id:'pin-1',pin:1,title:'Pin 1'};
 assert.ok(diagnostics(d.widgets).some(w=>w.kind==='overlap'));
 assert.ok(diagnostics(d.widgets.filter(w=>w.id!=='pin-1')).some(w=>w.kind==='missing'));
});
test('draft validation rejects malformed, duplicate and non-finite input',()=>{
 const d=defaultLayout();assert.deepEqual(parseDraft(JSON.parse(JSON.stringify(d))),d);
 assert.throws(()=>parseDraft({...d,widgets:[...d.widgets,d.widgets[0]]}));
 assert.throws(()=>parseDraft({...d,widgets:[{...d.widgets[0],x:NaN}]}));
 assert.throws(()=>parseDraft({...d,widgets:[{...d.widgets[3],pin:7}]}));
 assert.throws(()=>parseDraft({...d,version:2}));
});
test('add does not mutate existing layout, and undo/redo restores complete gestures',()=>{
 const d=defaultLayout(),before=structuredClone(d),next=addWidget(d,'storage');
 assert.deepEqual(d,before);assert.equal(next.widgets.length,d.widgets.length+1);
 const h=history(d);h.push(next);assert.ok(h.canUndo);assert.deepEqual(h.undo(),d);assert.deepEqual(h.redo(),next);
 h.undo();h.push({...d,scene:'crimson'});assert.equal(h.canRedo,false);
});
