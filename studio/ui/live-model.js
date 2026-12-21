/* Source and transport age are monotonic durations, never local wall-clock guesses. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory();else root.RyuoLive=factory();})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';
 const clone=o=>JSON.parse(JSON.stringify(o));
 const num=(v,min=0,max=1e15)=>typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max?v:null;
 const emptyPins=()=>Array.from({length:6},(_,i)=>({pin:i+1,currentA:null,voltageV:null,peakA:null}));
 const emptyGpu=()=>({name:'GPU unavailable',temperatureC:null,memoryTemperatureC:null,hotspotTemperatureC:null,powerW:null,utilizationPercent:null,fans:[{fan:1,rpm:null,percent:null},{fan:2,rpm:null,percent:null}]});
 const emptySystem=()=>({cpu:{temperatureC:null,packageTemperatureC:null,loadPercent:null,usagePercent:null,voltageV:null,powerW:null,speedMHz:null},motherboard:{temperatureC:null,chipsetTemperatureC:null},fans:[],memory:{loadPercent:null,temperatureC:null},disk:{activityPercent:null,temperatureC:null,readBytesPerSecond:null,writeBytesPerSecond:null}});
 const emptyComparison=()=>({state:'UNAVAILABLE',meanA:null,spreadA:null,maxDeviationPct:null,worstPin:null});
 function gameState(raw,transit){
  if(raw?.schemaVersion!==1||![730,570].includes(raw.appId)||typeof raw.enabled!=='boolean')return null;
  const result={schemaVersion:1,appId:raw.appId,enabled:raw.enabled,game:raw.appId===730?'Counter-Strike 2':'Dota 2',subtitle:typeof raw.subtitle==='string'?raw.subtitle.slice(0,40):'',status:['LIVE','STALE','WAITING','DISABLED','UNAVAILABLE','INACTIVE'].includes(raw.status)?raw.status:'WAITING',sourceAgeMs:num(raw.sourceAgeMs),rows:[]};
  if(result.sourceAgeMs!==null)result.sourceAgeMs+=transit;
  if(result.status==='LIVE'){
   if(result.sourceAgeMs===null||result.sourceAgeMs>3000)result.status='STALE';
   else if(!Array.isArray(raw.rows)||!raw.rows.length||raw.rows.length>6||raw.rows.some(r=>!['HEALTH','ARMOUR','MANA','LEVEL','K / D / A','AMMO','GOLD','LAST HITS'].includes(r?.label)||typeof r.value!=='string'||!(/^[0-9 /.-]{1,28}$/).test(r.value)||!['','HP','AP','MP','CLIP'].includes(r.unit)))result.status='WAITING';
   else result.rows=raw.rows.map(r=>({label:r.label,value:r.value,unit:r.unit}));
  }
  return result;
 }
 function checkedGpu(gpu){return{name:typeof gpu.name==='string'?gpu.name.slice(0,120):'GPU',temperatureC:num(gpu.temperatureC,0,150),memoryTemperatureC:num(gpu.memoryTemperatureC,0,150),hotspotTemperatureC:num(gpu.hotspotTemperatureC,0,150),powerW:num(gpu.powerW,0,3000),utilizationPercent:num(gpu.utilizationPercent,0,100),fans:[1,2].map(id=>{const f=Array.isArray(gpu.fans)?gpu.fans.find(f=>f?.fan===id):null;return{fan:id,rpm:num(f?.rpm,0,50000),percent:num(f?.percent,0,100)};})};}
 function normalize(envelope,transitMs){
  const base={gpuStatus:'UNAVAILABLE',gpuSensorStatus:'UNAVAILABLE',gpuSensorAgeMs:null,hostStatus:'UNAVAILABLE',gpuAgeMs:null,hostAgeMs:null,storageAgeMs:null,pins:emptyPins(),gpu:emptyGpu(),system:emptySystem(),imbalance:emptyComparison(),storage:[],diagnosticConfig:null,sequence:null,error:null};
  if(!envelope||envelope.studioSchemaVersion!==1||num(transitMs)===null)return base;
  const e=envelope,g=e.gpuSnapshot,bridgeAge=num(e.bridgeAgeMs);base.error=typeof e.gpuError==='string'?e.gpuError:null;base.platform=e.capabilities?.platform==='linux'?'linux':'windows';
  if(e.capabilities?.simulated===true&&e.capabilities?.simulationKind==='illustration')base.simulationKind='illustration';
  base.gameStatistics=gameState(e.gameStatistics,transitMs);
  if(!base.error&&g?.status!=='LIVE'&&typeof g?.errors?.[0]==='string')base.error=g.errors[0].slice(0,1200);
  if(g&&g.schemaVersion===1&&g.status==='LIVE'&&g.pinSourceOk===true&&num(g.sourceAgeMs)!==null&&bridgeAge!==null){
   const pins=Array.isArray(g.pins)?g.pins.slice().sort((a,b)=>(a?.pin||0)-(b?.pin||0)):[];
   if(pins.length===6&&pins.every((p,i)=>p?.pin===i+1&&num(p.currentA)!==null)){
    base.gpuStatus='LIVE';base.gpuAgeMs=g.sourceAgeMs+bridgeAge+transitMs;base.sequence=Number.isInteger(g.sequence)?g.sequence:null;
    base.pins=pins.map(p=>({pin:p.pin,currentA:p.currentA,voltageV:num(p.voltageV,0,100),peakA:num(p.peakA),historicalPeakA:num(p.historicalPeakA,0,100),historicalPeakAtMs:num(p.historicalPeakAtMs)}));
    base.gpu=checkedGpu(g.gpu||{});base.gpuSensorStatus='LIVE';base.gpuSensorAgeMs=base.gpuAgeMs;
    const comparison=g.imbalance||{},allowed=['LOW_LOAD','BALANCED','IMBALANCE','DEVIATION_PENDING','RECOVERING'];
    if(allowed.includes(comparison.state))base.imbalance={state:comparison.state,meanA:num(comparison.meanA),spreadA:num(comparison.spreadA),maxDeviationPct:comparison.state==='LOW_LOAD'?null:num(comparison.maxDeviationPct),worstPin:Number.isInteger(comparison.worstPin)&&comparison.worstPin>=1&&comparison.worstPin<=6?comparison.worstPin:null};
    const cfg=g.diagnosticConfig||{};base.diagnosticConfig={minimumMeanA:num(cfg.minimumMeanA),deviationPct:num(cfg.deviationPct),spreadA:num(cfg.spreadA),persistSeconds:num(cfg.persistSeconds)};
   }else base.gpuStatus='SOURCE_ERROR';
  }else if(g?.status==='STALE')base.gpuStatus='STALE';else if(g?.status==='SOURCE_ERROR')base.gpuStatus='SOURCE_ERROR';
  const conventional=e.gpuSensors;
  const pci=value=>typeof value==='string'&&/^(?:0000)?[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$/i.test(value)?value.slice(-12).toLowerCase():null;
  const expectedPci=base.platform==='linux'?pci(g?.gpu?.pciBusId):null;
  const usefulGpu=['temperatureC','memoryTemperatureC','hotspotTemperatureC','powerW','utilizationPercent'].some(k=>base.gpu[k]!==null)||base.gpu.fans.some(f=>f.rpm!==null||f.percent!==null);
  if(base.platform==='linux'&&!usefulGpu){base.gpu=emptyGpu();base.gpuSensorStatus='UNAVAILABLE';base.gpuSensorAgeMs=null;}
  if((base.platform==='linux'||base.gpuStatus!=='LIVE')&&conventional?.status==='LIVE'&&num(conventional.sourceAgeMs)!==null&&conventional.gpu&&typeof conventional.gpu==='object'&&!Array.isArray(conventional.gpu)&&(!expectedPci||pci(conventional.gpu.pciBusId)===expectedPci)&&(base.gpuSensorAgeMs===null||conventional.sourceAgeMs+transitMs<=base.gpuSensorAgeMs)){base.gpu=checkedGpu(conventional.gpu);base.gpuSensorStatus='LIVE';base.gpuSensorAgeMs=conventional.sourceAgeMs+transitMs;}
  const s=e.system;
  if(s?.status==='LIVE'&&num(s.sourceAgeMs)!==null){
   base.hostStatus='LIVE';base.hostAgeMs=s.sourceAgeMs+transitMs;
   for(const [group,keys]of Object.entries({cpu:['temperatureC','packageTemperatureC','loadPercent','usagePercent','voltageV','powerW','speedMHz'],motherboard:['temperatureC','chipsetTemperatureC'],memory:['loadPercent','temperatureC'],disk:['activityPercent','temperatureC','readBytesPerSecond','writeBytesPerSecond']}))for(const key of keys){base.system[group][key]=num(s[group]?.[key],0,key.endsWith('Percent')?100:key==='voltageV'?5:key.endsWith('TemperatureC')||key==='temperatureC'?150:1e15);}
   base.system.fans=Array.isArray(s.fans)?s.fans.filter(f=>typeof f?.name==='string').slice(0,64).map(f=>({name:f.name.slice(0,80),rpm:num(f.rpm,0,50000)})):[];
   const usable=Object.entries(base.system).some(([key,group])=>key==='fans'?group.some(f=>f.rpm!==null):Object.values(group).some(v=>v!==null));
   if(!usable){base.hostStatus='UNAVAILABLE';base.hostAgeMs=null;}
  }else if(s?.status==='STALE')base.hostStatus='STALE';else if(s?.status==='CLOCK_MISMATCH')base.hostStatus='CLOCK_MISMATCH';
  if(num(e.storageAgeMs)!==null){base.storageAgeMs=e.storageAgeMs+transitMs;const seen=new Set();base.storage=Array.isArray(e.storage)?e.storage.filter(d=>{if(typeof d?.id!=='string'||d.id.length>128||(!/^[A-Z]:$/.test(d.id)&&(!d.id.startsWith('/')||/[\u0000-\u001f\u007f]/.test(d.id)))||seen.has(d.id)||num(d.totalBytes,1)===null||num(d.freeBytes)===null||num(d.usedBytes)===null||d.freeBytes>d.totalBytes||d.usedBytes+d.freeBytes>d.totalBytes+1)return false;seen.add(d.id);return true;}).map(d=>({id:d.id,totalBytes:d.totalBytes,freeBytes:d.freeBytes,usedBytes:d.usedBytes})):[];}
  return base;
 }
 function present(frame,elapsedMs){
  const out=clone(frame),elapsed=num(elapsedMs);
  if(out.gameStatistics?.status==='LIVE'){
   if(elapsed===null||out.gameStatistics.sourceAgeMs===null||out.gameStatistics.sourceAgeMs+elapsed>3000){out.gameStatistics.status='STALE';out.gameStatistics.rows=[];}
   if(out.gameStatistics.sourceAgeMs!==null)out.gameStatistics.sourceAgeMs+=elapsed??0;
  }
  if(elapsed===null||out.gpuAgeMs===null||out.gpuAgeMs+elapsed>3000){if(out.gpuStatus==='LIVE')out.gpuStatus='STALE';out.pins=emptyPins();out.imbalance=emptyComparison();}
  if(elapsed===null||out.gpuSensorAgeMs===null||out.gpuSensorAgeMs+elapsed>3000){if(out.gpuSensorStatus==='LIVE')out.gpuSensorStatus='STALE';out.gpu=emptyGpu();}
  if(elapsed===null||out.hostAgeMs===null||out.hostAgeMs+elapsed>3000){if(out.hostStatus==='LIVE')out.hostStatus='STALE';out.system=emptySystem();}
  if(elapsed===null||out.storageAgeMs===null||out.storageAgeMs+elapsed>3000)out.storage=[];
  out.gpuAgeMs=out.gpuAgeMs===null?null:out.gpuAgeMs+(elapsed??0);out.hostAgeMs=out.hostAgeMs===null?null:out.hostAgeMs+(elapsed??0);
  return out;
 }
 function calibrationAfterEdit(previous,next){next={...next};if(Number.isFinite(next.front)&&Number.isFinite(next.bend))next.bend=Math.min(next.bend,24,88-next.front);return {...next,calibrationConfirmed:['front','bend','angle','pitch','fold'].some(k=>previous[k]!==next[k])?false:next.calibrationConfirmed};}
 function cameraEye(angle,pitch,fold,distance=2.63){const yaw=angle*Math.PI/180*(fold==='left'?-1:1),elevation=pitch*Math.PI/180;return[Math.sin(yaw)*Math.cos(elevation)*distance,Math.sin(elevation)*distance,-.16+Math.cos(yaw)*Math.cos(elevation)*distance];}
 function surfacePoints(frontPercent,bendPercent,fold){
  const front=frontPercent/100,bend=bendPercent/100,total=2240/1080,radius=bend*total/(Math.PI/2),length=front*total,start=-length*.57;
  const points=[{u:0,x:start,z:0,n:0},{u:front,x:start+length,z:0,n:0}];
  for(let i=1;i<=24;i++){const a=i/24*Math.PI/2;points.push({u:front+bend*i/24,x:start+length+radius*Math.sin(a),z:-radius*(1-Math.cos(a)),n:a});}
  points.push({u:1,x:start+length+radius,z:-radius-(1-front-bend)*total,n:Math.PI/2});
  return fold==='left'?points.map(p=>({...p,x:-p.x,u:1-p.u})):points;
 }
 function cameraDistance(front,bend,angle,pitch,fold,aspect){
  const yaw=angle*Math.PI/180*(fold==='left'?-1:1),elevation=pitch*Math.PI/180,sy=Math.sin(yaw),cy=Math.cos(yaw),sp=Math.sin(elevation),cp=Math.cos(elevation),tangent=Math.tan(.55/2),padding=.9;
  const right=[cy,0,-sy],up=[-sp*sy,cp,-sp*cy],back=[cp*sy,sp,cp*cy],dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
  let distance=2.63;
  for(const p of surfacePoints(front,bend,fold))for(const y of[-.5,.5]){const offset=[p.x*1.029,y*1.029,p.z+.16],z=dot(offset,back);distance=Math.max(distance,z+.2,z+Math.abs(dot(offset,right))/(tangent*aspect*padding),z+Math.abs(dot(offset,up))/(tangent*padding));}
  return distance;
 }
 const metricStatus=(status,value)=>status==='LIVE'&&num(value)===null?'UNAVAILABLE':status;
 function feedLabel(p,simulated=false){
  if(simulated)return p.simulationKind==='illustration'?'Illustrative preview':'Simulation · '+(p.gpuStatus==='LIVE'?'recorded frames':p.gpuStatus.toLowerCase().replaceAll('_',' '));
  if(p.gpuStatus==='LIVE')return 'Live '+(p.platform==='linux'?'Linux':'Windows')+' sensors';
  const pins=p.gpuStatus==='STALE'?'pins stale':p.gpuStatus==='SOURCE_ERROR'?'pin source error':'pins unavailable';
  return p.gpuSensorStatus==='LIVE'?'GPU live · '+pins:pins==='pins unavailable'?'Sensors unavailable':pins[0].toUpperCase()+pins.slice(1);
 }
 const previewView=(requested,webgl)=>requested==='folded'&&!webgl?'flat':requested;
 const preferredPump=fans=>fans.find(f=>/water\s*pump/i.test(f.name))||fans.find(f=>/pump/i.test(f.name));
 return {normalize,present,calibrationAfterEdit,metricStatus,feedLabel,previewView,cameraEye,surfacePoints,cameraDistance,preferredPump};
});
