// Companion content shares the existing weather/storage design at any widget size.
import {paintGameStatistics} from './game-statistics.mjs';
export function createCompanionPainter(ctx){
 const H=1080;
 let state,presentation,weatherValue,time=0,fontScale=1,title='';
 const colors={mint:'#7de9cb',blue:'#91baff',amber:'#ffc488'},fmt=(v,n=0)=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(n):'—';
 const weatherPresentation=()=>weatherValue,weatherMotionTime=()=>time;
 function weatherClock(options){try{return new Intl.DateTimeFormat('en-GB',{...options,timeZone:state.weather.location?.timezone||'UTC'}).format(new Date());}catch{return '—';}}
 function text(s,x,y,size=24,color='#cbded7',weight=400,spacing=0){if(s==='LOCAL WEATHER'||s==='STORAGE')s=title;ctx.font=weight+' '+(size*fontScale)+'px "Segoe UI","Ubuntu",sans-serif';ctx.fillStyle=color;ctx.textBaseline='alphabetic';ctx.letterSpacing=spacing+'px';ctx.fillText(s,x,y);ctx.letterSpacing='0px';}
 function clipText(s,x,y,width,size=24,color='#cbded7',weight=400){let out=s;ctx.font=weight+' '+(size*fontScale)+'px "Segoe UI","Ubuntu",sans-serif';while(ctx.measureText(out).width>width&&out.length>1)out=out.slice(0,-2)+'…';text(out,x,y,size,color,weight);}
 function fillRect(x,y,w,h,color,r=0){ctx.fillStyle=color;ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fill();}
 function line(x,y,xx,yy,color,width=1){ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(xx,yy);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
 function content(){
 const p=presentation,shade=ctx.createLinearGradient(0,0,0,H);shade.addColorStop(0,'#05171730');shade.addColorStop(1,'#051717c0');ctx.fillStyle=shade;ctx.fillRect(0,0,580,H);
 if(state.side==='storage'){
  const disk=p.storage.find(d=>d.id==='C:')||p.storage[0],unit=disk&&disk.totalBytes>=2**40?'TiB':'GiB',factor=unit==='TiB'?2**40:2**30;
  text('STORAGE',55,104,20,'#a2c3b1',500,2);text(disk?disk.id+' DRIVE':'NO DRIVE DATA',52,236,43,'#d6e9df',450);text(fmt(disk?disk.freeBytes/factor:null,1),49,373,100,'#e1f4e9',350);text(unit.toUpperCase()+' FREE',59,422,21,'#9dc0ac',450,1.3);
  fillRect(57,473,460,8,'#95c5a52b',4);if(disk)fillRect(57,473,460*disk.usedBytes/disk.totalBytes,8,colors[state.accent],4);
  text('TOTAL CAPACITY',59,566,18,'#86ac97',450,1.6);text(fmt(disk?disk.totalBytes/factor:null,1)+' '+unit,55,624,47,'#dceee1',400);
  text('DISK ACTIVITY',59,711,18,'#86ac97',450,1.6);text(fmt(p.system.disk.activityPercent)+'%',55,777,58,'#dceee1',400);
  text(p.platform==='linux'?'LINUX / HWMON SOURCES':'WINDOWS / ASUS SOURCES',59,1014,12,'#5a8971',500,1.3);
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

 }
 return {draw(widget,settings,frame,weather,seconds){if(widget.type==='weather'&&paintGameStatistics(ctx,frame.gameStatistics,widget.textScale/100,colors[settings.accent]))return;state={...settings,side:widget.type};presentation=frame;weatherValue=weather;time=settings.weather.effects?seconds:0;fontScale=widget.textScale/100;title=widget.title;if(widget.type==='weather'&&settings.weather.effects)RyuoAtmosphere.draw(ctx,{x:0,y:0,width:580,height:1080},weatherValue,time,settings.motion);content();}};
}
