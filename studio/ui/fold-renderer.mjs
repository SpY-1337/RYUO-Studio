// The production surface/camera model is reused without changing its calibration.
export function createFoldRenderer(canvas,source,calibration){
 const gl=canvas.getContext('webgl',{alpha:true,antialias:true,premultipliedAlpha:false,preserveDrawingBuffer:true});
 if(!gl)return null;
 let lost=false;canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true;});
 const vertex='attribute vec3 aPosition;attribute vec2 aUV;attribute float aLight;uniform mat4 uMatrix;uniform float uScale;varying vec2 vUV;varying float vLight;void main(){gl_Position=uMatrix*vec4(aPosition.x*uScale,aPosition.y*uScale,aPosition.z,1.0);vUV=aUV;vLight=aLight;}';
 const fragment='precision mediump float;uniform sampler2D uTexture;uniform float uBezel;varying vec2 vUV;varying float vLight;void main(){if(uBezel>0.5){gl_FragColor=vec4(vec3(0.055,0.057,0.064)+vLight*0.055,1.0);}else{gl_FragColor=vec4(texture2D(uTexture,vUV).rgb*(0.86+0.14*vLight),1.0);}}';
 function shader(type,text){const s=gl.createShader(type);gl.shaderSource(s,text);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw new Error('Preview shader failed');return s;}
 const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vertex));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fragment));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error('Preview renderer failed');gl.useProgram(program);
 const buffer=gl.createBuffer();let meshStamp='',meshCount=0;
 function rebuild(){const stamp=[calibration.front,calibration.bend,calibration.fold].join('/');if(stamp===meshStamp)return;meshStamp=stamp;const points=globalThis.RyuoLive.surfacePoints(calibration.front,calibration.bend,calibration.fold),data=[];for(let i=0;i<points.length-1;i++){const a=points[i],b=points[i+1];for(const[p,y,v]of[[a,-.5,0],[b,-.5,0],[a,.5,1],[a,.5,1],[b,-.5,0],[b,.5,1]])data.push(p.x,y,p.z,p.u,v,.85+Math.cos(p.n)*.15);}meshCount=data.length/6;gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(data),gl.STATIC_DRAW);}
 rebuild();
 for(const[name,size,offset]of[['aPosition',3,0],['aUV',2,12],['aLight',1,20]]){const loc=gl.getAttribLocation(program,name);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,size,gl.FLOAT,false,24,offset);}
 const texture=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,texture);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.enable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);
 const matrixLocation=gl.getUniformLocation(program,'uMatrix'),scaleLocation=gl.getUniformLocation(program,'uScale'),bezelLocation=gl.getUniformLocation(program,'uBezel');
 function multiply(a,b){const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)for(let k=0;k<4;k++)o[c*4+r]+=a[k*4+r]*b[c*4+k];return o;}
 function perspective(fov,aspect){const f=1/Math.tan(fov/2),near=.1,far=20,d=1/(near-far);return new Float32Array([f/aspect,0,0,0,0,f,0,0,0,0,(far+near)*d,-1,0,0,2*far*near*d,0]);}
 function lookAt(eye,target){const norm=a=>{const l=Math.hypot(...a);return a.map(x=>x/l);},cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);const z=norm(eye.map((x,i)=>x-target[i])),x=norm(cross([0,1,0],z)),y=cross(z,x);return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,eye),-dot(y,eye),-dot(z,eye),1]);}
 return {draw(){
  if(lost)return false;rebuild();const rect=canvas.getBoundingClientRect(),dpr=Math.min(devicePixelRatio,1.7),w=Math.round(rect.width*dpr),h=Math.round(rect.height*dpr);if(!w||!h)return true;
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}gl.viewport(0,0,w,h);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  const distance=globalThis.RyuoLive.cameraDistance(calibration.front,calibration.bend,calibration.angle,calibration.pitch,calibration.fold,w/h)*1.04,eye=globalThis.RyuoLive.cameraEye(calibration.angle,calibration.pitch,calibration.fold,distance);
  gl.uniformMatrix4fv(matrixLocation,false,multiply(perspective(.55,w/h),lookAt(eye,[0,0,-.16])));gl.bindTexture(gl.TEXTURE_2D,texture);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,source);
  gl.uniform1f(scaleLocation,1.029);gl.uniform1f(bezelLocation,1);gl.drawArrays(gl.TRIANGLES,0,meshCount);gl.clear(gl.DEPTH_BUFFER_BIT);gl.uniform1f(scaleLocation,1);gl.uniform1f(bezelLocation,0);gl.drawArrays(gl.TRIANGLES,0,meshCount);return true;
 }};
}
