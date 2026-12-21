/* Brightness target and independently aged panel readback. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory();else root.RyuoDisplay=factory();})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';
 const percent=value=>typeof value==='number'&&Number.isFinite(value)&&value>=0&&value<=100;
 function present(packet,target,localAge,flags={}){
  const result=(message,retry=false,actual='—',driver='—')=>({message,retry,actual,driver});
  if(!flags.ready)return result('Loading screen brightness…');
  if(!Number.isInteger(target)||target<5||target>100)return result('Brightness settings need attention');
  const fresh=packet&&Number.isInteger(packet.ageMs)&&packet.ageMs>=0&&typeof localAge==='number'&&Number.isFinite(localAge)&&localAge>=0&&packet.ageMs+localAge<=6000;
  const usable=fresh&&['APPLIED','CHANGED','PENDING','APPLYING'].includes(packet.status)&&percent(packet.settingPercent)&&Number.isInteger(packet.driverLevel)&&packet.driverLevel>=0&&packet.driverLevel<=65535;
  const actual=usable?Math.round(packet.settingPercent)+'%':'—',driver=usable?String(packet.driverLevel):'—';
  if(flags.conflict)return result('Reload settings to apply brightness',false,actual);
  if(flags.error)return result('Brightness not saved · Retry',true,actual);
  if(flags.dirty||flags.saving)return result('Saving '+target+'%…',false,actual);
  if(!fresh||!packet||!['APPLIED','CHANGED','PENDING','APPLYING'].includes(packet.status))return result('Waiting for cooler brightness · saved '+target+'%',true);
  if(packet.requestedPercent!==target||packet.settingsRevision!==flags.revision||['PENDING','APPLYING'].includes(packet.status))return result('Applying '+target+'%…',false,actual,driver);
  if(!usable)return result('Brightness readback unavailable · Retry',true);
  if(packet.status==='CHANGED'||Math.abs(packet.settingPercent-target)>1)return result('Brightness changed on cooler · Retry',true,actual,driver);
  return result(packet.panelResponse==='unchanged'?'Android setting applied · panel level unchanged':'Android setting applied',false,actual,driver);
 }
 return {present};
});
