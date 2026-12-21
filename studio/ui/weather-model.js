/* Weather freshness is independent of the three-second hardware sensor budget. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory();else root.RyuoWeather=factory();})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';
 const maxAge=45*60*1000;
 const codes={0:['sun','Clear sky'],1:['sun','Mainly clear'],2:['partly','Partly cloudy'],3:['clouds','Overcast'],45:['fog','Fog'],48:['fog','Freezing fog'],51:['rain','Light drizzle'],53:['rain','Drizzle'],55:['rain','Dense drizzle'],56:['rain','Freezing drizzle'],57:['rain','Freezing drizzle'],61:['rain','Light rain'],63:['rain','Rain'],65:['rain','Heavy rain'],66:['rain','Freezing rain'],67:['rain','Heavy freezing rain'],71:['snow','Light snow'],73:['snow','Snow'],75:['snow','Heavy snow'],77:['snow','Snow grains'],80:['rain','Rain showers'],81:['rain','Rain showers'],82:['rain','Heavy showers'],85:['snow','Snow showers'],86:['snow','Heavy snow showers'],95:['storm','Thunderstorm'],96:['storm','Thunderstorm & hail'],97:['storm','Heavy thunderstorm'],99:['storm','Thunderstorm & hail']};
 const finite=(value,min=-1e15,max=1e15)=>typeof value==='number'&&Number.isFinite(value)&&value>=min&&value<=max;
 function condition(code,day){const value=codes[code];if(!Number.isInteger(code)||!value)return null;return{effect:value[0]==='sun'&&!day?'night':value[0],label:value[0]==='sun'&&!day?'Clear night':value[1]};}
 function empty(status,place,units,label){return{status,statusLabel:label,locationName:place?.name||'Choose a location',timezone:place?.timezone||null,effect:'none',condition:label,temperature:null,feelsLike:null,high:null,low:null,humidity:null,wind:null,windUnit:units==='fahrenheit'?'mph':'km/h',unit:units==='fahrenheit'?'°F':'°C',ageMs:null,observedAtMs:null,isDay:true};}
 function present(packet,place,units,elapsedMs){
  if(packet?.schemaVersion===1&&packet.status==='OFF')return empty('OFF',place,units,'Weather hidden');
  if(!place)return empty('NOT_CONFIGURED',null,units,'Choose a location in Studio');
  if(!['celsius','fahrenheit'].includes(units)||!finite(elapsedMs,0))return empty('UNAVAILABLE',place,units,'Weather unavailable');
  const labels={OFF:'Weather hidden',NOT_CONFIGURED:'Choose a location in Studio',LOADING:'Updating weather…',UNAVAILABLE:'Weather unavailable',STALE:'Weather out of date'};
  if(!packet||packet.schemaVersion!==1)return empty('UNAVAILABLE',place,units,'Waiting for weather');
  const keys=['name','region','country','latitude','longitude','timezone'];
  if(!packet.location||keys.some(key=>packet.location[key]!==place[key]))return empty('LOADING',place,units,'Updating location…');
  if(packet.status!=='LIVE')return empty(packet.status,place,units,labels[packet.status]||'Weather unavailable');
  if(!finite(packet.ageMs,0))return empty('UNAVAILABLE',place,units,'Weather unavailable');
  const ageMs=packet.ageMs+elapsedMs;
  if(ageMs>maxAge)return empty('STALE',place,units,'Weather out of date');
  const data=packet.data,known=data&&condition(data.weatherCode,data.isDay);
  if(!data||!known||typeof data.isDay!=='boolean'||!finite(data.temperatureC,-100,80)||!finite(data.feelsLikeC,-120,100)||!finite(data.highC,-100,80)||!finite(data.lowC,-100,80)||data.lowC>data.highC||!finite(data.humidityPct,0,100)||!finite(data.windKph,0,500)||!finite(packet.observedAtMs,0))return empty('UNAVAILABLE',place,units,'Weather unavailable');
  const convert=v=>units==='fahrenheit'?v*9/5+32:v;
  return{...empty('LIVE',place,units,'Current forecast'),effect:known.effect,condition:known.label,temperature:convert(data.temperatureC),feelsLike:convert(data.feelsLikeC),high:convert(data.highC),low:convert(data.lowC),humidity:data.humidityPct,wind:units==='fahrenheit'?data.windKph/1.609344:data.windKph,ageMs,observedAtMs:packet.observedAtMs,isDay:data.isDay};
 }
 function preview(effect,place,units){
  const names={sun:'Sunlight',clouds:'Drifting clouds',rain:'Rain',snow:'Snowfall',storm:'Thunderstorm'};
  if(!names[effect])return empty('UNAVAILABLE',place,units,'Weather unavailable');
  return{...empty('PREVIEW',place,units,'Effect preview · '+names[effect]),effect,condition:names[effect]+' preview'};
 }
 function createMotionClock(){let value=0,last=null;return{tick(time,enabled){if(!finite(time,0))return value;if(last!==null&&enabled)value+=Math.max(0,time-last);last=time;return value;}};}
 return{present,condition,preview,maxAge,createMotionClock};
});
