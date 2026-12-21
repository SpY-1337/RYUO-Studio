import {createLegacyPainter} from '../ui/legacy-painter.mjs';
import {createWidgetPainter} from '../ui/widget-painter.mjs';

export function previewDisclosure(packet,frame){
 if(packet?.capabilities?.simulated===true)return {label:'SIMULATED READINGS',banner:'SIMULATION / RECORDED SENSOR FRAMES'};
 return {label:frame.gpuStatus==='LIVE'?'6 PINS LIVE':frame.gpuStatus==='STALE'?'PINS STALE':'SENSORS UNAVAILABLE',banner:null};
}
export function createReviewPainter(ctx,background){
 const legacy=createLegacyPainter(ctx,background),widgets=createWidgetPainter(ctx);
 const text=(s,x,y,size=18,color='#a4baad')=>{ctx.fillStyle=color;ctx.font=`500 ${size}px "Segoe UI",Ubuntu,sans-serif`;ctx.fillText(s,x,y);};
 return {draw(settings,frame,weather,time,packet=null){
  if(settings.layout?.mode==='custom'){
   legacy.customBackground(settings,time);
   const front=2240*settings.front/100,start=settings.fold==='left'?2240-front:0,accent={mint:'#7de9cb',blue:'#91baff',amber:'#ffc488'}[settings.accent];
   text('RYUO',start+63,81,24,accent);text('Custom layout',start+190,80);text('Your system, at a glance',start+64,177,20);
   text(frame.gpuStatus==='LIVE'?'GPU live':'GPU unavailable',start+front-210,64,15,accent);
   if(settings.scene==='weather'&&settings.weather.effects&&!settings.layout.widgets.some(w=>w.type==='weather'))RyuoAtmosphere.draw(ctx,{x:settings.fold==='left'?0:front,y:0,width:2240-front,height:1080},weather,time,settings.motion);
   for(const widget of settings.layout.widgets)widgets.draw(widget,settings,frame,weather,widget.type==='weather'&&!settings.weather.effects?0:time);
  }else legacy.draw(settings,frame,weather,time,settings.weather.effects?time:0);
  const disclosure=previewDisclosure(packet,frame);
  if(disclosure.banner){ctx.fillStyle='#33270ef0';ctx.fillRect(30,1030,2180,40);text(disclosure.banner,45,1057,19,'#f0d491');}
 }};
}
