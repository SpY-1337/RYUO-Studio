#version 330
uniform vec2 resolution;
uniform float seconds;
uniform int family;
uniform sampler2D earth;
out vec4 fragColor;
const float PI=3.14159265359;
float cyc;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);}
float fbm(vec2 p){float v=0.,a=.5;for(int i=0;i<5;i++){v+=a*noise(p);p=mat2(1.6,1.2,-1.2,1.6)*p+3.2;a*=.5;}return v;}
mat2 rot(float a){return mat2(cos(a),-sin(a),sin(a),cos(a));}
float box2(vec2 p,vec2 b){vec2 q=abs(p)-b;return length(max(q,0.))+min(max(q.x,q.y),0.);}
float box3(vec3 p,vec3 b){vec3 q=abs(p)-b;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.);}
float torus(vec3 p,vec2 t){return length(vec2(length(p.xz)-t.x,p.y))-t.y;}
float capsule(vec3 p,vec3 a,vec3 b,float r){vec3 pa=p-a,ba=b-a;return length(pa-ba*clamp(dot(pa,ba)/dot(ba,ba),0.,1.))-r;}
vec3 palette(float t){return .5+.5*cos(6.28318*(vec3(0.,.22,.53)+t));}
float line2(vec2 p,vec2 a,vec2 b){vec2 q=p-a,d=b-a;return length(q-d*clamp(dot(q,d)/dot(d,d),0.,1.));}
vec3 stars(vec2 uv){
 vec3 c=vec3(.003,.006,.017);
 for(int layer=0;layer<3;layer++){
  float z=float(layer)+1.;vec2 p=uv*(90./z)+vec2(.16*sin(cyc),.12*cos(cyc))*z;vec2 id=floor(p),f=fract(p)-.5;float r=hash(id+z*17.);
  float star=pow(max(0.,1.-length(f)/(.035+r*.035)),3.);star*=step(.89,r)*(.7+.3*sin(cyc+r*27.));
  c+=mix(vec3(.4,.65,1.),vec3(1.,.75,.48),r)*star*z*.6;
 }
 return c;
}
vec3 earthScene(vec2 uv){
 vec3 col=stars(uv);vec2 p=rot(-.2)*(uv-vec2(.36,-.10));float radius=.56,r=length(p);float glow=exp(-abs(r-radius)*70.);
 col+=vec3(.06,.32,.85)*glow*.65;
 if(r<radius){
  vec3 n=vec3(p/radius,sqrt(max(0.,1.-dot(p,p)/(radius*radius))));vec3 q=n;q.xz=rot(cyc)*q.xz;
  vec2 tc=vec2(atan(q.z,q.x)/(2.*PI)+.5,acos(clamp(q.y,-1.,1.))/PI);
  vec3 land=texture(earth,tc).rgb;float light=max(.0,dot(n,normalize(vec3(-.65,.45,1.))));
  float rim=pow(1.-n.z,3.);col=land*(.10+light*1.15)+vec3(.12,.42,1.)*rim*.8;
  float cloud=fbm(tc*vec2(34,20)+vec2(sin(cyc),cos(cyc))*.4);col=mix(col,vec3(.85,.94,1.)*(.2+light),smoothstep(.59,.76,cloud)*.28);
 }
 // Three satellites, with occlusion on the far half of their circular orbit.
 for(int i=0;i<3;i++){float a=cyc+float(i)*2.094;vec2 at=vec2(.36,-.1)+vec2(cos(a)*.76,sin(a)*.20+.07);float d=box2(rot(a*.2)*(uv-at),vec2(.014,.007));if(sin(a)<0.||r>radius){col+=vec3(.5,.72,1.)*exp(-max(d,0.)*400.)*.8;col+=vec3(.1,.3,.7)*exp(-abs(length(vec2((uv.x-.36)/.76,(uv.y+.03)/.20))-1.)*250.)*.07;}}
 return col;
}
vec3 holeScene(vec2 uv){
 vec2 p=uv-vec2(.30,.01);p=rot(-.16)*p;float r=length(p),a=atan(p.y,p.x);vec3 col=stars(uv+p/(r*r+.03)*.03);
 vec2 disk=vec2(p.x,p.y*4.3);float dr=length(disk),da=atan(disk.y,disk.x);
 float ring=exp(-pow((dr-.49)/.15,2.));float wisps=.45+.55*fbm(vec2(da*5.+sin(cyc)*2.,dr*30.+cos(cyc)*2.));
 col+=mix(vec3(2.5,.35,.025),vec3(1.5,1.2,.7),wisps)*ring*wisps*(.7+.3*cos(da));
 float lens=exp(-pow((length(vec2(p.x,p.y*1.1))-.255)/.013,2.));col+=vec3(1.5,.58,.12)*lens;
 float arc=exp(-pow((length(vec2(p.x*.9,(p.y-.03)*.9))-.33)/.018,2.));col+=vec3(.85,.29,.05)*arc*step(0.,p.y);
 col*=smoothstep(.222,.238,r);return col;
}
vec3 nebula(vec2 uv){vec3 c=stars(uv);for(int i=0;i<9;i++){float z=float(i)/9.;vec2 p=uv*(1.+z*2.)+vec2(.12*sin(cyc+z),.1*cos(cyc+z));float n=fbm(p*3.+z*7.);float cloud=smoothstep(.40,.78,n)*.20;c+=mix(vec3(.08,.24,.7),vec3(.72,.13,.42),z)*cloud;}return c;}
vec3 solar(vec2 uv){vec2 p=uv-vec2(.38,-.1);float r=length(p);vec3 col=stars(uv)*.3;float n=fbm(p*19.+vec2(sin(cyc),cos(cyc))*.6);float a=atan(p.y,p.x);if(r<.46)col=mix(vec3(1.2,.10,.003),vec3(2.4,.95,.08),n)*(.55+.45*sqrt(1.-r*r/.2116));float corona=exp(-abs(r-.46)*24.);col+=vec3(1.4,.25,.008)*corona*(.7+.3*sin(a*17.+cyc*2.));for(int i=0;i<5;i++){vec2 q=rot(float(i)*1.3+cyc*.08)*p;float d=abs(length((q-vec2(.43,0.))*vec2(1,1.8))-.13);col+=vec3(1.1,.21,.01)*exp(-d*180.)*smoothstep(.44,.48,r);}return col;}
vec3 warp(vec2 uv){vec2 p=uv-vec2(.35,.05);float r=length(p),a=atan(p.y,p.x);float spokes=pow(.5+.5*sin(a*87.+sin(a*13.)),42.);float streak=pow(.5+.5*cos(log(r+.03)*18.-cyc*8.),10.);vec3 c=vec3(.004,.012,.035)+vec3(.12,.38,.95)*spokes*streak*smoothstep(.03,.4,r);c+=vec3(.18,.7,1.)*exp(-r*18.);return c;}
vec3 circuits(vec2 uv,int mode){
 vec2 p=uv-vec2(.26,-.05);p.y*=1.6;p=rot(-.22)*p;vec3 col=vec3(.006,.015,.024);float chip=box2(p,vec2(.27,.20));
 col+=vec3(.04,.15,.18)*exp(-abs(chip)*95.);if(chip<0.){col+=vec3(.04,.09,.13)*smoothstep(.20,-.20,p.y);float grid=step(.94,fract(p.x*60.))*step(.94,fract(p.y*60.));col+=vec3(.13,.4,.5)*grid;}
 for(int i=0;i<24;i++){
  float f=float(i),side=mod(f,4.),row=floor(f/4.)-2.5;vec2 q=p;q=rot(side*PI/2.)*q;vec2 a=vec2(.29,row*.051),b=vec2(.43+mod(f,3.)*.05,row*.051),c=vec2(.58+mod(f,3.)*.05,row*.11),d=vec2(1.3,row*.11);
  float path=min(line2(q,a,b),min(line2(q,b,c),line2(q,c,d)));float glow=exp(-path*180.);col+=vec3(.015,.16,.21)*glow;
  float t=fract(seconds/12.*2.+hash(vec2(f,3.)));vec2 at=t<.25?mix(a,b,t*4.):t<.5?mix(b,c,(t-.25)*4.):mix(c,d,(t-.5)*2.);
  col+=mix(vec3(.05,.85,1.),vec3(.72,.18,1.),side/4.)*exp(-length(q-at)*160.)*1.5;
  col+=vec3(.08,.25,.32)*exp(-abs(length(q-c)-.012)*400.);
 }
 if(mode==7){col*=.55;for(int i=0;i<7;i++){vec2 q=p+vec2(.1*sin(cyc+float(i)),float(i)*.08-.2);float d=abs(q.y-.06*sin(q.x*8.+float(i)));col+=vec3(.2,.9,1.)*exp(-d*140.)*(.4+.6*cos(cyc*3.-q.x*15.));}}
 return col;
}
vec3 oceanData(vec2 uv){vec3 c=vec3(.003,.015,.025);vec2 p=vec2(uv.x/(uv.y+.65),1./(uv.y+.65));float z=p.y;vec2 grid=abs(fract(p*10.)-.5);float wave=.5+.5*sin(p.x*4.+cos(cyc)+p.y*2.);c+=vec3(.025,.35,.4)*exp(-min(grid.x,grid.y)*70.)*smoothstep(8.,1.,z);for(int i=0;i<18;i++){vec2 at=vec2(hash(vec2(i,8.))*2.-1.,hash(vec2(i,1.))*.8-.4);at.y+=.05*sin(cyc+float(i));c+=vec3(.05,.7,.6)*exp(-length(uv-at)*130.)*wave;}return c;}
vec3 aurora(vec2 uv){vec3 c=stars(uv)*.9;vec2 p=uv;for(int i=0;i<20;i++){float z=float(i)/20.;float band=.23+.14*sin(p.x*2.+z*3.+.25*sin(cyc))+.035*sin(p.x*13.+z*7.+cyc);float w=exp(-abs(p.y-band+z*.09)*22.);float curtain=.45+.55*fbm(vec2(p.x*14.+z*4.,cos(cyc)*.3+z));c+=mix(vec3(.03,.70,.3),vec3(.35,.08,.75),z)*w*curtain*.065;}for(int l=0;l<4;l++){float f=float(l),h=-.2-f*.06+fbm(vec2(uv.x*(3.+f),f*7.))*.13;c=mix(c,vec3(.005,.014,.022)*(1.+f*.15),smoothstep(h,h-.006,uv.y));}return c;}
vec3 deepOcean(vec2 uv){vec3 c=mix(vec3(.002,.015,.025),vec3(.005,.14,.20),smoothstep(-.5,.55,uv.y));float caust=pow(.5+.5*sin(uv.x*15.+sin(uv.y*13.+cyc)),10.);c+=vec3(.015,.15,.14)*caust*smoothstep(-.3,.55,uv.y);for(int i=0;i<35;i++){float f=float(i),z=.4+hash(vec2(f,1.))*2.;vec2 at=vec2(sin(cyc+f*.5)*(1.0/z),sin(f*8.)*.38+.025*sin(cyc*2.+f));vec2 p=(uv-at)*z;float fish=min(length(p*vec2(1.,2.7))-.018,box2(rot(.7)*vec2(abs(p.x+.028),p.y),vec2(.012,.012)));float glow=exp(-max(0.,fish)*120.);c+=mix(vec3(.03,.65,.62),vec3(.18,.25,.9),hash(vec2(f,9.)))*glow*.5;}return c;}
vec3 storm(vec2 uv){float clouds=fbm(uv*vec2(4.,7.)+vec2(.4*sin(cyc),.2*cos(cyc)));vec3 c=mix(vec3(.008,.015,.028),vec3(.11,.16,.22),clouds);float lightning=pow(max(0.,cos(cyc-2.0)),48.)*.22;c+=vec3(.3,.42,.6)*lightning*clouds;vec2 p=uv;p.x+=p.y*.13;p.y-=seconds/12.*7.;vec2 cell=floor(p*vec2(100.,12.));cell.y=mod(cell.y,84.);vec2 f=fract(p*vec2(100.,12.));c+=vec3(.12,.24,.34)*step(.82,hash(cell))*exp(-abs(f.x-.5)*70.)*smoothstep(0.,.5,f.y);return c;}
vec3 lava(vec2 uv){vec2 p=uv*5.;float n=fbm(p+vec2(.15*sin(cyc),.1*cos(cyc)));float fissure=pow(1.-abs(sin(n*20.+fbm(p*2.)*3.)),12.);vec3 c=vec3(.025,.012,.009)+vec3(1.4,.15,.002)*fissure;for(int i=0;i<24;i++){float f=float(i),t=fract(seconds/12.+hash(vec2(f,7.)));vec2 q=uv-vec2(sin(f*3.)+.06*sin(cyc+f),t-.5);c+=vec3(1.,.22,.01)*exp(-length(q)*250.)*sin(t*PI);}return c;}
vec3 winter(vec2 uv){vec3 c=mix(vec3(.025,.07,.12),vec3(.12,.22,.3),uv.y+.5);for(int layer=0;layer<4;layer++){float z=float(layer),scale=2.+z*2.;vec2 p=uv;p.x+=sin(cyc)*.015*z;float cell=floor(p.x*scale);float x=(fract(p.x*scale)-.5)/scale;float h=.18+hash(vec2(cell,z))*.27;float y=uv.y+.25+z*.07;float tree=max(abs(x)*3.+y-h,-y);float branches=abs(fract((y-h)*23.)-.5);if(tree<.0)c=mix(vec3(.012,.04,.05),vec3(.35,.47,.52),step(.40,branches))*(.4+.15*z);}for(int i=0;i<45;i++){float f=float(i),t=fract(seconds/12.+hash(vec2(f,3.)));vec2 at=vec2(sin(f*13.)+sin(cyc+f)*.025,.6-t*1.2);c+=vec3(.7,.85,.9)*exp(-length(uv-at)*(130.+hash(vec2(f,8.))*230.))*.4;}return c;}
vec3 silk(vec2 uv){vec3 c=vec3(.013,.008,.025);for(int i=0;i<8;i++){float f=float(i),y=.17*sin(uv.x*2.4+f*.27+cyc)+.04*f-.17;float d=abs(uv.y-y);float w=.032+.012*sin(uv.x*3.+cyc+f);float shade=exp(-d*d/(w*w));c+=palette(f*.09+.48)*shade*.36;c+=vec3(.4,.35,.6)*exp(-abs(d-w*.6)*230.)*.08;}return c;}
vec3 magnetic(vec2 uv){vec3 c=vec3(.008,.009,.026);for(int i=0;i<100;i++){float f=float(i),a=cyc+f*2.39996,r=.10+mod(f,17.)*.028;vec3 p=vec3(cos(a)*r,sin(a)*r*.60,sin(a+f)*r);p.xz=rot(.3*sin(cyc))*p.xz;vec2 at=p.xy+vec2(.28,0.);float z=1.+p.z;float d=length((uv-at)*z);c+=mix(vec3(.04,.45,1.),vec3(.8,.15,.65),mod(f,7.)/7.)*exp(-d*250.)*.7;}return c;}
vec3 arcade(vec2 uv){vec2 p=floor((uv+1.)*260.)/260.;vec3 c=stars(p);for(int l=0;l<3;l++){float z=float(l),cell=floor(p.x*(8.+z*2.));float h=hash(vec2(cell,z))*.30-.2-z*.08;if(uv.y<h)c=vec3(.025+z*.01,.04,.12+z*.015);float win=step(.6,fract(p.x*150.))*step(.6,fract(p.y*150.))*step(.7,hash(floor(p*150.)));c+=vec3(.12,.28,.8)*win*step(uv.y,h)*.3;}for(int i=0;i<5;i++){float f=float(i),x=sin(cyc+f)*1.1,y=.2+sin(cyc+f*3.)*.18;vec2 q=p-vec2(x,y);float ship=min(box2(q,vec2(.045,.01)),box2(q-vec2(0,.014),vec2(.015,.01)));c+=palette(f*.18)*step(ship,0.);vec2 b=q-vec2(fract(seconds/12.*4.+f)*.6,.0);c+=vec3(.5,.85,1.)*step(box2(b,vec2(.025,.002)),0.);}return c;}

