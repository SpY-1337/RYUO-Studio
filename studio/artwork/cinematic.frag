#version 330
// Original miniature worlds. No textures or geometry extracted from any game.
uniform vec2 resolution;
uniform float seconds;
uniform int family;
out vec4 fragColor;
const float PI=3.14159265359;
float cycle;
float hash(vec3 p){p=fract(p*.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}
float noise(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1)),f.x),f.y),f.z);}
mat2 turn(float a){return mat2(cos(a),-sin(a),sin(a),cos(a));}
float box(vec3 p,vec3 b){vec3 q=abs(p)-b;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.);}
float roundbox(vec3 p,vec3 b,float r){return box(p,b)-r;}
float capsule(vec3 p,vec3 a,vec3 b,float r){vec3 pa=p-a,ba=b-a;return length(pa-ba*clamp(dot(pa,ba)/dot(ba,ba),0.,1.))-r;}
float torus(vec3 p,vec2 t){return length(vec2(length(p.xz)-t.x,p.y))-t.y;}
vec2 closer(vec2 a,vec2 b){return a.x<b.x?a:b;}
float opening(float offset){float u=fract(seconds/12.+offset);float e=smoothstep(.035,.19,u)*(1.-smoothstep(.72,.88,u));return e*(1.+.045*sin(u*PI*16.)*exp(-u*8.));}

