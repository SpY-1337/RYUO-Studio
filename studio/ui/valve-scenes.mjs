// Original procedural game illustrations. The identical catalog is packaged on Android.
export const VALVE_SCENES=Object.freeze({'valve-half-life':'Half-Life / Black Mesa','valve-half-life2':'Half-Life 2 / City 17','valve-counter-strike':'Counter-Strike / Courtyard','valve-portal':'Portal / Test chamber','valve-team-fortress':'Team Fortress / Frontline','valve-left4dead':'Left 4 Dead / Last stand','valve-day-of-defeat':'Day of Defeat / Town','valve-dota':'Dota / The ancients','valve-alien-swarm':'Alien Swarm / Facility','valve-ricochet':'Ricochet / Floating arena','valve-deathmatch':'Deathmatch Classic / Keep'});
const finite=(v,min,max)=>typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max;
export function validateCatalog(value){
 if(value?.version!==1||value.width!==2240||value.height!==1080||!value.scenes||Object.keys(value.scenes).length!==Object.keys(VALVE_SCENES).length)throw new TypeError('Invalid game artwork catalog');
 for(const [id,s] of Object.entries(value.scenes)){
  if(!Object.hasOwn(VALVE_SCENES,id)||!Array.isArray(s.sky)||s.sky.length!==2||s.sky.some(v=>!/^#[0-9a-f]{6}$/i.test(v))||!Array.isArray(s.layers)||s.layers.length>32)throw new TypeError('Invalid game artwork scene');
  for(const l of s.layers){
   for(const k of ['x','y','dx','dy','period','phase','opacity','pulse'])if(!finite(l[k],k==='period'?.1:k==='opacity'||k==='pulse'?0:-5000,k==='opacity'||k==='pulse'?1:5000))throw new TypeError('Invalid game artwork motion');
   if(!Array.isArray(l.shapes)||l.shapes.length>512)throw new TypeError('Invalid game artwork layer');
   for(const q of l.shapes){const n={rect:4,ellipse:4,line:4,text:3,poly:0}[q.op];if(n===undefined||!Array.isArray(q.p)||q.p.length>256||(n?q.p.length!==n:q.p.length<6||q.p.length%2)||q.p.some(v=>!finite(v,-5000,5000))||!/^#[0-9a-f]{6}$/i.test(q.color)||!finite(q.a??1,0,1)||!finite(q.width??1,.1,100)||q.op==='text'&&(typeof q.text!=='string'||q.text.length>100))throw new TypeError('Invalid game artwork shape');}
  }
 }
 return value;
}
export function layerFrame(layer,time,motion,paused=false){
 const t=paused||!Number.isFinite(time)?0:Math.max(0,time),strength=Math.max(0,Math.min(100,Number.isFinite(motion)?motion:0))/100;
 const phase=t*Math.PI*2/layer.period+layer.phase,s=Math.sin(phase);
 return{x:layer.x+s*layer.dx*strength,y:layer.y+Math.sin(phase*.83)*layer.dy*strength,opacity:Math.max(0,Math.min(1,layer.opacity+s*layer.pulse*strength))};
}
export function createValvePainter(ctx,raw){
 const catalog=validateCatalog(raw);
 return(state,time)=>{
  if(!Object.hasOwn(catalog.scenes,state.scene))return false;const scene=catalog.scenes[state.scene];
  ctx.save();if(state.fold==='left'){ctx.translate(2240,0);ctx.scale(-1,1);}
  const sky=ctx.createLinearGradient(0,0,0,1080);sky.addColorStop(0,scene.sky[0]);sky.addColorStop(1,scene.sky[1]);ctx.fillStyle=sky;ctx.fillRect(0,0,2240,1080);
  for(const layer of scene.layers){const f=layerFrame(layer,time,state.motion);ctx.save();ctx.translate(f.x,f.y);
   for(const q of layer.shapes){ctx.globalAlpha=f.opacity*(q.a??1);ctx.fillStyle=q.color;ctx.strokeStyle=q.color;ctx.lineWidth=q.width??1;const p=q.p;
    if(q.op==='rect')ctx.fillRect(...p);
    else if(q.op==='ellipse'){ctx.beginPath();ctx.ellipse(p[0],p[1],p[2],p[3],0,0,Math.PI*2);q.stroke?ctx.stroke():ctx.fill();}
    else if(q.op==='line'){ctx.beginPath();ctx.moveTo(p[0],p[1]);ctx.lineTo(p[2],p[3]);ctx.stroke();}
    else if(q.op==='poly'){ctx.beginPath();ctx.moveTo(p[0],p[1]);for(let i=2;i<p.length;i+=2)ctx.lineTo(p[i],p[i+1]);ctx.closePath();q.stroke?ctx.stroke():ctx.fill();}
    else{ctx.font='600 '+p[2]+'px "Segoe UI","Ubuntu",sans-serif';ctx.textAlign='center';ctx.textBaseline='alphabetic';ctx.save();if(state.fold==='left'){ctx.translate(p[0],p[1]);ctx.scale(-1,1);ctx.fillText(q.text,0,0);}else ctx.fillText(q.text,p[0],p[1]);ctx.restore();}
   }ctx.restore();
  }
  ctx.globalAlpha=1;const shade=ctx.createLinearGradient(0,0,0,1080);shade.addColorStop(0,'#00000020');shade.addColorStop(.55,'#00000000');shade.addColorStop(1,'#000000b8');ctx.fillStyle=shade;ctx.fillRect(0,0,2240,1080);ctx.restore();return true;
 };
}
let painter=null,context=null;
if(typeof document!=='undefined')fetch(new URL('./valve-scenes.json',import.meta.url)).then(r=>{if(!r.ok)throw new Error('Game artwork unavailable');return r.json();}).then(validateCatalog).then(value=>{painter=value;}).catch(()=>{});
export function drawValveScene(ctx,state,time){if(!painter)return false;if(context?.ctx!==ctx)context={ctx,draw:createValvePainter(ctx,painter)};return context.draw(state,time);}
