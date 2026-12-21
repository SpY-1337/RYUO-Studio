// Original production texture retained for canonical default layouts.
import {drawValveScene} from './valve-scenes.mjs';
import {drawStreamedBackground} from './video-backgrounds.mjs';
import {paintGameStatistics} from './game-statistics.mjs';
export function createLegacyPainter(ctx,paintBackground=null){
 let state,presentation,weatherValue,weatherTime=0;
 const colors={mint:'#7de9cb',blue:'#91baff',amber:'#ffc488'};
 const fmt=(v,n=0)=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(n):'—';
 const weatherPresentation=()=>weatherValue,weatherMotionTime=()=>weatherTime;
 function weatherClock(options){try{return new Intl.DateTimeFormat('en-GB',{...options,timeZone:state.weather.location?.timezone||'UTC'}).format(new Date());}catch{return '—';}}
const W=2240,H=1080;
function rr(x,y,w,h,r=14){ctx.beginPath();ctx.roundRect(x,y,w,h,r);}
function fillRect(x,y,w,h,color,r=0){ctx.fillStyle=color;if(r){rr(x,y,w,h,r);ctx.fill();}else ctx.fillRect(x,y,w,h);}
function line(x1,y1,x2,y2,color,width=1){ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
function text(s,x,y,size=24,color='#cbded7',weight=400,spacing=0){ctx.font=`${weight} ${size}px "Segoe UI",Arial,sans-serif`;ctx.fillStyle=color;ctx.textBaseline='alphabetic';ctx.letterSpacing=spacing+'px';ctx.fillText(s,x,y);ctx.letterSpacing='0px';}
function clipText(s,x,y,maxWidth,size=24,color='#cbded7',weight=400){let out=s;ctx.font=`${weight} ${size}px "Segoe UI",Arial,sans-serif`;while(ctx.measureText(out).width>maxWidth&&out.length>1)out=out.slice(0,-2)+'…';text(out,x,y,size,color,weight);}
function background(t){
  if(paintBackground?.(ctx,state,t))return;
  if(drawStreamedBackground(ctx,state))return;
  if(drawValveScene(ctx,state,t))return;
  const scene=state.scene.startsWith('valve-')?'orbit':state.scene,front=W*state.front/100,cx=state.fold==='left'?W-front*.35:front*.83,cy=485;
 fillRect(0,0,W,H,(scene==='rain'||scene==='weather')?'#0d1926':scene==='race'?'#160f0d':'#061414');
 const g=ctx.createRadialGradient(cx,cy,20,cx,cy,1050);g.addColorStop(0,(scene==='rain'||scene==='weather')?'#345674':scene==='race'?'#784126':'#245b48');g.addColorStop(.4,(scene==='rain'||scene==='weather')?'#152d43':scene==='race'?'#352018':'#10332c');g.addColorStop(1,'#040d12');ctx.fillStyle=g;ctx.fillRect(0,0,W,H);
 if(scene==='crimson'){
  fillRect(0,0,W,H,'#12080f');for(let j=0;j<7;j++){ctx.save();ctx.translate(cx+300,550);ctx.rotate(-.5+Math.sin(t*.15+j)*.1);ctx.beginPath();ctx.ellipse(0,Math.sin(t*.2+j)*60,500+j*90,110+j*22,0,0,Math.PI*2);ctx.strokeStyle=j%2?'#ed235640':'#ff8aa740';ctx.lineWidth=j%2?20:4;ctx.stroke();ctx.restore();}
 }else if(scene==='orbit'){
  const center=[cx,cy];ctx.save();ctx.globalAlpha=.85;
  for(let j=0;j<4;j++){ctx.beginPath();for(let i=0;i<=180;i++){const a=i/180*Math.PI*2,rot=t*.13+j*.87,px=Math.cos(a)*(380+j*30),py=Math.sin(a)*(380+j*30),xx=px*Math.cos(rot)+py*Math.sin(rot)*.3,yy=py*.56,z=px*Math.sin(rot)-py*Math.cos(rot)*.3,scale=800/(800+z);const x=center[0]+xx*scale,y=center[1]+yy*scale;if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);}ctx.strokeStyle=j%2?'#6cd6ac30':'#9becc46a';ctx.lineWidth=j===0?3:1.3;ctx.shadowBlur=j===0?13:0;ctx.shadowColor='#95ffd0';ctx.stroke();}
  ctx.shadowBlur=0;const orb=ctx.createRadialGradient(cx-70,cy-85,20,cx,cy,200);orb.addColorStop(0,'#b7e5bd');orb.addColorStop(.14,'#457d5c');orb.addColorStop(.5,'#123a30');orb.addColorStop(.86,'#051b20');orb.addColorStop(1,'#9cdab153');ctx.fillStyle=orb;ctx.beginPath();ctx.arc(cx,cy,194,0,Math.PI*2);ctx.fill();ctx.restore();
 }else if(scene==='weather'){
 }else if(scene==='rain'){
  ctx.save();ctx.globalAlpha=.5;for(let i=0;i<100;i++){const x=(i*173.31+t*34)%W,y=(i*93.7+t*(85+i%7*13))%H;line(x,y,x-11,y+70,'#b8d8f4',i%3===0?1.5:.7);}ctx.restore();
  for(let i=0;i<7;i++){const g=ctx.createRadialGradient(cx-400+i*140,250+Math.sin(i)*30,10,cx-400+i*140,250,260);g.addColorStop(0,'#b9d7f326');g.addColorStop(1,'#b9d7f300');ctx.fillStyle=g;ctx.fillRect(0,0,W,H);}
 }else{
  const vanishX=cx,vanishY=430;for(let i=-9;i<=9;i++)line(vanishX+i*18,vanishY,vanishX+i*340,H,i%3===0?'#efa97566':'#aa7a4538',i%3===0?3:1);
  for(let i=0;i<13;i++){const f=((i/13+t*.09)%1)**2,y=vanishY+f*(H-vanishY);line(0,y,W,y,'#e5ac6a3b',1+f*2);}for(let i=0;i<5;i++){const d=(i*190+t*65)%900;ctx.strokeStyle=`rgba(230,167,108,${.28*(1-d/900)})`;ctx.lineWidth=2;ctx.strokeRect(cx-130-d,430-80-d*.4,260+d*2,160+d*.8);}
 }
 if(scene!=='race'){
  const horizon=800;line(0,horizon,W,horizon,'#a7dcc033',1);for(let i=-10;i<=10;i++)line(cx+i*35,horizon,cx+i*280,H,'#a0e5d316');for(let i=0;i<10;i++){const y=horizon+(((i/10+t*.018)%1)**2)*(H-horizon);line(0,y,W,y,'#a0e5d318');}
 }
 for(let i=0;i<65;i++){const x=(i*311.3)%W,y=(i*137.7)%H,alpha=.07+.13*(Math.sin(t*.5+i)+1)/2;fillRect(x,y,1.5,1.5,`rgba(210,237,227,${alpha})`);}
 const vignette=ctx.createLinearGradient(0,0,0,H);vignette.addColorStop(0,'#00000022');vignette.addColorStop(.45,'#00000000');vignette.addColorStop(1,'#00000088');ctx.fillStyle=vignette;ctx.fillRect(0,0,W,H);
}
function metric(x,y,label,value,unit,width=220){text(label,x,y,22,'#9bafa7',450,1.2);text(value,x,y+65,58,'#edf7f0',500);ctx.font='500 58px "Segoe UI",Arial';const len=ctx.measureText(value).width;text(unit,x+len+8,y+62,22,'#a8c6b8',400);line(x,y+87,x+width,y+87,'#8fbcaa32',1);}

/* Readouts consume validated presentations only; no demonstration sensor values. */
function drawFront(t){
 const frontWidth=W*state.front/100,frontStart=state.fold==='left'?W-frontWidth:0;
 ctx.save();ctx.beginPath();ctx.rect(frontStart,0,frontWidth,H);ctx.clip();ctx.translate(frontStart,0);ctx.scale(frontWidth/1440,1);
 const p=presentation,accent=colors[state.accent],online=p.gpuStatus==='LIVE',comparison=p.imbalance;
 const attention=comparison.state==='IMBALANCE',pending=['DEVIATION_PENDING','RECOVERING'].includes(comparison.state),col=attention?'#ffae98':pending?'#f5cb8b':online?accent:'#8b9f9a';
 const overlay=ctx.createLinearGradient(0,0,1440,0);overlay.addColorStop(0,`rgba(3,13,14,${state.contrast/100*.9})`);overlay.addColorStop(.65,`rgba(3,13,14,${state.contrast/100*.55})`);overlay.addColorStop(1,'rgba(3,13,14,.06)');ctx.fillStyle=overlay;ctx.fillRect(0,0,1440,H);
 text('RYUO',68,81,24,accent,650,4);text(state.scene==='race'?'02 / GPU FOCUS':(state.scene==='rain'||state.scene==='weather')?'03 / QUIET SCENE':'01 / SYSTEM OVERVIEW',196,80,18,'#a2b8ae',400,2);
 fillRect(1175,53,10,10,col,5);text(online?'GPU LIVE':p.gpuStatus,1197,65,16,col,500,1);
 line(68,112,1368,112,'#8bb7a52c');text(p.gpuSensorStatus==='LIVE'?'YOUR SYSTEM, AT A GLANCE':'GPU '+p.gpuSensorStatus.replaceAll('_',' '),68,177,20,'#a7c7b8',450,1.8);
 text(p.hostStatus==='LIVE'?'CPU / BOARD LIVE':'CPU / BOARD '+p.hostStatus,1040,177,14,p.hostStatus==='LIVE'?'#76b698':'#9f9c86',450,.6);
 if(state.widgets.gpu){
  text('GPU',68,250,22,'#91b1a2',500,3);text(fmt(p.gpu.temperatureC,0),60,421,174,'#f1faf3',400);text(p.gpu.temperatureC===null?'':'°',262,328,74,accent,300);
  text('GPU TEMPERATURE',70,462,17,'#89a799',450,1.8);metric(70,530,'BOARD POWER',fmt(p.gpu.powerW),'W',260);metric(70,681,'GPU FAN 1',fmt(p.gpu.fans[0].rpm),'RPM',260);text('FAN 2   '+fmt(p.gpu.fans[1].rpm)+' RPM',70,808,18,'#82a493',450,1);
 }else{text('YOUR VIEW',70,330,56,'#a8c9b7',400);text('Only the readings you choose.',70,377,22,'#739783');}
 if(state.widgets.pins){
  const px=440,pw=914;fillRect(px,215,pw,580,`rgba(2,15,16,${.3+state.contrast/100*.4})`,18);ctx.strokeStyle='#97c6ad3a';ctx.lineWidth=1;rr(px,215,pw,580,18);ctx.stroke();
  text('GPU CONNECTOR',px+26,258,18,'#a0c4b1',550,2);text('6 × CURRENT',px+pw-191,257,15,'#6e9984',450,1.3);
  const maxA=Math.max(2,...p.pins.map(v=>(v.currentA||0)*1.2));
  for(let i=0;i<6;i++){
   const pin=p.pins[i],x=px+26+(i%3)*293,y=287+Math.floor(i/3)*181,isOutlier=attention&&pin.pin===comparison.worstPin,color=isOutlier?'#ffae98':accent;
   fillRect(x,y,275,161,isOutlier?'#6a452e2e':'#41634d1a',10);ctx.strokeStyle=isOutlier?'#d4975e70':'#8aae9b24';rr(x,y,275,161,10);ctx.stroke();
   text('PIN '+pin.pin,x+18,y+31,16,'#85a394',500,1.2);const current=fmt(pin.currentA,2);ctx.font='500 80px "Segoe UI",Arial';const currentSize=Math.min(80,80*205/Math.max(1,ctx.measureText(current).width));text(current,x+16,y+100,currentSize,pin.currentA===null?'#6f8381':'#ebf8ed',500);text(pin.currentA===null?'':'A',x+235,y+97,21,'#7ca78d',400);
   fillRect(x+18,y+113,239,3,'#769b8126',2);if(pin.currentA!==null)fillRect(x+18,y+113,Math.min(239,pin.currentA/maxA*239),3,color,2);
   text(fmt(pin.voltageV,2)+' V / session '+fmt(pin.peakA,2)+' A',x+18,y+136,12,'#709e84',450);text('Saved peak '+fmt(pin.historicalPeakA,2)+' A',x+18,y+153,12,'#709e84',450);
  }
  const labels={LOW_LOAD:'LOW LOAD',BALANCED:'BALANCED',IMBALANCE:'CURRENT IMBALANCE',DEVIATION_PENDING:'DEVIATION PENDING',RECOVERING:'RECOVERING',UNAVAILABLE:'NO LIVE PIN DATA'};
  fillRect(px+26,683,pw-52,78,attention?'#ad724526':'#73b38e11',8);text(labels[comparison.state]||'NO LIVE PIN DATA',px+45,714,17,col,600,1);
  const detail=!online?'Values cleared':comparison.state==='LOW_LOAD'?'Below comparison load · spread '+fmt(comparison.spreadA,2)+' A':'Spread '+fmt(comparison.spreadA,2)+' A / deviation '+fmt(comparison.maxDeviationPct,1)+'%';
  text(detail,px+45,741,14,'#7c9f8b');text(fmt(comparison.meanA,2)+' A avg',px+pw-225,731,22,'#bdd5c7',400);
 }
 line(68,850,1368,850,'#8bb7a52c');
 const footer=[],host=p.system,water=RyuoLive.preferredPump(host.fans);
 if(state.widgets.cpu)footer.push(['CPU PACKAGE',fmt(host.cpu.packageTemperatureC)+'°'],[water?water.name.toUpperCase():'PUMP CHANNEL',fmt(water?.rpm)+' RPM']);
 if(state.widgets.board)footer.push(['BOARD',fmt(host.motherboard.temperatureC)+'°']);
 footer.forEach(([label,value],i)=>{const x=70+i*410;clipText(label,x,898,345,24,'#bed1c8',500);ctx.font='500 55px "Cascadia Mono","DejaVu Sans Mono",monospace';ctx.fillStyle='#edf7f2';ctx.textBaseline='alphabetic';ctx.fillText(value,x,956);if(i<footer.length-1)line(x+350,888,x+350,967,'#8bb7a52c');});
 text(p.platform==='linux'?'LIVE LINUX WORKSPACE':'LIVE WINDOWS WORKSPACE',70,1030,13,'#537e69',500,1.5);text('FRONT FACE / CRITICAL READINGS',908,1030,13,'#537e69',450,1.4);
 if(state.guides){ctx.setLineDash([10,7]);ctx.strokeStyle=accent+'a0';ctx.lineWidth=2;ctx.strokeRect(35,30,1370,1020);ctx.setLineDash([]);fillRect(510,20,400,32,'#102a23');text('FRONT SAFE AREA',565,43,18,accent,500,2);}
 ctx.restore();
}
function drawSide(t){
 const f=state.front/100,b=state.bend/100,sideWidth=W*(1-f-b),sideX=state.fold==='left'?0:W*(f+b);
 if(!state.widgets.side)return;ctx.save();ctx.beginPath();ctx.rect(sideX,0,sideWidth,H);ctx.clip();ctx.translate(sideX,0);ctx.scale(sideWidth/580,1);
 if(state.side==='weather'&&paintGameStatistics(ctx,presentation.gameStatistics,1,colors[state.accent])){ctx.restore();return;}
 const p=presentation,shade=ctx.createLinearGradient(0,0,0,H);shade.addColorStop(0,'#05171730');shade.addColorStop(1,'#051717c0');ctx.fillStyle=shade;ctx.fillRect(0,0,580,H);
 if(state.side==='storage'){
  const disk=p.storage.find(d=>d.id==='C:')||p.storage[0],unit=disk&&disk.totalBytes>=2**40?'TiB':'GiB',factor=unit==='TiB'?2**40:2**30;
  text('STORAGE',55,104,20,'#a2c3b1',500,2);text(disk?disk.id+' DRIVE':'NO DRIVE DATA',52,236,43,'#d6e9df',450);text(fmt(disk?disk.freeBytes/factor:null,1),49,373,100,'#e1f4e9',350);text(unit.toUpperCase()+' FREE',59,422,21,'#9dc0ac',450,1.3);
  fillRect(57,473,460,8,'#95c5a52b',4);if(disk)fillRect(57,473,460*disk.usedBytes/disk.totalBytes,8,colors[state.accent],4);
  text('TOTAL CAPACITY',59,566,18,'#86ac97',450,1.6);text(fmt(disk?disk.totalBytes/factor:null,1)+' '+unit,55,624,47,'#dceee1',400);
  text('DISK ACTIVITY',59,711,18,'#86ac97',450,1.6);text(fmt(p.system.disk.activityPercent)+'%',55,777,58,'#dceee1',400);
  text(p.platform==='linux'?'LINUX HWMON / PROCFS':'WINDOWS / ASUS SOURCES',59,1014,12,'#5a8971',500,1.3);
 }else if(state.side==='weather'){
  const w=weatherPresentation(),time=weatherMotionTime(),valid=w.status==='LIVE',demo=w.status==='PREVIEW';
  text(demo?'EFFECT PREVIEW':'LOCAL WEATHER',55,84,18,demo?'#ebcc96':'#b6d5c5',550,2);
  clipText(w.locationName,53,149,470,43,'#edf6ef',500);
  RyuoAtmosphere.emblem(ctx,285,278,200,w,time);
  text(fmt(w.temperature,0)+w.unit,49,468,126,'#f0f8f1',400);
  clipText(w.condition,56,526,465,29,valid?'#d2e8dd':'#d5d7c7',500);
  text(valid?'Feels like '+fmt(w.feelsLike,0)+w.unit:demo?'Animation demonstration':'Open Studio to configure',58,573,24,'#b1cdbd',400);
  line(57,616,520,616,'#94bca745');
  text('HIGH / LOW',59,659,17,'#aac4b5',500,1.5);text(fmt(w.high,0)+'°  /  '+fmt(w.low,0)+'°',55,707,38,'#e0f0e7',450);
  text('WIND',59,761,17,'#aac4b5',500,1.5);text(fmt(w.wind,0)+' '+w.windUnit,55,804,32,'#dfede5',400);
  text('HUMIDITY',335,761,17,'#aac4b5',500,1.5);text(fmt(w.humidity,0)+'%',332,804,32,'#dfede5',400);
  line(57,839,520,839,'#94bca745');text(weatherClock({hour:'2-digit',minute:'2-digit'}),53,919,65,'#e5f4e9',350);
  text(weatherClock({weekday:'short',day:'2-digit',month:'short'}).toUpperCase(),58,955,20,'#b3cbbd',450,1.4);
  text(demo?'NOT CURRENT WEATHER':valid?'FORECAST · '+Math.floor(w.ageMs/60000)+' MIN OLD':w.statusLabel.toUpperCase(),59,1009,15,demo?'#e9cb93':'#b5cdbd',500,1);
  text('Weather data by Open-Meteo.com',59,1040,13,'#a3bbae',400);
 }else{text('RYUO',70,130,39,'#a7cfb0',400,8);text('STAY CURIOUS',64,1014,14,'#75a58c',500,3);}
 ctx.restore();
}


 return {customBackground(settings,time){state=settings;background(time);const front=W*state.front/100,start=state.fold==='left'?W-front:0,g=ctx.createLinearGradient(start,0,start+front,0);g.addColorStop(0,'rgba(3,13,14,'+state.contrast/100*.9+')');g.addColorStop(.65,'rgba(3,13,14,'+state.contrast/100*.55+')');g.addColorStop(1,'rgba(3,13,14,.06)');ctx.fillStyle=g;ctx.fillRect(start,0,front,H);},draw(settings,frame,weather,time,weatherClockTime){state=settings;presentation=frame;weatherValue=weather;weatherTime=weatherClockTime;background(time);if((state.scene==='weather'||state.side==='weather'&&state.widgets.side)&&state.weather.effects){const front=W*state.front/100;RyuoAtmosphere.draw(ctx,{x:state.fold==='left'?0:front,y:0,width:W-front,height:H},weatherValue,weatherTime,state.motion);}drawFront(time);drawSide(time);}};
}
