export const SCREEN = Object.freeze({width:2240,height:1080,front:1344,bendEnd:1836.8});
export const CALIBRATION = Object.freeze({front:60,bend:22,fold:'right',angle:56,pitch:30});
export const TYPES = Object.freeze({
  pin:{name:'Pin current',unit:'A',minW:150,minH:120,w:256.667,h:161},
  temperature:{name:'GPU temperature',unit:'°C',minW:180,minH:130,w:290,h:250},
  power:{name:'GPU board power',unit:'W',minW:180,minH:110,w:280,h:130},
  fans:{name:'GPU fans',unit:'RPM',minW:190,minH:110,w:280,h:145},
  connector:{name:'Connector status',unit:'',minW:350,minH:70,w:804,h:78},
  cpu:{name:'CPU package',unit:'°C',minW:180,minH:95,w:330,h:110},
  pump:{name:'Pump channel',unit:'RPM',minW:230,minH:95,w:330,h:110},
  board:{name:'Motherboard',unit:'°C',minW:180,minH:95,w:330,h:110},
  weather:{name:'Local weather',unit:'°C',minW:280,minH:300,w:330,h:810},
  storage:{name:'Storage capacity',unit:'%',minW:260,minH:130,w:350,h:160},
  clock:{name:'Clock',unit:'',minW:240,minH:110,w:350,h:150}
});
const copy=v=>structuredClone(v);
const finite=(v,fallback)=>Number.isFinite(v)?v:fallback;
const clamp=(v,min,max)=>Math.min(max,Math.max(min,v));
const round=v=>Math.round(v*100)/100;
export function defaultLayout(){
  const base=(id,type,x,y,w,h,extra={})=>({id,type,x,y,w,h,title:TYPES[type].name,textScale:100,...extra});
  return {version:1,scene:'orbit',brightness:85,widgets:[
    base('gpu-temperature','temperature',63.47,230,300,265),
    base('gpu-power','power',65.33,520,280,130),
    base('gpu-fans','fans',65.33,671,280,151),
    ...Array.from({length:6},(_,i)=>base('pin-'+(i+1),'pin',round((466+i%3*293)*1344/1440),287+Math.floor(i/3)*181,256.67,161,{pin:i+1,title:'Pin '+(i+1)})),
    base('connector-status','connector',434.93,683,803.6,78),
    base('cpu-package','cpu',65.33,872,330,110),
    base('pump-channel','pump',448,872,330,110),
    base('board-temperature','board',830.67,872,330,110),
    base('local-weather','weather',1862,128,330,810)
  ]};
}
export function constrain(widget){
  const spec=TYPES[widget.type];if(!spec)throw new TypeError('Unknown widget');
  const w=clamp(finite(widget.w,spec.w),spec.minW,SCREEN.width),h=clamp(finite(widget.h,spec.h),spec.minH,SCREEN.height);
  return {...widget,x:round(clamp(finite(widget.x,0),0,SCREEN.width-w)),y:round(clamp(finite(widget.y,0),0,SCREEN.height-h)),w:round(w),h:round(h),textScale:clamp(finite(widget.textScale,100),70,160)};
}
export function move(widget,dx,dy,snap=0){
  const q=n=>snap>0?Math.round(n/snap)*snap:n;
  return constrain({...widget,x:q(widget.x+finite(dx,0)),y:q(widget.y+finite(dy,0))});
}
export function resize(widget,dx,dy,snap=0){
  const q=n=>snap>0?Math.round(n/snap)*snap:n;
  const spec=TYPES[widget.type];
  return constrain({...widget,w:Math.min(SCREEN.width-widget.x,Math.max(spec.minW,q(widget.w+finite(dx,0)))),h:Math.min(SCREEN.height-widget.y,Math.max(spec.minH,q(widget.h+finite(dy,0))))});
}
export function overlaps(a,b){return a.x<b.x+b.w-1&&a.x+a.w>b.x+1&&a.y<b.y+b.h-1&&a.y+a.h>b.y+1;}
export function diagnostics(widgets){
  const pins=widgets.filter(w=>w.type==='pin'),warnings=[];
  for(let pin=1;pin<=6;pin++)if(!pins.some(w=>w.pin===pin))warnings.push({kind:'missing',id:null,text:'Pin '+pin+' is not on this layout.'});
  for(const w of pins)if(w.x+w.w>SCREEN.front)warnings.push({kind:'bend',id:w.id,text:w.title+' crosses onto the bend.'});
  for(let i=0;i<pins.length;i++)for(let j=i+1;j<pins.length;j++)if(overlaps(pins[i],pins[j]))warnings.push({kind:'overlap',id:pins[i].id,text:pins[i].title+' overlaps '+pins[j].title+'.'});
  return warnings;
}
export function addWidget(layout,type,pin=1){
  const spec=TYPES[type];if(!spec)throw new TypeError('Unknown widget');
  const occupied=new Set(layout.widgets.map(w=>w.id));let n=1;while(occupied.has(type+'-'+n))n++;
  const w=constrain({id:type+'-'+n,type,title:type==='pin'?'Pin '+pin:spec.name,pin:type==='pin'?clamp(Math.round(pin),1,6):undefined,x:80,y:180,w:spec.w,h:spec.h,textScale:100});
  // Prefer a free grid position; no unrelated widget is moved automatically.
  outer:for(let y=180;y+spec.h<=SCREEN.height;y+=40)for(let x=60;x+spec.w<=SCREEN.width;x+=40){const candidate={...w,x,y};if(!layout.widgets.some(other=>overlaps(candidate,other))){Object.assign(w,candidate);break outer;}}
  return {...copy(layout),widgets:[...copy(layout.widgets),w]};
}
export function parseDraft(value){
  if(!value||value.version!==1||!['orbit','crimson','weather'].includes(value.scene)||!Number.isFinite(value.brightness)||!Array.isArray(value.widgets)||value.widgets.length>40)throw new TypeError('Unsupported draft');
  const ids=new Set();
  const widgets=value.widgets.map(w=>{
    if(!w||!TYPES[w.type]||typeof w.id!=='string'||!/^[a-z0-9-]{1,60}$/.test(w.id)||ids.has(w.id)||typeof w.title!=='string'||w.title.length>45||!['x','y','w','h','textScale'].every(k=>Number.isFinite(w[k])))throw new TypeError('Invalid widget');
    if(w.type==='pin'&&(!Number.isInteger(w.pin)||w.pin<1||w.pin>6))throw new TypeError('Invalid pin');
    ids.add(w.id);return constrain({id:w.id,type:w.type,title:w.title,x:w.x,y:w.y,w:w.w,h:w.h,textScale:w.textScale,...(w.type==='pin'?{pin:w.pin}:{})});
  });
  return {version:1,scene:value.scene,brightness:clamp(value.brightness,5,100),widgets};
}
export function history(initial){
  let past=[],future=[],current=copy(initial);
  return {get value(){return copy(current);},get canUndo(){return past.length>0;},get canRedo(){return future.length>0;},push(next){if(JSON.stringify(current)===JSON.stringify(next))return;past.push(current);if(past.length>60)past.shift();current=copy(next);future=[];},undo(){if(past.length){future.push(current);current=past.pop();}return copy(current);},redo(){if(future.length){past.push(current);current=future.pop();}return copy(current);}};
}
