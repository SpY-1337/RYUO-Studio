// Presentation only. Numeric readouts and diagnostic decisions always use raw samples.
export function createGaugeMotion(duration=180){
 const values=new Map();
 return {value(key,target,now,enabled=true){
  if(typeof target!=='number'||!Number.isFinite(target)){values.delete(key);return null;}
  const old=values.get(key);
  const at=record=>{const p=Math.max(0,Math.min(1,(now-record.started)/duration));return record.from+(record.target-record.from)*(1-(1-p)**3);};
  if(!enabled||!old||now<old.started){values.set(key,{from:target,target,started:now});return target;}
  if(old.target!==target){values.set(key,{from:at(old),target,started:now});}
  if(values.size>256){const current=values.get(key);values.clear();values.set(key,current);}
  return at(values.get(key));
 },clear(){values.clear();}};
}