vec2 closest(vec2 a,vec2 b){return a.x<b.x?a:b;}
vec2 mapScene(vec3 p){
 vec2 r=vec2(p.y+1.,1.);
 if(family==6||family==14){
  vec3 q=p;vec2 id=floor((q.xz+.625)/1.25);q.xz=mod(q.xz+.625,1.25)-.625;float h=.3+hash(id)*3.5;
  if(abs(id.x)>=1.)r=closest(r,vec2(box3(q-vec3(0,h*.5-1.,0),vec3(.44,h*.5,.44)),family==6?3.:4.));
 }else if(family==8||family==10||family==12){
  vec3 q=p-vec3(1.,.15,-1.);q.xz=rot(sin(cyc)*.15)*q.xz;
  for(int i=0;i<3;i++){vec3 a=q;a.xy=rot(float(i)*PI/3.+cyc)*a.xy;a.yz=rot(.6+float(i)) *a.yz;r=closest(r,vec2(torus(a,vec2(1.0+float(i)*.13,.045)),2.+float(i)));}
  if(family!=12)r=closest(r,vec2(length(q)-.38,6.));
  if(family==12){vec3 ship=p-vec3(1.,.15,.2+.8*sin(cyc));r=closest(r,vec2(capsule(ship,vec3(0,0,-.5),vec3(0,0,.5),.16),8.));r=closest(r,vec2(box3(ship-vec3(0,0,-.15),vec3(.65,.035,.22)),3.));r=closest(r,vec2(length(ship-vec3(0,0,.58))-.08,6.));r=closest(r,vec2(box3(p-vec3(1,-.85,-2),vec3(2.,.1,1.2)),3.));}
 }else if(family==11){
  vec3 q=p-vec3(1.,.0,-1.);q.xz=rot(cyc)*q.xz;r=closest(r,vec2(max(box3(q,vec3(.55)),p.y-(.2+.5*sin(cyc))),7.));r=closest(r,vec2(box3(p-vec3(1,-.85,-1),vec3(1.4,.1,1.2)),3.));
 }else if(family==13){
  for(int i=0;i<2;i++){float f=float(i);vec3 a=vec3(-.6+f*3.,-.85,-1.3),b=a+vec3(.25*sin(cyc+f),1.0,.0),c=b+vec3(.6*cos(cyc+f),.2+sin(cyc+f)*.25,.4);r=closest(r,vec2(capsule(p,a,b,.13),3.));r=closest(r,vec2(capsule(p,b,c,.10),5.));r=closest(r,vec2(length(p-b)-.20,5.));r=closest(r,vec2(box3(p-c,vec3(.16,.07,.20)),3.));}r=closest(r,vec2(box3(p-vec3(.8,-.6,-1),vec3(.6,.2,.45)),3.));
 }else if(family==20){
  vec3 q=p-vec3(1.,0.,-1.);q.xy=rot(.4)*q.xy;q.xz=rot(cyc)*q.xz;float ribbon=torus(q,vec2(.9,.18));q.yz=rot(PI/2.)*q.yz;r=closest(r,vec2(min(ribbon,torus(q,vec2(.9,.18))),8.));
 }else if(family==22){
  vec3 q=p;q.xy=rot(p.z*.35+cyc)*q.xy;float prism=max(abs(q.x)*.866+q.y*.5,-q.y)-1.25;r=vec2(max(abs(prism)-.035,abs(mod(p.z+seconds*1.5,.9)-.45)-.045),9.);
 }else if(family==24){
  r=closest(r,vec2(box3(p-vec3(0,1.,-4),vec3(5.,2.0,.1)),3.));r=closest(r,vec2(box3(p-vec3(-2.8,.8,0),vec3(.1,1.8,4.)),3.));r=closest(r,vec2(box3(p-vec3(3.0,.8,0),vec3(.1,1.8,4.)),3.));
  vec3 q=p-vec3(1,.0,-1.3);q.xz=rot(cyc)*q.xz;q.xy=rot(.3)*q.xy;float cube=box3(q,vec3(.6));float inset=box3(q,vec3(.48,.48,.9));r=closest(r,vec2(max(cube,-inset),5.));
 }else if(family==25){
  r=closest(r,vec2(box3(p-vec3(0,1.,-3.5),vec3(5,2.,.12)),3.));r=closest(r,vec2(box3(p-vec3(-3,1.,0),vec3(.12,2.,4)),3.));
  vec3 q=p-vec3(.6+.35*cos(cyc),-.1+.28*sin(cyc),-1.0);q.xy=rot(cyc)*q.xy;q.xz=rot(sin(cyc)*.7)*q.xz;r=closest(r,vec2(box3(q,vec3(.27)),5.));
 }else if(family==26){
  vec2 cell=floor((p.xz+.3)/.6);
  for(int ix=-1;ix<=1;ix++)for(int iz=-1;iz<=1;iz++){vec2 id=cell+vec2(ix,iz);vec3 q=p-vec3(id.x*.6,0,id.y*.6);float h=floor((.5+.25*sin(id.x*.3)+.25*cos(id.y*.3))*4.)*.24-.7;r=closest(r,vec2(box3(q-vec3(0,h-.5,0),vec3(.30,.5,.30)),10.));if(mod(id.x,4.)==0.&&mod(id.y,4.)==0.){r=closest(r,vec2(box3(q-vec3(0,h+.18,0),vec3(.055,.18,.055)),5.));r=closest(r,vec2(box3(q-vec3(0,h+.48,0),vec3(.21,.22,.21)),10.));}}
  vec3 at=vec3(1.+sin(cyc)*.4,.15,-1.1),v=p-at;r=closest(r,vec2(box3(v,vec3(.12,.22,.11)),5.));r=closest(r,vec2(box3(v-vec3(0,.35,0),vec3(.16)),3.));
 }else if(family==28){
  vec3 q=p;q.z+=seconds;float tunnel=abs(length(q.xy-vec2(0,1.))-3.)-.04;r=closest(r,vec2(tunnel,3.));
  r=closest(r,vec2(box3(p-vec3(1.,-.65,-1.5),vec3(.45,.18,.8)),5.));r=closest(r,vec2(box3(p-vec3(1.,-.40,-1.65),vec3(.32,.18,.35)),8.));
 }else if(family==29){
  r=closest(r,vec2(box3(p-vec3(.8,-.6,-1.1),vec3(.7,.26,.4)),8.));r=closest(r,vec2(box3(p-vec3(.8,.1,-1.1),vec3(.06,.5,.025)),8.));r=closest(r,vec2(box3(p-vec3(.8,-.1,-1.1),vec3(.25,.035,.05)),5.));r=closest(r,vec2(box3(p-vec3(.8,.65,-1.1),vec3(.11,.16,.06)),3.));
 }
 return r;
}
vec3 matColor(vec3 p,float id){
 if(id<1.5)return vec3(.025,.035,.05);
 if(id<2.5)return vec3(.03,.55,.85);
 if(id<3.5)return vec3(.12,.17,.22);
 if(id<4.5){float windows=step(.38,fract(p.y*7.))*step(.55,fract((p.x+p.z)*8.));return mix(vec3(.025,.02,.065),mix(vec3(.1,.5,.8),vec3(.8,.08,.38),hash(floor(p.xz))),windows*.85);}
 if(id<5.5)return vec3(.7,.24,.055);
 if(id<6.5)return family==10?vec3(.02,1.2,.38):vec3(.15,.35,1.);
 if(id<7.5)return vec3(.035,.48,.68);
 if(id<8.5)return vec3(.35,.43,.52);
 if(id<9.5)return palette(p.z*.15+cyc/(2.*PI));
 return mix(vec3(.25,.13,.055),vec3(.08,.34,.13),step(-.55,p.y));
}
vec3 room(vec2 uv){
 vec3 ro=vec3(-.25+sin(cyc)*.10,.85,4.1);vec3 target=vec3(.55,.0,-1.);vec3 fw=normalize(target-ro),rt=normalize(cross(fw,vec3(0,1,0))),up=cross(rt,fw);vec3 rd=normalize(fw*1.5+rt*uv.x+up*uv.y);
 vec3 col=family==12?stars(uv):vec3(.007,.012,.025);float d=0.;vec2 hit;bool found=false;
 for(int i=0;i<110;i++){hit=mapScene(ro+rd*d);if(hit.x<.002){found=true;break;}if(d>22.)break;d+=hit.x*.8;}
 if(found&&d<22.){
  vec3 p=ro+rd*d;vec2 e=vec2(.002,0);vec3 n=normalize(vec3(mapScene(p+e.xyy).x-mapScene(p-e.xyy).x,mapScene(p+e.yxy).x-mapScene(p-e.yxy).x,mapScene(p+e.yyx).x-mapScene(p-e.yyx).x));
  vec3 light=normalize(vec3(-.6,1.2,1.));float diffuse=max(0.,dot(n,light)),rim=pow(1.-max(0.,dot(n,-rd)),3.);vec3 base=matColor(p,hit.y);
  col=base*(.25+diffuse*.95)+vec3(.05,.12,.18)*rim;float spec=pow(max(0.,dot(reflect(-light,n),-rd)),32.);col+=vec3(.7,.8,1.)*spec*.45;
  if(hit.y>7.5&&hit.y<8.5){vec3 v=reflect(rd,n);float strip=pow(.5+.5*cos(v.y*9.+v.z*3.),18.);col=mix(col,vec3(.15,.23,.33)+vec3(.7,.85,1.)*strip,.75)+vec3(.35,.10,.23)*pow(max(0.,v.x),4.);}
  if(hit.y>5.5&&hit.y<6.5)col+=base*1.2;
  if(family==6){vec2 f=abs(fract(p.xz*3.)-.5);col+=vec3(.01,.65,.4)*exp(-min(f.x,f.y)*90.)*.8;col+=vec3(.1,.35,.5)*pow(max(0.,cos(p.y*22.+cyc*2.)),30.)*.6;}
  if(family==11){float scan=exp(-pow((p.y-.2-.6*sin(cyc))/.035,2.));col+=vec3(.04,1.,1.4)*scan;col*=.6+.4*step(.45,fract(p.y*60.));}
  if(family==14){float wet=pow(.5+.5*sin(p.z*8.+cyc),18.);col+=vec3(.20,.08,.40)*wet*max(0.,n.y);if(n.y>.5){col+=vec3(.04,.18,.3)*exp(-abs(abs(p.x)-.58)*15.);col+=vec3(.45,.025,.28)*exp(-abs(p.x+1.4)*3.)*pow(.5+.5*cos(p.z*3.+cyc),4.);}}
  if(family==25&&abs(p.z+3.38)<.03){
   for(int k=0;k<2;k++){vec2 q=p.xy-vec2(k==0?-1.0:1.8,.25);float opening=smoothstep(-.85,.35,sin(cyc+float(k)*PI));float r=length(q/vec2(.57,.91));vec3 tint=k==0?vec3(.03,.48,1.8):vec3(1.6,.36,.015);float border=exp(-abs(r-opening)*55.);col+=tint*border*(.8+.2*sin(atan(q.y,q.x)*35.-cyc*5.));if(r<opening-.035)col=nebula(q*.35+float(k))*.55+vec3(.03,.07,.1);}
  }
  if(family==28){float stripe=exp(-abs(mod(p.z+seconds*2.,1.5)-.75)*35.);col+=vec3(.03,.4,.8)*stripe;}
  if(family==29&&hit.y>7.5&&p.y>-.3)col+=vec3(.8,.11,.005)*max(0.,sin(cyc))*0.3;
  col=mix(col,vec3(.005,.01,.022),1.-exp(-d*.055));
 }
 if(family==14)col+=storm(uv)*.12;
 return col;
}
void main(){
 cyc=seconds/12.*2.*PI;vec2 uv=(gl_FragCoord.xy-resolution*.5)/resolution.y;vec3 c;
 if(family==0)c=earthScene(uv);else if(family==1)c=holeScene(uv);else if(family==2)c=nebula(uv);else if(family==3)c=solar(uv);else if(family==4)c=warp(uv);
 else if(family==5||family==7)c=circuits(uv,family);else if(family==9)c=oceanData(uv);else if(family==15)c=deepOcean(uv);else if(family==16)c=aurora(uv);else if(family==17)c=storm(uv);else if(family==18)c=lava(uv);else if(family==19)c=winter(uv);else if(family==21)c=silk(uv);else if(family==23)c=magnetic(uv);else if(family==27)c=arcade(uv);else c=room(uv);
 float vignette=1.-.25*pow(length(uv*vec2(.65,1.)),1.5);c*=max(.55,vignette);
 c=vec3(1.)-exp(-max(c,vec3(0.))*1.35);c=pow(c,vec3(.88));fragColor=vec4(c,1.);
}
