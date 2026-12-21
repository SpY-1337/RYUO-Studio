import test from 'node:test';
import assert from 'node:assert/strict';
import {defaultWidgets,validateLayout,move,resize,diagnostics} from '../studio/ui/layout-model.mjs';
import {groupPinWidgets,expandPinGroups,restylePinGroup} from '../studio/ui/pin-group-model.mjs';
import {PIN_STYLES} from '../studio/ui/pin-styles.mjs';
import {createGaugeMotion} from '../studio/ui/gauge-motion.mjs';
import {createPinGroupPainter} from '../studio/ui/pin-group-painter.mjs';
const settings={front:60,bend:22,fold:'right',side:'weather',widgets:{pins:true,gpu:true,cpu:true,board:true,side:true}};
test('legacy six cards become one target and round trip without changing confirmed rectangles',()=>{
 const original=defaultWidgets(settings),grouped=groupPinWidgets(original),group=grouped.find(w=>w.type==='pin-group');
 assert.equal(grouped.filter(w=>w.type==='pin-group').length,1);assert.equal(grouped.filter(w=>w.type==='pin').length,0);
 assert.deepEqual(expandPinGroups(grouped),original);assert.deepEqual(diagnostics(grouped,settings),[]);
 assert.equal(group.legacy.widgets.filter(w=>w.type==='pin').length,6);
 const moved=move(group,10,20);const children=expandPinGroups([moved]);
 for(let i=0;i<children.length;i++){assert.ok(Math.abs(children[i].x-group.legacy.widgets[i].x-10)<.002);assert.ok(Math.abs(children[i].y-group.legacy.widgets[i].y-20)<.002);}
 assert.doesNotThrow(()=>validateLayout({version:1,mode:'custom',widgets:expandPinGroups([resize(group,-999,-999)])}));
});
test('all six styles keep numbered currents inside a single validated movable panel',()=>{
 const legacy=groupPinWidgets(defaultWidgets(settings)).find(w=>w.type==='pin-group');
 for(const style of Object.keys(PIN_STYLES)){
  const group=restylePinGroup(legacy,style);assert.equal(group.legacy,undefined);
  assert.doesNotThrow(()=>validateLayout({version:1,mode:'custom',widgets:[group]}));assert.deepEqual(diagnostics([group],settings),[]);
  assert.ok(diagnostics([move(group,1200,0)],settings).some(w=>w.kind==='bend'));
 }
 for(const style of ['toString','__proto__','imaginary',null])assert.throws(()=>validateLayout({version:1,mode:'custom',widgets:[restylePinGroup(legacy,style)]}));
});
test('gauge motion is bounded, retargetable and clears immediately on unavailable data',()=>{
 const g=createGaugeMotion();assert.equal(g.value('pin',.2,0),.2);assert.equal(g.value('pin',.8,100),.2);
 const middle=g.value('pin',.8,190);assert.ok(middle>.2&&middle<.8);assert.equal(g.value('pin',.8,280),.8);
 assert.equal(g.value('pin',null,290),null);assert.equal(g.value('pin',.4,300),.4);
 assert.equal(g.value('pin',.9,310,false),.9);assert.equal(g.value('pin',.1,0),.1);
});
test('a legacy group retains original stacking and independent type sizes across interleaved widgets',()=>{
 const original=defaultWidgets(settings);original.find(w=>w.pin===1).textScale=82;
 const cpu=original.splice(original.findIndex(w=>w.type==='cpu'),1)[0];original.splice(5,0,cpu);
 assert.deepEqual(expandPinGroups(groupPinWidgets(original)),original);
});
test('each style paints all six exact identities and clears numbers immediately on stale data',()=>{
 const frame={gpuStatus:'LIVE',gpuSensorStatus:'LIVE',pins:[1.21,2.32,3.43,4.54,5.65,6.76].map((v,i)=>({pin:i+1,currentA:v,voltageV:12.03,peakA:8})),gpu:{temperatureC:48,memoryTemperatureC:null,hotspotTemperatureC:null,fans:[{rpm:500}]},imbalance:{state:'IMBALANCE',worstPin:6,spreadA:5.55,meanA:3.985}};
 const original=structuredClone(frame);
 for(const style of Object.keys(PIN_STYLES)){
  const strings=[],ctx=new Proxy({measureText:s=>({width:s.length*8}),fillText:s=>strings.push(s)},{get(o,k){return k in o?o[k]:()=>{};},set(o,k,v){o[k]=v;return true;}});
  const painter=createPinGroupPainter(ctx),widget={id:style,title:'GPU connector',style,x:0,y:0,w:820,h:481,textScale:100};
  painter.draw(widget,{accent:'mint',motion:0},frame,0);
  for(const pin of frame.pins){assert.ok(strings.includes('PIN '+pin.pin));assert.ok(strings.some(s=>s.includes(pin.currentA.toFixed(2))));}
  assert.ok(strings.includes('Current imbalance'));strings.length=0;
  painter.draw(widget,{accent:'mint',motion:0},{...frame,gpuStatus:'STALE'},1);
  for(const pin of frame.pins)assert.ok(!strings.some(s=>s.includes(pin.currentA.toFixed(2))));assert.ok(strings.includes('Pin data stale'));
 }
 assert.deepEqual(frame,original);
});
