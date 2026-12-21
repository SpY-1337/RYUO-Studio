import {pinStyle} from './pin-styles.mjs';
import {validSensor,SENSOR_CATALOG} from './sensor-catalog.mjs';
export const SCREEN=Object.freeze({width:2240,height:1080,front:1344,bendEnd:1836.8});
export const TYPES=Object.freeze({
 pin:{name:'Pin current',minW:150,minH:120,w:275,h:161},
 'pin-group':{name:'GPU connector · six pins',minW:540,minH:340,w:820,h:481},
 metric:{name:'System sensor',minW:180,minH:110,w:330,h:130},
 'system-fan':{name:'Motherboard fan',minW:230,minH:110,w:330,h:130},
 temperature:{name:'GPU temperature',minW:180,minH:130,w:300,h:265},
 power:{name:'GPU board power',minW:180,minH:110,w:280,h:130},
 fans:{name:'GPU fans',minW:190,minH:110,w:280,h:151},
 connector:{name:'Connector status',minW:350,minH:70,w:804,h:78},
 cpu:{name:'CPU package',minW:180,minH:95,w:330,h:110},
 pump:{name:'Pump channel',minW:230,minH:95,w:330,h:110},
 board:{name:'Motherboard',minW:180,minH:95,w:330,h:110},
 weather:{name:'Local weather',minW:180,minH:300,w:380,h:810},
 storage:{name:'Storage capacity',minW:180,minH:130,w:350,h:160},
 clock:{name:'Clock',minW:180,minH:110,w:350,h:150}
});
const copy=v=>structuredClone(v),finite=(v,f)=>typeof v==='number'&&Number.isFinite(v)?v:f;
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v)),round=v=>Math.round(v*1000)/1000;
const typeSpec=type=>typeof type==='string'&&Object.prototype.hasOwnProperty.call(TYPES,type)?TYPES[type]:null;
export const defaultLayout=()=>({version:1,mode:'default',widgets:[]});
export function defaultWidgets(settings={}){
 const front=2240*(settings.front??60)/100,bend=settings.bend??22,fold=settings.fold??'right',scale=front/1440,start=fold==='left'?2240-front:0;
 const flags=settings.widgets||{pins:true,gpu:true,cpu:true,board:true,side:true},result=[];
 const base=(id,type,x,y,w,h,extra={})=>({id,type,title:TYPES[type].name,x:round(x),y:round(y),w:round(w),h:round(h),textScale:100,...extra});
 if(flags.gpu)result.push(base('gpu-temperature','temperature',start+60*scale,230,300*scale,265),base('gpu-power','power',start+70*scale,510,280*scale,130),base('gpu-fans','fans',start+70*scale,661,280*scale,151));
 if(flags.pins){for(let i=0;i<6;i++)result.push(base('pin-'+(i+1),'pin',start+(466+i%3*293)*scale,287+Math.floor(i/3)*181,275*scale,161,{pin:i+1,title:'Pin '+(i+1)}));result.push(base('connector-status','connector',start+466*scale,683,862*scale,78));}
 if(flags.cpu)result.push(base('cpu-package','cpu',start+70*scale,872,350*scale,110),base('pump-channel','pump',start+480*scale,872,350*scale,110));
 if(flags.board)result.push(base('board-temperature','board',start+890*scale,872,350*scale,110));
 if(flags.side){const sideWidth=2240*(100-(settings.front??60)-bend)/100,sideStart=fold==='left'?0:2240-sideWidth,type=settings.side==='weather'?'weather':settings.side==='storage'?'storage':'clock';result.push(base('side-companion',type,sideStart,0,sideWidth,1080));}
 return result;
}
export function validateLayout(value){
 const keys=(o,expected)=>o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).sort().join('|')===[...expected].sort().join('|');
 if(!keys(value,['version','mode','widgets'])||value.version!==1||!['default','custom'].includes(value.mode)||!Array.isArray(value.widgets)||value.widgets.length>40||(value.mode==='default'&&value.widgets.length))throw new TypeError('Invalid layout');
 const ids=new Set();
 for(const w of value.widgets){
  const spec=w?typeSpec(w.type):null;
  if(!spec||!keys(w,['id','type','title','x','y','w','h','textScale',...(w.type==='pin'?['pin']:w.type==='pin-group'?['style']:w.type==='metric'?['sensor']:w.type==='system-fan'?['channel']:[])]))throw new TypeError('Invalid widget fields');
  if(w.type==='pin-group'&&!pinStyle(w.style))throw new TypeError('Invalid pin presentation');
  if(w.type==='metric'&&!validSensor(w.sensor))throw new TypeError('Invalid sensor');
  if(w.type==='system-fan'&&(typeof w.channel!=='string'||Array.from(w.channel).length<1||Array.from(w.channel).length>80||/[\u0000-\u001f\u007f]/.test(w.channel)))throw new TypeError('Invalid fan channel');
  if(typeof w.id!=='string'||w.id.length<1||w.id.length>60||/[^a-z0-9-]/.test(w.id)||ids.has(w.id))throw new TypeError('Invalid widget ID');ids.add(w.id);
  if(typeof w.title!=='string'||Array.from(w.title).length<1||Array.from(w.title).length>45||/[\u0000-\u001f\u007f]/.test(w.title))throw new TypeError('Invalid widget title');
  for(const[k,min,max]of[['x',0,2240],['y',0,1080],['w',spec.minW,2240],['h',spec.minH,1080],['textScale',70,160]])if(typeof w[k]!=='number'||!Number.isFinite(w[k])||w[k]<min||w[k]>max)throw new TypeError('Invalid widget '+k);
  if(w.x+w.w>2240.001||w.y+w.h>1080.001||(w.type==='pin'&&(!Number.isInteger(w.pin)||w.pin<1||w.pin>6)))throw new TypeError('Invalid widget bounds or pin');
 }
 return copy(value);
}
export function constrain(widget){
 const spec=typeSpec(widget.type);if(!spec)throw new TypeError('Unknown widget');
 const old=widget.legacy,minW=old?Math.max(spec.minW,...old.widgets.map(w=>old.w*TYPES[w.type].minW/w.w)):spec.minW,minH=old?Math.max(spec.minH,...old.widgets.map(w=>old.h*TYPES[w.type].minH/w.h)):spec.minH;
 const w=round(clamp(finite(widget.w,spec.w),minW,2240)),h=round(clamp(finite(widget.h,spec.h),minH,1080));
 return {...widget,x:round(clamp(finite(widget.x,0),0,2240-w)),y:round(clamp(finite(widget.y,0),0,1080-h)),w,h,textScale:clamp(finite(widget.textScale,100),70,160)};
}
export function move(widget,dx,dy,snap=0){const q=v=>snap>0?Math.round(v/snap)*snap:v;return constrain({...widget,x:q(widget.x+finite(dx,0)),y:q(widget.y+finite(dy,0))});}
export function resize(widget,dx,dy,snap=0){const spec=typeSpec(widget.type);if(!spec)throw new TypeError('Unknown widget');const q=v=>snap>0?Math.round(v/snap)*snap:v;return constrain({...widget,w:Math.min(2240-widget.x,Math.max(spec.minW,q(widget.w+finite(dx,0)))),h:Math.min(1080-widget.y,Math.max(spec.minH,q(widget.h+finite(dy,0))))});}
export function overlaps(a,b){return a.x<b.x+b.w-1&&a.x+a.w>b.x+1&&a.y<b.y+b.h-1&&a.y+a.h>b.y+1;}
export function diagnostics(widgets,settings={front:60,fold:'right'}){
 const front=2240*settings.front/100,start=settings.fold==='left'?2240-front:0,pins=widgets.filter(w=>w.type==='pin'||w.type==='pin-group'),warnings=[];
 for(let n=1;n<=6;n++)if(!pins.some(w=>w.type==='pin-group'?(w.legacy?w.legacy.widgets.some(c=>c.type==='pin'&&c.pin===n):true):w.pin===n))warnings.push({kind:'missing',id:null,text:'Pin '+n+' is not on this layout.'});
 for(const w of pins)if(w.x<start-.001||w.x+w.w>start+front+.001)warnings.push({kind:'bend',id:w.id,text:w.title+' crosses onto the bend.'});
 for(let i=0;i<widgets.length;i++)for(let j=i+1;j<widgets.length;j++){const a=widgets[i],b=widgets[j];if((pins.includes(a)||pins.includes(b))&&overlaps(a,b))warnings.push({kind:'overlap',id:pins.includes(a)?a.id:b.id,text:a.title+' overlaps '+b.title+'.'});}
 return warnings;
}
export function addWidget(layout,type,pin=1){
 const spec=typeSpec(type);if(!spec)throw new TypeError('Unknown widget');const ids=new Set(layout.widgets.map(w=>w.id));let n=1;while(ids.has(type+'-'+n))n++;
 const w=constrain({id:type+'-'+n,type,title:type==='pin'?'Pin '+pin:type==='metric'?SENSOR_CATALOG[pin]?.name||spec.name:spec.name,...(type==='pin'?{pin:clamp(Math.round(pin),1,6)}:type==='pin-group'?{style:'matrix'}:type==='metric'?{sensor:pin}:type==='system-fan'?{channel:pin}:{}),x:80,y:180,w:spec.w,h:spec.h,textScale:100});
 outer:for(let y=100;y+spec.h<=1080;y+=40)for(let x=60;x+spec.w<=2240;x+=40){const candidate={...w,x,y};if(!layout.widgets.some(other=>overlaps(candidate,other))){Object.assign(w,candidate);break outer;}}
 return {...copy(layout),mode:'custom',widgets:[...copy(layout.widgets),w]};
}
export function history(initial){let past=[],future=[],current=copy(initial);return{get value(){return copy(current);},get canUndo(){return past.length>0;},get canRedo(){return future.length>0;},push(next){if(JSON.stringify(current)===JSON.stringify(next))return;past.push(current);if(past.length>60)past.shift();current=copy(next);future=[];},undo(){if(past.length){future.push(current);current=past.pop();}return copy(current);},redo(){if(future.length){past.push(current);current=future.pop();}return copy(current);},reset(next){past=[];future=[];current=copy(next);}};}
