/* Readouts consume validated presentations only; no demonstration sensor values. */
function drawFront(t){
 const frontWidth=W*state.front/100,frontStart=state.fold==='left'?W-frontWidth:0;
 ctx.save();ctx.beginPath();ctx.rect(frontStart,0,frontWidth,H);ctx.clip();ctx.translate(frontStart,0);ctx.scale(frontWidth/1440,1);
 const p=presentation,accent=colors[state.accent],online=p.gpuStatus==='LIVE',comparison=p.imbalance;
 const attention=comparison.state==='IMBALANCE',pending=['DEVIATION_PENDING','RECOVERING'].includes(comparison.state),col=attention?'#ffae98':pending?'#f5cb8b':online?accent:'#8b9f9a';
 const overlay=ctx.createLinearGradient(0,0,1440,0);overlay.addColorStop(0,`rgba(3,13,14,${state.contrast/100*.9})`);overlay.addColorStop(.65,`rgba(3,13,14,${state.contrast/100*.55})`);overlay.addColorStop(1,'rgba(3,13,14,.06)');ctx.fillStyle=overlay;ctx.fillRect(0,0,1440,H);
 text('RYUO',68,81,24,accent,650,4);text(state.scene==='race'?'02 / GPU FOCUS':state.scene==='rain'?'03 / QUIET SCENE':'01 / SYSTEM OVERVIEW',196,80,18,'#a2b8ae',400,2);
 fillRect(1175,53,10,10,col,5);text(online?'GPU LIVE':p.gpuStatus,1197,65,16,col,500,1);
 line(68,112,1368,112,'#8bb7a52c');text(online?'YOUR SYSTEM, AT A GLANCE':'GPU '+p.gpuStatus.replaceAll('_',' '),68,177,20,'#a7c7b8',450,1.8);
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
   text(fmt(pin.voltageV,2)+' V  /  peak '+fmt(pin.peakA,2)+' A',x+18,y+143,13,'#709e84',450);
  }
  const labels={LOW_LOAD:'LOW LOAD',BALANCED:'BALANCED',IMBALANCE:'CURRENT IMBALANCE',DEVIATION_PENDING:'DEVIATION PENDING',RECOVERING:'RECOVERING',UNAVAILABLE:'NO LIVE PIN DATA'};
  fillRect(px+26,683,pw-52,78,attention?'#ad724526':'#73b38e11',8);text(labels[comparison.state]||'NO LIVE PIN DATA',px+45,714,17,col,600,1);
  const detail=!online?'Values cleared':comparison.state==='LOW_LOAD'?'Below comparison load · spread '+fmt(comparison.spreadA,2)+' A':'Spread '+fmt(comparison.spreadA,2)+' A / deviation '+fmt(comparison.maxDeviationPct,1)+'%';
  text(detail,px+45,741,14,'#7c9f8b');text(fmt(comparison.meanA,2)+' A avg',px+pw-225,731,22,'#bdd5c7',400);
 }
 line(68,850,1368,850,'#8bb7a52c');
 const footer=[],host=p.system,water=host.fans.find(f=>/water\s*pump/i.test(f.name));
 if(state.widgets.cpu)footer.push(['CPU PACKAGE',fmt(host.cpu.packageTemperatureC)+'°'],[water?water.name.toUpperCase():'PUMP CHANNEL',fmt(water?.rpm)+' RPM']);
 if(state.widgets.board)footer.push(['BOARD',fmt(host.motherboard.temperatureC)+'°']);
 footer.forEach(([label,value],i)=>{const x=70+i*410;clipText(label,x,898,345,16,'#719782',500);text(value,x,946,35,'#d4eadd',450);if(i<footer.length-1)line(x+350,888,x+350,952,'#8bb7a52c');});
 text('LIVE WINDOWS WORKSPACE',70,1030,13,'#537e69',500,1.5);text('FRONT FACE / CRITICAL READINGS',908,1030,13,'#537e69',450,1.4);
 if(state.guides){ctx.setLineDash([10,7]);ctx.strokeStyle=accent+'a0';ctx.lineWidth=2;ctx.strokeRect(35,30,1370,1020);ctx.setLineDash([]);fillRect(510,20,400,32,'#102a23');text('FRONT SAFE AREA',565,43,18,accent,500,2);}
 ctx.restore();
}
function drawSide(t){
 const f=state.front/100,b=state.bend/100,sideWidth=W*(1-f-b),sideX=state.fold==='left'?0:W*(f+b);
 if(!state.widgets.side)return;ctx.save();ctx.beginPath();ctx.rect(sideX,0,sideWidth,H);ctx.clip();ctx.translate(sideX,0);ctx.scale(sideWidth/580,1);
 const p=presentation,shade=ctx.createLinearGradient(0,0,0,H);shade.addColorStop(0,'#05171730');shade.addColorStop(1,'#051717c0');ctx.fillStyle=shade;ctx.fillRect(0,0,580,H);
 if(state.side==='storage'){
  const disk=p.storage.find(d=>d.id==='C:')||p.storage[0],unit=disk&&disk.totalBytes>=2**40?'TiB':'GiB',factor=unit==='TiB'?2**40:2**30;
  text('STORAGE',55,104,20,'#a2c3b1',500,2);text(disk?disk.id+' DRIVE':'NO DRIVE DATA',52,236,43,'#d6e9df',450);text(fmt(disk?disk.freeBytes/factor:null,1),49,373,100,'#e1f4e9',350);text(unit.toUpperCase()+' FREE',59,422,21,'#9dc0ac',450,1.3);
  fillRect(57,473,460,8,'#95c5a52b',4);if(disk)fillRect(57,473,460*disk.usedBytes/disk.totalBytes,8,colors[state.accent],4);
  text('TOTAL CAPACITY',59,566,18,'#86ac97',450,1.6);text(fmt(disk?disk.totalBytes/factor:null,1)+' '+unit,55,624,47,'#dceee1',400);
  text('DISK ACTIVITY',59,711,18,'#86ac97',450,1.6);text(fmt(p.system.disk.activityPercent)+'%',55,777,58,'#dceee1',400);
  text('WINDOWS / ASUS SOURCES',59,1014,12,'#5a8971',500,1.3);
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

function drawFlat(){if(currentView()==='folded')return;const rect=flat.getBoundingClientRect(),dpr=Math.min(devicePixelRatio,1.8);flat.width=Math.round(rect.width*dpr);flat.height=Math.round(rect.height*dpr);const fw=flat.width,fh=flat.height;flatCtx.clearRect(0,0,fw,fh);const frontWidth=W*state.front/100,frontStart=state.fold==='left'?W-frontWidth:0,source=currentView()==='front'?[frontStart,0,frontWidth,H]:[0,0,W,H],scale=Math.min((fw-90)/source[2],(fh-115)/source[3]),w=source[2]*scale,h=source[3]*scale,x=(fw-w)/2,y=(fh-h)/2-10;flatCtx.fillStyle='#060e12';flatCtx.fillRect(x-5,y-5,w+10,h+10);flatCtx.drawImage(textureCanvas,...source,x,y,w,h);flatCtx.strokeStyle='#71918388';flatCtx.lineWidth=1;flatCtx.strokeRect(x-1,y-1,w+2,h+2);if(currentView()==='flat'){const f=state.front/100,b=state.bend/100;flatCtx.fillStyle='#97b1a7';flatCtx.font=`${Math.round(10*dpr)}px "Segoe UI"`;const labels=state.fold==='left'?[['SIDE',0,1-f-b],['BEND',1-f-b,b],['FRONT',1-f,f]]:[['FRONT',0,f],['BEND',f,b],['SIDE',f+b,1-f-b]];for(const[label,a,len]of labels){const lx=x+a*w;flatCtx.strokeStyle='#7ebca060';flatCtx.setLineDash([4,4]);flatCtx.beginPath();flatCtx.moveTo(lx,y);flatCtx.lineTo(lx,y+h);flatCtx.stroke();flatCtx.setLineDash([]);flatCtx.fillText(label,lx+len*w/2-flatCtx.measureText(label).width/2,y-13);}}}

let lastPaint=0;
function frame(now){
 requestAnimationFrame(frame);const delta=Math.min((now-lastTime)/1000,.1);lastTime=now;
 if(document.hidden)return;
 presentation=RyuoLive.present(latestFrame,now-receivedAt);
 if(!state.paused)animationTime+=delta*(state.motion/100)*1.5;
 if(now-lastPaint<1000/30)return;lastPaint=now;
 weatherMotionTime();background(animationTime);
 if(state.side==='weather'&&state.widgets.side&&state.weather.effects){const front=W*state.front/100;RyuoAtmosphere.draw(ctx,{x:state.fold==='left'?0:front,y:0,width:W-front,height:H},weatherPresentation(),weatherMotionTime(),state.motion);}
 drawFront(animationTime);drawSide(animationTime);renderGL();drawFlat();
 if(now-lastSourcePaint>500){lastSourcePaint=now;paintSourceStatus();}
}
sync();requestAnimationFrame(frame);
