// One continuous display texture, mapped onto a front, curved bend and side.
const textureCanvas=document.createElement('canvas');textureCanvas.width=2240;textureCanvas.height=1080;
const ctx=textureCanvas.getContext('2d',{alpha:false});
const flat=$('#flat-canvas'),flatCtx=flat.getContext('2d'),glCanvas=$('#folded-canvas');
const gl=glCanvas.getContext('webgl',{alpha:true,antialias:true,premultipliedAlpha:false,preserveDrawingBuffer:true});
let webglReady=!!gl;
glCanvas.addEventListener('webglcontextlost',event=>{event.preventDefault();webglReady=false;sync();toast('3D preview unavailable. Showing a flat canvas.');});
let program,meshBuffer,meshCount=0,texture,meshStamp='';
if(gl){
 const vertex='attribute vec3 aPosition;attribute vec2 aUV;attribute float aLight;uniform mat4 uMatrix;uniform float uScale;varying vec2 vUV;varying float vLight;void main(){gl_Position=uMatrix*vec4(aPosition.x*uScale,aPosition.y*uScale,aPosition.z,1.0);vUV=aUV;vLight=aLight;}';
 const fragment='precision mediump float;uniform sampler2D uTexture;uniform float uBezel;varying vec2 vUV;varying float vLight;void main(){if(uBezel>0.5){gl_FragColor=vec4(vec3(0.025,0.034,0.039)+vLight*0.045,1.0);}else{vec3 color=texture2D(uTexture,vUV).rgb;gl_FragColor=vec4(color*(0.83+0.17*vLight),1.0);}}';
 function shader(type,source){const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(s));return s;}
 program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vertex));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fragment));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));gl.useProgram(program);
 meshBuffer=gl.createBuffer();texture=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,texture);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.enable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);
}else{toast('3D rendering is unavailable. Showing the flat canvas.');}
function rebuildMesh(){
 if(!gl)return;const stamp=[state.front,state.bend,state.fold].join('/');if(stamp===meshStamp)return;meshStamp=stamp;
 const points=RyuoLive.surfacePoints(state.front,state.bend,state.fold);
 const data=[];
 for(let i=0;i<points.length-1;i++){const a=points[i],b=points[i+1];for(const [p,y,v]of[[a,-.5,0],[b,-.5,0],[a,.5,1],[a,.5,1],[b,-.5,0],[b,.5,1]])data.push(p.x,y,p.z,p.u,v,.85+Math.cos(p.n)*.15);}
 meshCount=data.length/6;gl.bindBuffer(gl.ARRAY_BUFFER,meshBuffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(data),gl.STATIC_DRAW);
 for(const [name,size,offset]of[['aPosition',3,0],['aUV',2,12],['aLight',1,20]]){const loc=gl.getAttribLocation(program,name);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,size,gl.FLOAT,false,24,offset);}
}
function multiply(a,b){const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)for(let k=0;k<4;k++)o[c*4+r]+=a[k*4+r]*b[c*4+k];return o;}
function perspective(fov,aspect,near,far){const f=1/Math.tan(fov/2),d=1/(near-far);return new Float32Array([f/aspect,0,0,0,0,f,0,0,0,0,(far+near)*d,-1,0,0,2*far*near*d,0]);}
function lookAt(eye,target){const normalize=a=>{const l=Math.hypot(...a);return a.map(x=>x/l);},cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);const z=normalize(eye.map((x,i)=>x-target[i])),x=normalize(cross([0,1,0],z)),y=cross(z,x);return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,eye),-dot(y,eye),-dot(z,eye),1]);}
function renderGL(){
 if(!gl||currentView()!=='folded')return;const rect=glCanvas.getBoundingClientRect(),dpr=Math.min(devicePixelRatio,1.8),w=Math.round(rect.width*dpr),h=Math.round(rect.height*dpr);if(!w||!h)return;if(glCanvas.width!==w||glCanvas.height!==h){glCanvas.width=w;glCanvas.height=h;}gl.viewport(0,0,w,h);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 const distance=RyuoLive.cameraDistance(state.front,state.bend,state.angle,state.pitch,state.fold,w/h),eye=RyuoLive.cameraEye(state.angle,state.pitch,state.fold,distance);const m=multiply(perspective(.55,w/h,.1,20),lookAt(eye,[0,0,-.16]));gl.uniformMatrix4fv(gl.getUniformLocation(program,'uMatrix'),false,m);gl.bindTexture(gl.TEXTURE_2D,texture);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,textureCanvas);
 gl.uniform1f(gl.getUniformLocation(program,'uScale'),1.029);gl.uniform1f(gl.getUniformLocation(program,'uBezel'),1);gl.drawArrays(gl.TRIANGLES,0,meshCount);gl.clear(gl.DEPTH_BUFFER_BIT);gl.uniform1f(gl.getUniformLocation(program,'uScale'),1);gl.uniform1f(gl.getUniformLocation(program,'uBezel'),0);gl.drawArrays(gl.TRIANGLES,0,meshCount);
}
const W=2240,H=1080;
function rr(x,y,w,h,r=14){ctx.beginPath();ctx.roundRect(x,y,w,h,r);}
function fillRect(x,y,w,h,color,r=0){ctx.fillStyle=color;if(r){rr(x,y,w,h,r);ctx.fill();}else ctx.fillRect(x,y,w,h);}
function line(x1,y1,x2,y2,color,width=1){ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
function text(s,x,y,size=24,color='#cbded7',weight=400,spacing=0){ctx.font=`${weight} ${size}px "Segoe UI",Arial,sans-serif`;ctx.fillStyle=color;ctx.textBaseline='alphabetic';ctx.letterSpacing=spacing+'px';ctx.fillText(s,x,y);ctx.letterSpacing='0px';}
function clipText(s,x,y,maxWidth,size=24,color='#cbded7',weight=400){let out=s;ctx.font=`${weight} ${size}px "Segoe UI",Arial,sans-serif`;while(ctx.measureText(out).width>maxWidth&&out.length>1)out=out.slice(0,-2)+'…';text(out,x,y,size,color,weight);}
function background(t){
 const scene=state.scene,front=W*state.front/100,cx=state.fold==='left'?W-front*.35:front*.83,cy=485;
 fillRect(0,0,W,H,scene==='rain'?'#0d1926':scene==='race'?'#160f0d':'#061414');
 const g=ctx.createRadialGradient(cx,cy,20,cx,cy,1050);g.addColorStop(0,scene==='rain'?'#345674':scene==='race'?'#784126':'#245b48');g.addColorStop(.4,scene==='rain'?'#152d43':scene==='race'?'#352018':'#10332c');g.addColorStop(1,'#040d12');ctx.fillStyle=g;ctx.fillRect(0,0,W,H);
 if(scene==='orbit'){
  const center=[cx,cy];ctx.save();ctx.globalAlpha=.85;
  for(let j=0;j<4;j++){ctx.beginPath();for(let i=0;i<=180;i++){const a=i/180*Math.PI*2,rot=t*.13+j*.87,px=Math.cos(a)*(380+j*30),py=Math.sin(a)*(380+j*30),xx=px*Math.cos(rot)+py*Math.sin(rot)*.3,yy=py*.56,z=px*Math.sin(rot)-py*Math.cos(rot)*.3,scale=800/(800+z);const x=center[0]+xx*scale,y=center[1]+yy*scale;if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);}ctx.strokeStyle=j%2?'#6cd6ac30':'#9becc46a';ctx.lineWidth=j===0?3:1.3;ctx.shadowBlur=j===0?13:0;ctx.shadowColor='#95ffd0';ctx.stroke();}
  ctx.shadowBlur=0;const orb=ctx.createRadialGradient(cx-70,cy-85,20,cx,cy,200);orb.addColorStop(0,'#b7e5bd');orb.addColorStop(.14,'#457d5c');orb.addColorStop(.5,'#123a30');orb.addColorStop(.86,'#051b20');orb.addColorStop(1,'#9cdab153');ctx.fillStyle=orb;ctx.beginPath();ctx.arc(cx,cy,194,0,Math.PI*2);ctx.fill();ctx.restore();
 }else if(scene==='rain'){
  ctx.save();ctx.globalAlpha=.5;for(let i=0;i<100;i++){const x=(i*173.31+t*34)%W,y=(i*93.7+t*(85+i%7*13))%H;line(x,y,x-11,y+70,'#b8d8f4',i%3===0?1.5:.7);}ctx.restore();
  for(let i=0;i<7;i++){const g=ctx.createRadialGradient(cx-400+i*140,250+Math.sin(i)*30,10,cx-400+i*140,250,260);g.addColorStop(0,'#b9d7f326');g.addColorStop(1,'#b9d7f300');ctx.fillStyle=g;ctx.fillRect(0,0,W,H);}
 }else{
  const vanishX=cx,vanishY=430;for(let i=-9;i<=9;i++)line(vanishX+i*18,vanishY,vanishX+i*340,H,i%3===0?'#efa97566':'#aa7a4538',i%3===0?3:1);
  for(let i=0;i<13;i++){const f=((i/13+t*.09)%1)**2,y=vanishY+f*(H-vanishY);line(0,y,W,y,'#e5ac6a3b',1+f*2);}for(let i=0;i<5;i++){const d=(i*190+t*65)%900;ctx.strokeStyle=`rgba(230,167,108,${.28*(1-d/900)})`;ctx.lineWidth=2;ctx.strokeRect(cx-130-d,430-80-d*.4,260+d*2,160+d*.8);}
 }
 if(scene!=='race'){
  const horizon=800;line(0,horizon,W,horizon,'#a7dcc033',1);for(let i=-10;i<=10;i++)line(cx+i*35,horizon,cx+i*280,H,'#a0e5d316');for(let i=0;i<10;i++){const y=horizon+(((i/10+t*.018)%1)**2)*(H-horizon);line(0,y,W,y,'#a0e5d318');}
 }
 for(let i=0;i<65;i++){const x=(i*311.3)%W,y=(i*137.7)%H,alpha=.07+.13*(Math.sin(t*.5+i)+1)/2;fillRect(x,y,1.5,1.5,`rgba(210,237,227,${alpha})`);}
 const vignette=ctx.createLinearGradient(0,0,0,H);vignette.addColorStop(0,'#00000022');vignette.addColorStop(.45,'#00000000');vignette.addColorStop(1,'#00000088');ctx.fillStyle=vignette;ctx.fillRect(0,0,W,H);
}
function metric(x,y,label,value,unit,width=220){text(label,x,y,22,'#9bafa7',450,1.2);text(value,x,y+65,58,'#edf7f0',500);ctx.font='500 58px "Segoe UI",Arial';const len=ctx.measureText(value).width;text(unit,x+len+8,y+62,22,'#a8c6b8',400);line(x,y+87,x+width,y+87,'#8fbcaa32',1);}
