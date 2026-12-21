import {PIN_STYLES} from '/pin-styles.mjs';
import {createPinGroupPainter} from '/pin-group-painter.mjs';
const packet=await (await fetch('/api/snapshot')).json();
const frame=RyuoLive.present(RyuoLive.normalize(packet,0),0);
if(new URLSearchParams(location.search).get('status')==='stale'){
 Object.assign(frame,RyuoLive.present(RyuoLive.normalize(packet,0),4000));
}
for(const [style,spec] of Object.entries(PIN_STYLES)){
 const article=document.createElement('article'),heading=document.createElement('h2'),description=document.createElement('p'),canvas=document.createElement('canvas');
 heading.textContent=spec.name;description.textContent=spec.description;canvas.width=820;canvas.height=481;canvas.setAttribute('aria-label',spec.name+' · six example pin readings');
 article.append(heading,description,canvas);document.querySelector('#styles').append(article);
 createPinGroupPainter(canvas.getContext('2d')).draw({id:style,type:'pin-group',style,title:'GPU connector',x:0,y:0,w:820,h:481,textScale:100},{accent:'mint',motion:0,paused:true},frame,0);
}
document.body.dataset.ready='true';
