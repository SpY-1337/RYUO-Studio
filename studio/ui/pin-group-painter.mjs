import {PIN_STYLES} from './pin-styles.mjs';
import {createGaugeMotion} from './gauge-motion.mjs';
const fmt=(v,n=2)=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(n):'—';
const WHITE='#f1f5f8',MUTED='#bcc8d2',DIM='#8394a2',PANEL='#111a24ed',LINE='#8094a333';
export function createPinGroupPainter(ctx){
 const motion=createGaugeMotion();
 let accent='#7de9cb',scale=1;
 function rect(x,y,w,h,color,r=0){ctx.fillStyle=color;ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fill();}
 function line(x,y,xx,yy,color=LINE,width=1){ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(xx,yy);ctx.lineWidth=width;ctx.strokeStyle=color;ctx.stroke();}
 function text(value,x,y,size=20,color=MUTED,bold=false,width=0,numeric=false){
  ctx.fillStyle=color;ctx.textBaseline='alphabetic';ctx.textAlign='left';
  const family=numeric?'"Cascadia Mono","DejaVu Sans Mono",monospace':'"Segoe UI","Ubuntu","Noto Sans",sans-serif';
  ctx.font=(bold?600:500)+' '+size*scale+'px '+family;
  if(width&&ctx.measureText(value).width>width)ctx.font=(bold?600:500)+' '+size*scale*width/ctx.measureText(value).width+'px '+family;
  ctx.fillText(value,x,y);
 }
 function color(p,pin){return p.imbalance.state==='IMBALANCE'&&p.imbalance.worstPin===pin?'#ffb198':p.gpuStatus==='LIVE'?accent:DIM;}
 function draw(w,settings,p,now=performance.now()){
  if(p.gpuStatus!=='LIVE')p={...p,pins:p.pins.map(pin=>({...pin,currentA:null,voltageV:null,peakA:null})),imbalance:{state:'UNAVAILABLE',meanA:null,spreadA:null,worstPin:null}};
  ctx.save();ctx.translate(w.x,w.y);ctx.beginPath();ctx.rect(0,0,w.w,w.h);ctx.clip();ctx.scale(w.w/820,w.h/481);
  scale=w.textScale/100;accent={mint:'#7de9cb',blue:'#91baff',amber:'#ffc488'}[settings.accent]||'#7de9cb';
  rect(0,0,820,481,'#081019ed',12);line(0,0,820,0,accent,3);
  text(w.title,22,36,24,WHITE,true,520);text('6 × CURRENT',635,35,17,MUTED,true,165);
  const max=Math.max(2,...p.pins.map(pin=>(pin.currentA||0)*1.2)),enabled=!settings.paused&&settings.motion!==0&&!globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  const animated=p.pins.map(pin=>motion.value(w.id+'-'+pin.pin,p.gpuStatus==='LIVE'?pin.currentA/max:null,now,enabled));
  text('0–'+fmt(max,1)+' A shared scale',620,55,12,DIM,false,180);
  const style=Object.hasOwn(PIN_STYLES,w.style)?w.style:'matrix';
  if(style==='matrix'||style==='connector'){
   if(style==='connector'){rect(12,56,796,350,'#172330',18);rect(340,48,140,14,'#8799a4',3);text('Channel schematic',24,416,12,DIM,false,400);}
   for(let i=0;i<6;i++){
    const pin=p.pins[i],x=22+(i%3)*262,y=66+Math.floor(i/3)*171,col=color(p,pin.pin);
    rect(x,y,252,158,style==='connector'?'#090f16':PANEL,style==='connector'?18:6);
    if(style==='connector'){line(x+16,y+22,x+36,y+22,col,4);}
    text('PIN '+pin.pin,x+(style==='connector'?54:16),y+28,20,MUTED,true,180);
    text(fmt(pin.currentA),x+14,y+98,62,WHITE,true,201,true);text('A',x+220,y+96,20,col,false,24);
    rect(x+16,y+108,220,4,LINE,2);if(animated[i]!==null)rect(x+16,y+108,220*Math.min(1,animated[i]),4,col,2);
    text(fmt(pin.voltageV)+' V  ·  peak '+fmt(pin.peakA)+' A',x+16,y+139,15,DIM,false,220);
   }
  }else if(style==='bars'){
   for(let i=0;i<6;i++){
    const pin=p.pins[i],y=84+i*52,col=color(p,pin.pin);text('PIN '+pin.pin,24,y,19,MUTED,true,105);
    text(fmt(pin.currentA)+' A',126,y+2,32,WHITE,true,190,true);
    rect(330,y-18,350,12,LINE,6);if(animated[i]!==null)rect(330,y-18,350*Math.min(1,animated[i]),12,col,6);
    text(fmt(pin.voltageV)+' V',700,y,17,DIM,false,100,true);
   }
  }else if(style==='dials'){
   for(let i=0;i<6;i++){
    const pin=p.pins[i],x=146+(i%3)*264,y=148+Math.floor(i/3)*177,col=color(p,pin.pin);
    ctx.lineWidth=9;ctx.strokeStyle=LINE;ctx.beginPath();ctx.arc(x,y,67,Math.PI*.8,Math.PI*2.2);ctx.stroke();
    if(animated[i]!==null){ctx.strokeStyle=col;ctx.beginPath();ctx.arc(x,y,67,Math.PI*.8,Math.PI*(.8+1.4*Math.min(1,animated[i])));ctx.stroke();}
    text('PIN '+pin.pin,x-35,y-22,18,MUTED,true,94);text(fmt(pin.currentA),x-61,y+17,37,WHITE,true,125,true);text('A',x-6,y+44,18,col);
    text(fmt(pin.voltageV)+' V',x-47,y+83,16,DIM,false,105,true);
   }
  }else if(style==='columns'){
   for(let i=0;i<6;i++){
    const pin=p.pins[i],x=25+i*131,col=color(p,pin.pin);text('PIN '+pin.pin,x+22,87,20,MUTED,true,105);
    rect(x+32,115,64,175,LINE,8);if(animated[i]!==null){const h=175*Math.min(1,animated[i]);rect(x+32,290-h,64,h,col,6);}
    text(fmt(pin.currentA),x,342,35,WHITE,true,122,true);text('A',x+53,370,18,col);text(fmt(pin.voltageV)+' V',x+4,402,16,DIM,false,123,true);
   }
  }else{
   // Decorative GPU board; labels refer to measured sensor names, not physical thermistor locations.
   rect(22,63,302,344,'#101820',6);
   for(let i=0;i<8;i++){rect(37,85+i*34,26,22,'#2b3945',2);rect(283,85+i*34,23,22,'#2b3945',2);line(64,96+i*34,104,178+i*9);line(282,96+i*34,242,178+i*9);}
   rect(86,121,174,167,'#71818e',8);rect(94,129,158,151,'#192630',5);
   text('GPU',144,160,20,MUTED,true,90);text(fmt(p.gpu.temperatureC,0)+'°',114,231,58,WHITE,true,133,true);
   text('Memory '+fmt(p.gpu.memoryTemperatureC,0)+'°C',43,316,21,MUTED,false,260);
   text('Hotspot '+fmt(p.gpu.hotspotTemperatureC,0)+'°C',43,347,21,MUTED,false,260);
   text('FAN 1  '+fmt(p.gpu.fans[0].rpm,0)+' RPM',43,376,18,MUTED,true,260);
   text('Sensor overview · schematic',39,399,15,DIM,false,274);
   for(let i=0;i<6;i++){
    const pin=p.pins[i],x=346+(i%2)*226,y=69+Math.floor(i/2)*115,col=color(p,pin.pin);
    rect(x,y,212,104,PANEL,5);text('PIN '+pin.pin,x+10,y+26,18,MUTED,true,190);
    text(fmt(pin.currentA),x+8,y+76,53,WHITE,true,174,true);text('A',x+187,y+74,19,col,false,22);
    rect(x+11,y+92,190,4,LINE,2);if(animated[i]!==null)rect(x+11,y+92,190*Math.min(1,animated[i]),4,col,2);
   }
  }
  const labels={LOW_LOAD:'Low load',BALANCED:'Balanced',IMBALANCE:'Current imbalance',DEVIATION_PENDING:'Deviation pending',RECOVERING:'Recovering',UNAVAILABLE:p.gpuStatus==='STALE'?'Pin data stale':'Pin data unavailable'};
  const state=p.imbalance.state,attention=state==='IMBALANCE',label=p.gpuStatus==='LIVE'?(labels[state]||labels.UNAVAILABLE):labels.UNAVAILABLE;
  line(22,423,798,423,LINE);text(label,24,450,21,attention?'#ffb198':accent,true,300);
  text('Spread '+fmt(p.imbalance.spreadA)+' A',338,450,18,MUTED,false,250);
  text(fmt(p.imbalance.meanA)+' A avg',619,450,19,WHITE,true,180,true);
  text('Current-sharing diagnostic · not an electrical safety limit',24,472,13,DIM,false,765);
  ctx.restore();
 }
 return {draw};
}
