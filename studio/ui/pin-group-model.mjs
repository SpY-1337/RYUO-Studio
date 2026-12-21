// Legacy cards remain byte-for-byte equivalent on the wire until explicitly restyled.
// This view adapter gives old layouts one editor target without writing preferences.
const clone=value=>structuredClone(value);
const round=value=>Math.round(value*1000)/1000;
export function groupPinWidgets(widgets){
 const result=clone(widgets),pins=result.filter(w=>w.type==='pin');
 if(!pins.length)return result;
 const members=result.filter(w=>w.type==='pin'||w.type==='connector');
 const x=Math.min(...members.map(w=>w.x)),y=Math.min(...members.map(w=>w.y));
 const w=Math.max(...members.map(w=>w.x+w.w))-x,h=Math.max(...members.map(w=>w.y+w.h))-y;
 let id='gpu-pins';while(result.some(w=>w.id===id))id+='-group';
 const group={id,type:'pin-group',title:'GPU connector',style:'matrix',x,y,w:round(w),h:round(h),textScale:100,
  legacy:{x,y,w:round(w),h:round(h),widgets:clone(members),order:result.map(w=>w.id)}};
 const at=result.findIndex(w=>members.some(m=>m.id===w.id));
 const grouped=result.filter(w=>!members.some(m=>m.id===w.id));grouped.splice(at,0,group);return grouped;
}
export function expandPinGroups(widgets){
 const order=widgets.find(w=>w.legacy)?.legacy.order;
 const expanded=widgets.flatMap(w=>{
  if(w.type!=='pin-group'||!w.legacy)return [clone(w)];
  const original=w.legacy;
  // Identity conversion avoids rounding or rewriting an already confirmed layout.
  if(w.x===original.x&&w.y===original.y&&w.w===original.w&&w.h===original.h&&w.textScale===100)return clone(original.widgets);
  const sx=w.w/original.w,sy=w.h/original.h;
  return original.widgets.map(child=>({...child,x:round(w.x+(child.x-original.x)*sx),y:round(w.y+(child.y-original.y)*sy),w:round(child.w*sx),h:round(child.h*sy),textScale:Math.min(160,Math.max(70,child.textScale*w.textScale/100))}));
 });
 if(order){const positions=new Map(order.map((id,i)=>[id,i]));expanded.sort((a,b)=>(positions.get(a.id)??order.length)-(positions.get(b.id)??order.length));}
 return expanded;
}
export function restylePinGroup(widget,style){
 const {legacy,...group}=widget;
 return {...group,style};
}
