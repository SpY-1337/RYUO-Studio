/* Layered atmosphere. Clipping begins at the calibrated bend, beyond all six pins. */
(function(root){
 'use strict';
 const tau=Math.PI*2,fract=x=>x-Math.floor(x),seed=i=>fract(Math.sin(i*127.1+311.7)*43758.5453);
 function cloud(ctx,x,y,w,h,alpha){
  ctx.save();ctx.translate(x,y);ctx.scale(w,h);
  const light=ctx.createLinearGradient(0,-1,0,.6);light.addColorStop(0,`rgba(220,235,245,${alpha})`);light.addColorStop(1,`rgba(93,126,153,${alpha*.2})`);
  ctx.fillStyle=light;ctx.beginPath();ctx.moveTo(-.6,.22);ctx.bezierCurveTo(-.85,.2,-.83,-.16,-.52,-.2);ctx.bezierCurveTo(-.43,-.62,-.06,-.7,.13,-.36);ctx.bezierCurveTo(.39,-.59,.67,-.3,.61,-.07);ctx.bezierCurveTo(.95,-.06,.87,.27,.57,.29);ctx.bezierCurveTo(.2,.34,-.23,.32,-.6,.22);ctx.fill();ctx.restore();
 }
 function sun(ctx,x,y,r,t,alpha){
  ctx.save();ctx.translate(x,y);ctx.rotate(t*.035);
  const aura=ctx.createRadialGradient(0,0,r*.6,0,0,r*3.4);aura.addColorStop(0,`rgba(255,203,109,${alpha*.4})`);aura.addColorStop(1,'rgba(255,189,91,0)');ctx.fillStyle=aura;ctx.fillRect(-r*3.4,-r*3.4,r*6.8,r*6.8);
  for(let i=0;i<12;i++){ctx.rotate(tau/12);ctx.fillStyle=`rgba(255,217,150,${alpha*.19})`;ctx.beginPath();ctx.moveTo(r*1.2,-r*.06);ctx.lineTo(r*2.3,-r*.035);ctx.lineTo(r*2.3,r*.035);ctx.lineTo(r*1.2,r*.06);ctx.fill();}
  const core=ctx.createRadialGradient(-r*.3,-r*.3,0,0,0,r);core.addColorStop(0,`rgba(255,238,190,${alpha})`);core.addColorStop(1,`rgba(238,171,81,${alpha*.8})`);ctx.fillStyle=core;ctx.beginPath();ctx.arc(0,0,r,0,tau);ctx.fill();ctx.restore();
 }
 function draw(ctx,region,p,t,intensity){
  if(!p||p.effect==='none')return;
  const{x,y=0,width:w,height:h}=region,speed=Math.max(0,intensity)/100;
  ctx.save();ctx.beginPath();ctx.rect(x,y,w,h);ctx.clip();ctx.translate(x,y);
  const tint={sun:'#b184382e',partly:'#829fac24',clouds:'#829eaf28',rain:'#497eab30',snow:'#729ab338',storm:'#4e547d40',fog:'#a7b9bb25',night:'#374d8625'}[p.effect];
  const wash=ctx.createLinearGradient(0,0,w,h);wash.addColorStop(0,'#08191700');wash.addColorStop(.6,tint||'#1b393a20');wash.addColorStop(1,'#08191f10');ctx.fillStyle=wash;ctx.fillRect(0,0,w,h);
  if(['sun','partly'].includes(p.effect)&&p.isDay) sun(ctx,w*.68,h*.23,Math.min(w*.14,115),t,.6);
  if(p.effect==='night'||(p.effect==='partly'&&!p.isDay)){
   for(let i=0;i<38;i++){ctx.fillStyle=`rgba(205,224,255,${.14+seed(i)*.28})`;ctx.beginPath();ctx.arc(seed(i+3)*w,(seed(i+7)*h+t*(.4+seed(i)))%h,.7+seed(i+9)*1.5,0,tau);ctx.fill();}
   ctx.fillStyle='#d3e2f0';ctx.beginPath();ctx.arc(w*.72,h*.2,50,0,tau);ctx.fill();ctx.fillStyle='#132731';ctx.beginPath();ctx.arc(w*.72+22,h*.2-10,48,0,tau);ctx.fill();
  }
  if(!['sun','night'].includes(p.effect)){
   const layers=p.effect==='fog'?7:5;
   for(let i=0;i<layers;i++){
    const depth=.5+seed(i+33)*.9,span=w+650,drift=(seed(i+17)*span+t*(4+depth*9))%span-325;
    const cy=p.effect==='fog'?h*(.15+i*.13)+Math.sin(t*.09+i)*15:h*(.12+seed(i+88)*.37)+Math.sin(t*.14+i)*12;
    cloud(ctx,drift,cy,360*depth,110*depth,(p.effect==='storm'?.18:.13)*depth);
   }
  }
  if(['rain','storm'].includes(p.effect)){
   const count=p.effect==='storm'?100:62;
   for(let i=0;i<count;i++){
    const depth=.4+seed(i+61)*.9,px=fract(seed(i+1)-t*(22+depth*14)/w)*w,py=(seed(i+12)*h+t*(240+depth*210))%(h+90)-45;
    ctx.strokeStyle=`rgba(175,215,237,${.1+depth*.2})`;ctx.lineWidth=.8+depth;ctx.beginPath();ctx.moveTo(px,py);ctx.lineTo(px-8*depth,py+30*depth);ctx.stroke();
   }
   for(let i=0;i<6;i++){const phase=fract(t*.35+seed(i+45));ctx.strokeStyle=`rgba(172,210,230,${(1-phase)*.12})`;ctx.lineWidth=1;ctx.beginPath();ctx.ellipse(seed(i+54)*w,h*(.82+seed(i+62)*.15),phase*48,phase*9,0,0,tau);ctx.stroke();}
  }
  if(p.effect==='snow'){
   for(let i=0;i<64;i++){
    const depth=.35+seed(i+25),px=(seed(i)*w+Math.sin(t*.35+seed(i+6)*tau)*22*depth+t*5*depth+w)%w,py=(seed(i+10)*h+t*(18+depth*30))%(h+35)-18;
    ctx.fillStyle=`rgba(226,242,251,${.22+depth*.25})`;ctx.beginPath();ctx.arc(px,py,1+depth*3,0,tau);ctx.fill();
    if(i%13===0){ctx.strokeStyle=ctx.fillStyle;ctx.lineWidth=1;for(let j=0;j<3;j++){const a=j*Math.PI/3+t*.04;ctx.beginPath();ctx.moveTo(px-Math.cos(a)*7*depth,py-Math.sin(a)*7*depth);ctx.lineTo(px+Math.cos(a)*7*depth,py+Math.sin(a)*7*depth);ctx.stroke();}}
   }
  }
  if(p.effect==='storm'&&speed>0){
   const phase=t%9,pulse=phase<.28?Math.exp(-phase*16):0;
   if(pulse>.02){ctx.strokeStyle=`rgba(214,215,255,${pulse*.7})`;ctx.lineWidth=2.4;ctx.beginPath();ctx.moveTo(w*.61,h*.11);ctx.lineTo(w*.56,h*.24);ctx.lineTo(w*.65,h*.22);ctx.lineTo(w*.59,h*.36);ctx.stroke();cloud(ctx,w*.62,h*.17,240,110,pulse*.14);}
  }
  ctx.restore();
 }
 function emblem(ctx,x,y,size,p,t){
  ctx.save();ctx.translate(x,y);const effect=p?.effect||'none';
  if(['sun','partly'].includes(effect)&&p.isDay) sun(ctx,effect==='partly'?-size*.15:0,-size*.06,size*.26,t,.95);
  if(['clouds','fog','rain','snow','storm','partly'].includes(effect)){
   cloud(ctx,Math.sin(t*.16)*size*.025,0,size*.8,size*.38,.9);cloud(ctx,-size*.2+Math.sin(t*.13+1)*size*.03,size*.12,size*.62,size*.26,.6);
  }
  if(effect==='rain'||effect==='storm'){
   ctx.strokeStyle=effect==='storm'?'#adb8ea':'#9fd3e4';ctx.lineWidth=3;ctx.lineCap='round';for(let i=0;i<3;i++){ctx.beginPath();ctx.moveTo(-size*.2+i*size*.2,size*.25);ctx.lineTo(-size*.25+i*size*.2,size*.4);ctx.stroke();}
  }
  if(effect==='snow'){ctx.fillStyle='#d2e8f5';for(let i=0;i<3;i++){ctx.beginPath();ctx.arc((i-1)*size*.22,size*.32+Math.sin(t+i)*size*.03,3.5,0,tau);ctx.fill();}}
  if(effect==='storm'){ctx.fillStyle='#e9d39b';ctx.beginPath();ctx.moveTo(size*.06,size*.15);ctx.lineTo(-size*.1,size*.4);ctx.lineTo(size*.02,size*.37);ctx.lineTo(-size*.07,size*.56);ctx.lineTo(size*.22,size*.29);ctx.lineTo(size*.08,size*.3);ctx.closePath();ctx.fill();}
  if(effect==='night'||(effect==='partly'&&!p.isDay)){ctx.fillStyle='#d2ddeb';ctx.beginPath();ctx.arc(0,0,size*.28,0,tau);ctx.fill();ctx.fillStyle='#0e222a';ctx.beginPath();ctx.arc(size*.13,-size*.07,size*.26,0,tau);ctx.fill();}
  if(effect==='none'){ctx.strokeStyle='#85a69e';ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,size*.23,0,tau);ctx.stroke();ctx.beginPath();ctx.moveTo(-size*.08,0);ctx.lineTo(size*.08,0);ctx.stroke();}
  ctx.restore();
 }
 root.RyuoAtmosphere={draw,emblem};
})(typeof globalThis!=='undefined'?globalThis:this);