vec2 figure(vec3 p,float phase,float style){
 float sway=sin(cycle+phase),stride=sin(cycle*2.+phase)*.28;
 p.x-=sway*.09;
 float d=roundbox(p-vec3(0,1.14,0),vec3(.19,.25,.115),.09);
 d=min(d,capsule(p,vec3(0,1.38,0),vec3(0,1.54,.01),.075));
 d=min(d,length((p-vec3(0,1.63,.015))/vec3(.9,1.15,1))-.15);
 vec3 kl=vec3(-.15-stride*.28,.48,.10+stride*.4),kr=vec3(.15+stride*.28,.48,.10-stride*.4),fl=vec3(-.15,.12,stride*.9),fr=vec3(.15,.12,-stride*.9);
 d=min(d,capsule(p,vec3(-.14,.87,0),kl,.105));d=min(d,capsule(p,kl,fl,.085));
 d=min(d,capsule(p,vec3(.14,.87,0),kr,.105));d=min(d,capsule(p,kr,fr,.085));
 d=min(d,capsule(p,vec3(-.25,1.37,0),vec3(-.32,1.12,.13),.09));d=min(d,capsule(p,vec3(-.32,1.12,.13),vec3(-.09,1.17,.44),.072));
 d=min(d,capsule(p,vec3(.25,1.37,0),vec3(.31,1.12,.13),.09));d=min(d,capsule(p,vec3(.31,1.12,.13),vec3(.09,1.17,.40),.072));
 vec2 result=vec2(d,style);
 vec3 helmet=p-vec3(0,1.71,-.005);result=closer(result,vec2(max(length(helmet/vec3(1,.8,1))-.205,-helmet.y-.045),9.));
 result=closer(result,vec2(roundbox(p-vec3(0,1.64,.152),vec3(.125,.045,.025),.025),10.));
 result=closer(result,vec2(roundbox(p-fl-vec3(0,-.03,.045),vec3(.09,.07,.16),.025),10.));result=closer(result,vec2(roundbox(p-fr-vec3(0,-.03,.045),vec3(.09,.07,.16),.025),10.));
 result=closer(result,vec2(roundbox(p-vec3(.02,1.17,.48),vec3(.042,.045,.29),.02),10.));
 result=closer(result,vec2(capsule(p,vec3(.02,1.21,.60),vec3(.02,1.21,.97),.024),10.));
 for(int i=0;i<3;i++)result=closer(result,vec2(roundbox(p-vec3(-.12+float(i)*.12,1.17,.17),vec3(.043,.07,.025),.01),8.));
 result=closer(result,vec2(roundbox(p-vec3(0,1.18,-.21),vec3(.18,.25,.1),.03),9.));
 return result;
}
vec2 map(vec3 p){
 vec2 r=vec2(p.y,1.);
 if(family==0||family==1){
  r=closer(r,vec2(box(p-vec3(0,2.4,-3.15),vec3(11,2.4,.18)),2.));
  vec3 q=p;q.x=mod(q.x+1.,2.)-1.;
  r=closer(r,vec2(box(q-vec3(0,2.5,-2.86),vec3(.045,2.5,.08)),10.));
  if(family==0){
   vec3 cube=p-vec3(2.25+.42*cos(cycle),.58+.16*sin(cycle*2.),-.25);cube.xz=turn(.32+.12*sin(cycle))*cube.xz;
   r=closer(r,vec2(roundbox(cube,vec3(.49),.05),3.));
   r=closer(r,vec2(roundbox(abs(cube)-vec3(.35),vec3(.18),.035),2.));
  }else{
   r=closer(r,vec2(roundbox(p-vec3(2,1.65,-2.75),vec3(1.17,1.65,.3),.08),10.));
   r=closer(r,vec2(box(p-vec3(2,1.7,-2.4),vec3(.87,1.28,.07)),8.));
   vec3 q=p-vec3(2,1.65,-2.28);float angle=atan(q.y,q.x);float sector=mod(angle+PI/8.,PI/4.)-PI/8.;
   r=closer(r,vec2(max(abs(length(q.xy)-.65)-.12,abs(q.z)-.07),5.));
   r=closer(r,vec2(box(p-vec3(4,.5,-1),vec3(.65,.48,.7)),10.));
  }
 }else if(family==2){
  for(int i=0;i<12;i++){
   float x=float(i)*1.35-6.,h=1.2+hash(vec3(float(i),3,1))*3.5;
   r=closer(r,vec2(box(p-vec3(x,h*.5,-4.-mod(float(i),3.)),vec3(.54,h*.5,.6)),11.));
  }
  vec3 q=p-vec3(2.5,3.,-6.);q.x+=q.y*.12;r=closer(r,vec2(box(q,vec3(.43,3.,.6)),6.));
  r=closer(r,vec2(length(p-vec3(2.7+.8*sin(cycle),2.7+.15*cos(cycle),-1.4))-.17,6.));
 }else if(family==3||family==4||family==5||family==6){
  r=closer(r,vec2(box(p-vec3(0,2.2,-4),vec3(10,2.2,.2)),family==5?11.:4.));
  r=closer(r,vec2(box(p-vec3(-3.8,2.5,0),vec3(.28,2.5,8)),4.));
  r=closer(r,vec2(box(p-vec3(4.8,2.5,-1),vec3(.28,2.5,4)),4.));
  vec3 arch=p-vec3(2.1,1.75,-3.7);float hole=min(length(arch.xy)-1.05,max(abs(arch.x)-1.05,arch.y));
  r=closer(r,vec2(max(box(p-vec3(2.1,1.6,-3.4),vec3(1.5,1.6,.3)),-hole),4.));
  for(int i=0;i<3;i++){vec3 q=p-vec3(-1.+float(i)*2.7,.5,-1.6-mod(float(i),2.));r=closer(r,vec2(roundbox(q,vec3(.55,.48,.45),.035),8.));}
  vec3 soldier=p-vec3(1.45+.13*sin(cycle),0,-.5);soldier.xz=turn(-.4+.13*sin(cycle))*soldier.xz;
  r=closer(r,figure(soldier,0.,family==4?12.:family==5?13.:9.));
  vec3 other=p-vec3(3.8+.2*cos(cycle),0,-2.6);other.xz=turn(.7)*other.xz;r=closer(r,figure(other,1.8,family==4?6.:9.));
  for(int i=0;i<3;i++){
   float u=fract(seconds/12.+float(i)/3.);vec3 q=p-vec3(-4.+u*11.,1.2+.4*float(i),2.4-float(i)*.7);q.xy=turn(-.08)*q.xy;
   r=closer(r,vec2(length(q/vec3(2.8,.64,.64))-.10,5.));
   r=closer(r,vec2(capsule(q,vec3(-1.,0,0),vec3(-.25,0,0),.0025),5.));
  }
 }else if(family==7){
  for(int i=0;i<6;i++){float a=float(i)*PI/3.;vec3 at=vec3(2.+cos(a)*2.4,.8,-2.+sin(a)*2.4);vec3 q=p-at;q.xz=turn(a)*q.xz;r=closer(r,vec2(box(q,vec3(.23,.8,.25)),4.));}
  for(int i=0;i<2;i++){vec3 q=p-vec3(i==0?1.:3.5,1.3,-1.);q.y-=.15*sin(cycle+float(i)*PI);q.xz=turn(cycle+float(i))*q.xz;float crystal=(abs(q.x)+abs(q.z))*.75+abs(q.y)*.42-.5;r=closer(r,vec2(crystal,i==0?6.:12.));r=closer(r,vec2(torus(p-vec3(i==0?1.:3.5,.15,-1.),vec2(.8,.08)),10.));}
 }else if(family==8){
  r=vec2(100,1);
  for(int i=0;i<7;i++){float a=float(i)*PI*2./7.;vec3 at=vec3(1.7+cos(a)*2.7,.3+sin(a*2.)*.3,-1.7+sin(a)*2.7);vec3 q=p-at;r=closer(r,vec2(box(q,vec3(.65,.12,.65)),10.));r=closer(r,vec2(torus(q-vec3(0,.14,0),vec2(.48,.025)),6.));}
  vec3 disc=p-vec3(1.6+1.3*cos(cycle),1.65+.35*sin(cycle*2.),-1.+.7*sin(cycle));disc.yz=turn(.3*sin(cycle))*disc.yz;r=closer(r,vec2(torus(disc,vec2(.43,.065)),6.));
 }else{
  vec3 wall=p-vec3(0,2,-4);r=closer(r,vec2(box(wall,vec3(9,2,.3)),4.));
  for(int i=0;i<4;i++){vec3 q=p-vec3(-1.+float(i)*1.5,1.4,-3.2);r=closer(r,vec2(box(q,vec3(.32,1.4,.4)),4.));}
  r=closer(r,vec2(box(p-vec3(2,.21,-1),vec3(1.4,.21,1.)),10.));
  vec3 q=p-vec3(2,1.2,-1);q.xz=turn(.2*sin(cycle))*q.xz;r=closer(r,vec2(torus(q,vec2(.58,.16)),5.));
 }
 return r;
}
vec3 normalAt(vec3 p){vec2 e=vec2(.0015,0);return normalize(vec3(map(p+e.xyy).x-map(p-e.xyy).x,map(p+e.yxy).x-map(p-e.yxy).x,map(p+e.yyx).x-map(p-e.yyx).x));}
vec3 baseColor(vec3 p,float id){
 vec3 c=vec3(.11,.14,.17);
 if(id==1.){c=family==0?vec3(.21,.25,.27):vec3(.09,.11,.12);float line=min(abs(fract(p.x*.7)-.5),abs(fract(p.z*.7)-.5));c*=.6+.4*smoothstep(.008,.025,line);}
 if(id==2.){c=vec3(.52,.58,.60);vec2 tile=abs(fract(p.xy*.8)-.5);c*=.55+.45*smoothstep(.005,.025,min(tile.x,tile.y));}
 if(id==3.){c=vec3(.39,.42,.44);vec3 q=p-vec3(2.25+.42*cos(cycle),.58+.16*sin(cycle*2.),-.25);q.xz=turn(.32+.12*sin(cycle))*q.xz;vec2 uv=abs(q.x)>abs(q.z)?q.zy:q.xy;uv*=3.5;uv.y-=.02;float h=dot(uv,uv)-.23;float heart=h*h*h-uv.x*uv.x*uv.y*uv.y*uv.y;c=mix(c,vec3(.67,.23,.39),1.-smoothstep(-.005,.005,heart));}
 if(id==4.){c=family==3?vec3(.46,.32,.18):family==6?vec3(.34,.3,.25):family==7?vec3(.22,.29,.2):vec3(.23,.21,.20);vec2 brick=vec2(p.x+floor(p.y*3.)*.3,p.y)*vec2(2,3);c*=.7+.3*smoothstep(.01,.035,min(abs(fract(brick).x-.5),abs(fract(brick).y-.5)));}
 if(id==5.)c=vec3(.72,.40,.10);
 if(id==6.)c=vec3(.08,.38,.53);
 if(id==8.)c=vec3(.23,.20,.13);
 if(id==9.)c=vec3(.075,.11,.10);
 if(id==10.)c=vec3(.12,.16,.19);
 if(id==11.){c=vec3(.075,.12,.15);vec2 grid=abs(fract(p.xy*vec2(3,4))-.5);if(grid.x<.15&&grid.y<.12)c+=vec3(.04,.13,.16);}
 if(id==12.)c=vec3(.48,.10,.065);
 if(id==13.)c=vec3(.22,.27,.17);
 return c*(.88+.12*noise(p*35.));
}
void portal(inout vec3 scene,vec3 ro,vec3 rd,vec3 color,vec2 center,float offset){
 float distance=(-2.93-ro.z)/rd.z;if(distance<0.)return;vec3 hit=ro+rd*distance;
 vec2 q=(hit.xy-center)/vec2(.62,1.12);float r=length(q),a=atan(q.y,q.x),o=opening(offset);
 if(o<.001)return;
 float wave=.015*sin(a*17.-cycle*6.)+.01*sin(a*31.+cycle*8.);float edge=abs(r-o+wave);
 float rim=exp(-edge*55.)*2.4+exp(-edge*11.)*.28+exp(-edge*4.)*.065;
 float inner=1.-smoothstep(o-.02,o,r);
 vec2 uv=q/max(o,.08);float tunnel=pow(max(0.,1.-length(uv)),.6);float ripple=.5+.5*sin(28.*length(uv)-cycle*4.+sin(a*5.)*1.3);
 vec3 view=mix(color*.015,vec3(.004,.009,.018),tunnel);view+=color*.08*ripple*pow(1.-abs(length(uv)-.65),3.);
 float depth=1./max(.05,length(uv));float doors=pow(max(0.,cos(depth*4.-cycle*2.)),28.);view+=color*doors*.14*(1.-tunnel*.5);
 view+=color*.16*pow(max(0.,cos(a*4.+.2*sin(cycle))),35.)*(1.-tunnel);
 float streak=pow(max(0.,cos(a*22.+cycle*2.)),18.)*exp(-abs(r-o-.08)*8.)*.08;
 scene=mix(scene,view,inner)+color*(rim+streak)*min(1.,o*8.);
}
float shadow(vec3 p,vec3 light){vec3 rd=normalize(light-p);float maximum=length(light-p),distance=.04,result=1.;for(int i=0;i<24;i++){float h=map(p+rd*distance).x;result=min(result,12.*h/distance);distance+=clamp(h,.035,.5);if(h<.002||distance>maximum)break;}return clamp(result,.15,1.);}
vec3 particleGlow(vec3 ro,vec3 rd){
 vec3 sum=vec3(0);vec3 color=family==0?vec3(.15,.55,1.):family==5?vec3(.38,.63,.23):family==7?vec3(.17,.9,.65):vec3(1.,.5,.17);
 for(int i=0;i<22;i++){
  float seed=float(i);vec3 p=vec3(-4.+hash(vec3(seed,4,7))*10.,.2+hash(vec3(seed,8,2))*3.,-2.+hash(vec3(seed,9,8))*6.);
  p+=vec3(.22*cos(cycle+seed),.19*sin(cycle+seed*2.),.18*cos(cycle*2.+seed));vec3 delta=p-ro;float along=dot(delta,rd);float d=length(delta-rd*along);float radius=.01+.008*hash(vec3(seed));sum+=color*.34*exp(-d*d/(radius*radius))*smoothstep(0.,1.,along);
 }
 return sum;
}
void main(){
 cycle=seconds/12.*PI*2.;vec2 uv=(gl_FragCoord.xy-.5*resolution)/resolution.y;
 vec3 ro=vec3(.2+.07*sin(cycle),1.85+.025*cos(cycle),6.3);vec3 target=vec3(.7,1.48,-1.);vec3 forward=normalize(target-ro),right=normalize(cross(forward,vec3(0,1,0))),up=cross(right,forward);vec3 rd=normalize(uv.x*right+uv.y*up+forward*1.55);
 vec3 sky=family==3?vec3(.12,.16,.20):family==6?vec3(.10,.13,.14):vec3(.018,.032,.055);vec3 color=sky;float d=0.;vec2 hit;
 for(int i=0;i<85;i++){vec3 p=ro+rd*d;hit=map(p);if(hit.x<.002||d>30.)break;d+=max(hit.x*.85,.002);}
 if(d<30.){
  vec3 p=ro+rd*d,n=normalAt(p);vec3 albedo=baseColor(p,hit.y);vec3 lpos=vec3(-2,5,3),ld=normalize(lpos-p);float diffuse=max(0.,dot(n,ld));vec3 warm=family==3||family==6||family==9?vec3(1.,.75,.45):vec3(.78,.89,1.);
  vec3 point=normalize(vec3(3,2,1)-p);vec3 fill=family==0?vec3(.12,.42,.72):family==5?vec3(.22,.42,.14):family==7?vec3(.17,.53,.39):vec3(.46,.22,.10);
  float ao=1.;for(int i=1;i<=3;i++){float h=.1*float(i);ao-=max(0.,h-map(p+n*h).x)*.32;}
  float spec=pow(max(0.,dot(n,normalize(ld-rd))),hit.y==5.?76.:38.);float fres=pow(1.-max(0.,dot(n,-rd)),3.);
  float shade=shadow(p+n*.012,lpos);color=albedo*(vec3(.07,.10,.14)*ao+warm*diffuse*.85*shade+fill*max(0.,dot(n,point))*.45)+warm*spec*(hit.y==5.?1.1:.20)*shade+fill*fres*.12;
  if(hit.y==6.)color+=vec3(.03,.19,.3)*(.8+.2*sin(cycle*2.));
  if(family==7&&hit.y==12.)color+=vec3(.4,.025,.015);
  if(family==0){float blue=exp(-length(p-vec3(1.2,1.55,-2.7))*1.1)*opening(0.);float orange=exp(-length(p-vec3(3.5,1.55,-2.7))*1.1)*opening(.65);color+=albedo*(blue*vec3(.1,.5,1.)+orange*vec3(1.,.28,.035))*1.2;}
  color=mix(color,sky,1.-exp(-d*d*.002));
 }
 if(family==0){portal(color,ro,rd,vec3(.06,.45,1.),vec2(1.15,1.55),0.);portal(color,ro,rd,vec3(1.,.30,.035),vec2(3.65,1.55),.78);}
 if(family==1){float a=atan(uv.y-.03,uv.x-.28);color+=vec3(.4,.17,.02)*exp(-abs(length((uv-vec2(.28,.03))*vec2(1,1.3))-.19)*90.)*(.85+.15*sin(cycle*2.));}
 if(family==5){float mist=noise(vec3(uv*4.,sin(cycle)*.7));color+=vec3(.06,.085,.045)*mist*.4;}
 color+=particleGlow(ro,rd);
 color*=1.-.27*pow(length(uv)*.65,1.4);color=vec3(1.)-exp(-color*1.55);color=pow(max(color,0.),vec3(.4545));
 fragColor=vec4(color,1.);
}
