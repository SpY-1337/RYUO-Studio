// Shared production widget values and painting, also used by artwork review.
import {TYPES} from './layout-model.mjs';
import {createCompanionPainter} from './companion-painter.mjs';
import {createPinGroupPainter} from './pin-group-painter.mjs';
import {expandPinGroups} from './pin-group-model.mjs';
import {sensorReading,fanReading} from './sensor-catalog.mjs';
const fmt=(value,decimals=0)=>typeof value==='number'&&Number.isFinite(value)?value.toFixed(decimals):'—';
export function widgetValue(w,p,weather){
 if(w.type==='metric')return sensorReading(w.sensor,p);
 if(w.type==='system-fan')return fanReading(w.channel,p);
 if(w.type==='pin'){const pin=p.pins[w.pin-1];return{value:fmt(pin.currentA,2),unit:'A',detail:fmt(pin.voltageV,2)+' V / session '+fmt(pin.peakA,2)+' A',saved:'Saved peak '+fmt(pin.historicalPeakA,2)+' A',status:p.gpuStatus};}
 if(w.type==='pin-group')return{value:fmt(p.imbalance.meanA,2),unit:'A avg',detail:'All six measured pin currents · spread '+fmt(p.imbalance.spreadA,2)+' A',status:p.gpuStatus};
 if(w.type==='temperature')return{value:fmt(p.gpu.temperatureC),unit:'°C',detail:'GPU temperature',status:p.gpuSensorStatus};
 if(w.type==='power')return{value:fmt(p.gpu.powerW),unit:'W',detail:'GPU board power',status:p.gpuSensorStatus};
 if(w.type==='fans')return{value:fmt(p.gpu.fans[0].rpm),unit:'RPM',detail:'Fan 2: '+fmt(p.gpu.fans[1].rpm)+' RPM',status:p.gpuSensorStatus};
 if(w.type==='cpu')return{value:fmt(p.system.cpu.packageTemperatureC),unit:'°C',detail:'CPU package sensor',status:p.hostStatus};
 if(w.type==='pump'){const f=RyuoLive.preferredPump(p.system.fans);return{value:fmt(f?.rpm),unit:'RPM',detail:f?.name||'Pump channel unavailable',status:p.hostStatus};}
 if(w.type==='board')return{value:fmt(p.system.motherboard.temperatureC),unit:'°C',detail:'Motherboard sensor',status:p.hostStatus};
 if(w.type==='connector')return{value:fmt(p.imbalance.meanA,2),unit:'A avg',detail:'Spread '+fmt(p.imbalance.spreadA,2)+' A',status:p.gpuStatus};
 if(w.type==='weather')return{value:fmt(weather.temperature),unit:weather.unit,detail:weather.condition,status:weather.status};
 if(w.type==='storage'){const d=p.storage[0];return{value:d?fmt(d.usedBytes/d.totalBytes*100):'—',unit:'%',detail:d?d.id+' · '+(d.freeBytes/1e12).toFixed(2)+' TB free':'Storage unavailable',status:d?'LIVE':'UNAVAILABLE'};}
 return{value:new Date().toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'}),unit:'',detail:'Local time',status:'LIVE'};
}
export function createWidgetPainter(ctx){
 const companionPainter=createCompanionPainter(ctx);
 const pinGroupPainter=createPinGroupPainter(ctx);
function rect(x,y,w,h,color,r=0){ctx.fillStyle=color;ctx.beginPath();if(r)ctx.roundRect(x,y,w,h,r);else ctx.rect(x,y,w,h);ctx.fill();}
function line(x1,y1,x2,y2,color,width=1){ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
function text(value,x,y,size,color='#d8e6e0',weight=500,maxWidth,numeric=false){const family=numeric?'"Cascadia Mono","DejaVu Sans Mono",monospace':'"Segoe UI","Ubuntu","Noto Sans",sans-serif';ctx.font=weight+' '+size+'px '+family;ctx.fillStyle=color;ctx.textBaseline='alphabetic';let out=String(value);if(maxWidth&&numeric&&ctx.measureText(out).width>maxWidth)ctx.font=weight+' '+size*maxWidth/ctx.measureText(out).width+'px '+family;else if(maxWidth)while(ctx.measureText(out).width>maxWidth&&out.length>1)out=out.slice(0,-2)+'…';ctx.fillText(out,x,y);}
function drawWidget(w,settings,presentation,weather,t){
 if(w.type==='pin-group'){
  if(w.legacy){for(const child of expandPinGroups([w]))drawWidget(child,settings,presentation,weather,t);}
  else pinGroupPainter.draw(w,settings,presentation);
  return;
 }
 const v=widgetValue(w,presentation,weather),accent={mint:'#7de9cb',blue:'#91baff',amber:'#ffc488'}[settings.accent];
 ctx.save();ctx.translate(w.x,w.y);ctx.beginPath();ctx.rect(0,0,w.w,w.h);ctx.clip();
 // All widget drawing uses a logical design size; resize and text scale are independent.
 const design=w.type==='weather'||w.type==='storage'&&w.h>450?{w:580,h:1080}:TYPES[w.type],sx=w.w/design.w,sy=w.h/design.h;ctx.scale(sx,sy);
 const ww=design.w,hh=design.h,scale=w.textScale/100;
 if(w.type==='pin'){
  const outlier=presentation.imbalance.state==='IMBALANCE'&&presentation.imbalance.worstPin===w.pin;
  rect(0,0,ww,hh,outlier?'#5b302dcb':'#17312ec9',8);ctx.strokeStyle=outlier?'#ffb29777':'#8baea332';ctx.lineWidth=1;ctx.strokeRect(.5,.5,ww-1,hh-1);
  text(w.title,16,30,19*scale,'#b9cec6',500,ww-30);const font=71*scale;text(v.value,15,101,font,'#f0f9f3',600,ww-45,true);text('A',ww-36,99,19*scale,'#a2c7b4',400);
  rect(17,113,ww-34,3,'#8baea326',1);const pin=presentation.pins[w.pin-1],max=Math.max(2,...presentation.pins.map(p=>(p.currentA||0)*1.2));if(pin.currentA!==null)rect(17,113,(ww-34)*pin.currentA/max,3,outlier?'#ffb39a':accent,1);
  text(v.detail,17,136,12*scale,'#88ae9d',450,ww-30);text(v.saved,17,153,12*scale,'#88ae9d',450,ww-30);
 }else if(w.type==='temperature'){
  text(w.title,8,28,21*scale,'#a4bfb2',500,ww-10);text(v.value,0,188,Math.min(154*scale,180),'#f2faf5',400,ww-65,true);text('°',ww-65,116,64*scale,accent,300);text(v.status==='LIVE'?'GPU temperature':'GPU '+v.status.toLowerCase(),8,242,15*scale,'#89a89a',400,ww-12);
 }else if(w.type==='connector'){
  const states={LOW_LOAD:'Low load',BALANCED:'Balanced',IMBALANCE:'Current imbalance',DEVIATION_PENDING:'Deviation pending',RECOVERING:'Recovering',UNAVAILABLE:'No live pin data'},attention=presentation.imbalance.state==='IMBALANCE';
  rect(0,0,ww,hh,attention?'#59302bb8':'#416b5327',5);text(states[presentation.imbalance.state]||'No live pin data',18,30,18*scale,attention?'#ffc4a7':accent,600,ww*.6);text(v.detail,18,57,13*scale,'#99b3a8',400,ww*.6);text(v.value+' A avg',ww-180,49,24*scale,'#cde3d6',400,175);
 }else if(w.type==='weather'||w.type==='storage'&&w.h>450){
  companionPainter.draw(w,settings,presentation,weather,t);
 }else if(w.type==='storage'){
  rect(0,0,ww,hh,'#17312ecc',6);text(w.title,18,30,17*scale,'#a7c7b9',500,ww-35);text(v.value+'%',18,87,46*scale,'#edf7f1',500,ww-35);rect(18,105,ww-36,4,'#8bad9e22');if(v.value!=='—')rect(18,105,(ww-36)*Number(v.value)/100,4,accent);text(v.detail,18,hh-18,14*scale,'#8bad9e',400,ww-35);
 }else{
  text(w.title,7,28,24*scale,'#bed1c8',500,ww-12);const size=(w.type==='fans'?51:55)*scale;text(v.value,7,83,size,'#edf7f2',500,ww-70,true);text(v.unit,ww-62,81,20*scale,'#b5ccbf',400,65);
  if(w.type==='fans')text(v.detail,7,128,19*scale,'#a1bfb0',450,ww-10);else if(w.type==='pump')text(v.detail,7,hh-5,18*scale,'#a1bfb0',400,ww-10);
  if(w.type==='metric'||w.type==='system-fan')text(v.status==='LIVE'?v.detail:v.status.toLowerCase().replaceAll('_',' '),7,hh-8,18*scale,'#a1bfb0',400,ww-10);
  if(['power','fans'].includes(w.type))line(7,hh-2,ww-6,hh-2,'#9dc4ab28');
 }
 ctx.restore();
}
 return {draw:drawWidget};
}
