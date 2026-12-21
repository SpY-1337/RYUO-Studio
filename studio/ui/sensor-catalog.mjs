// Only explicit, validated presentation fields. No arbitrary object paths or sensor guesses.
export const SENSOR_CATALOG=Object.freeze({
 'cpu-temperature':{name:'CPU temperature',group:'cpu',key:'temperatureC',unit:'°C',source:'host'},
 'cpu-load':{name:'CPU load',group:'cpu',key:'loadPercent',unit:'%',source:'host'},
 'cpu-usage':{name:'CPU usage · ASUS',group:'cpu',key:'usagePercent',unit:'%',source:'host'},
 'cpu-power':{name:'CPU power',group:'cpu',key:'powerW',unit:'W',source:'host'},
 'cpu-frequency':{name:'CPU average frequency',group:'cpu',key:'speedMHz',unit:'MHz',source:'host'},
 'cpu-voltage':{name:'CPU voltage · ASUS',group:'cpu',key:'voltageV',unit:'V',decimals:3,source:'host'},
 chipset:{name:'Chipset temperature',group:'motherboard',key:'chipsetTemperatureC',unit:'°C',source:'host'},
 'memory-load':{name:'Memory usage',group:'memory',key:'loadPercent',unit:'%',source:'host'},
 'memory-temperature':{name:'Memory temperature',group:'memory',key:'temperatureC',unit:'°C',source:'host'},
 'disk-activity':{name:'Disk activity',group:'disk',key:'activityPercent',unit:'%',source:'host'},
 'disk-temperature':{name:'Disk temperature',group:'disk',key:'temperatureC',unit:'°C',source:'host'},
 'gpu-load':{name:'GPU utilization',key:'utilizationPercent',unit:'%',source:'gpu'},
 'gpu-memory-temperature':{name:'GPU memory temperature',key:'memoryTemperatureC',unit:'°C',source:'gpu'},
 'gpu-hotspot':{name:'GPU hotspot',key:'hotspotTemperatureC',unit:'°C',source:'gpu'}
});
export const validSensor=value=>typeof value==='string'&&Object.hasOwn(SENSOR_CATALOG,value);
export function sensorReading(name,p){
 const spec=SENSOR_CATALOG[name];if(!validSensor(name))throw new TypeError('Unknown sensor');
 const status=spec.source==='gpu'?p.gpuSensorStatus:p.hostStatus;
 const value=status==='LIVE'?(spec.source==='gpu'?p.gpu?.[spec.key]:p.system?.[spec.group]?.[spec.key]):null;
 const valid=typeof value==='number'&&Number.isFinite(value);
 return{number:valid?value:null,value:valid?value.toFixed(spec.decimals||0):'—',unit:spec.unit,status:status==='LIVE'&&!valid?'UNAVAILABLE':status,detail:spec.name};
}
export function fanReading(channel,p){
 const matches=p.system.fans.filter(f=>f.name===channel),fan=matches.length===1?matches[0]:null;
 const valid=p.hostStatus==='LIVE'&&typeof fan?.rpm==='number'&&Number.isFinite(fan.rpm);
 return{number:valid?fan.rpm:null,value:valid?fan.rpm.toFixed(0):'—',unit:'RPM',status:p.hostStatus==='LIVE'&&!valid?'UNAVAILABLE':p.hostStatus,detail:matches.length>1?'Ambiguous fan label':channel};
}
