#version 300 es
precision highp float;
uniform vec2 R; uniform float T,A,B,C; uniform int S; uniform sampler2D M; out vec4 O;
float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec2 h2(vec2 p){return vec2(h1(p),h1(p+71.7));}
vec3 h3(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.xxy+p.yxx)*p.zyx);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+1.),f.x),f.y);}
float n3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 #define H(a) h3(i+a).x
 return mix(mix(mix(H(vec3(0)),H(vec3(1,0,0)),f.x),mix(H(vec3(0,1,0)),H(vec3(1,1,0)),f.x),f.y),mix(mix(H(vec3(0,0,1)),H(vec3(1,0,1)),f.x),mix(H(vec3(0,1,1)),H(vec3(1)),f.x),f.y),f.z);}
float f2(vec2 p){float a=.5,s=0.;for(int i=0;i<6;i++){s+=a*n2(p);p=mat2(1.6,1.2,-1.2,1.6)*p+3.1;a*=.5;}return s;}
float f3(vec3 p){float a=.5,s=0.;for(int i=0;i<6;i++){s+=a*n3(p);p=p*2.03+1.7;a*=.5;}return s;}
vec3 stars(vec2 p,float amt){vec3 c=vec3(0);for(int k=0;k<3;k++){float g=k==0?16.:k==1?34.:70.;vec2 q=p*g+float(k)*19.,i=floor(q),f=fract(q);vec2 o=.2+.6*h2(i);float r=h1(i+5.),d=length(f-o);
  float on=smoothstep(1.-amt*(k==0?.35:.55),1.,r);float tw=.7+.3*sin(T*(2.+r*5.)+r*40.);
  float sz=k==0?.05:.075;c+=on*tw*(exp(-d*d/(sz*sz))*1.5+(k==0?exp(-d*9.)*.35:0.))*mix(vec3(.72,.83,1),vec3(1,.88,.7),h1(i+9.));}return c;}
vec3 milky(vec2 p){float a=.95;vec2 q=mat2(cos(a),-sin(a),sin(a),cos(a))*p;q.y+=.05*sin(q.x*3.)+.09*(f2(q*3.)-.5);
 float band=exp(-q.y*q.y*26.),core=exp(-q.y*q.y*110.)*(.55+.45*exp(-q.x*q.x*3.));float cl=f2(q*vec2(4.5,7.)+2.),du=smoothstep(.42,.72,f2(q*vec2(5.,11.)+8.))*exp(-q.y*q.y*150.);
 vec3 c=band*cl*vec3(.20,.27,.50)+core*cl*vec3(.95,.72,.55)*.8+band*pow(f2(q*9.),3.)*vec3(.6,.35,.55)*.6;c*=1.-.8*du;
 return c+stars(q*1.9+3.,1.)*band*.7;}
float crater(vec3 p){vec3 i=floor(p),f=fract(p);float h=0.;for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)for(int z=-1;z<=1;z++){vec3 g=vec3(x,y,z),r=h3(i+g);float rad=.07+.42*r.x*r.x*r.x*r.x;float d=length(g+.15+.7*r-f)/rad;
  if(d<1.6)h+=rad*((d<1.?(d*d-1.)*.7:0.)+.35*exp(-pow((d-1.)*4.,2.)));}return h;}
float mh(vec3 n){return crater(n*4.+4.)*.10+crater(n*9.+1.)*.075+crater(n*19.)*.045+f3(n*7.)*.05+f3(n*24.)*.012;}
// mers lunaires de la face visible (x, y, rayon), placées à peu près comme les vraies
const vec3 MER[14]=vec3[14](vec3(-.28,.52,.29),vec3(.26,.45,.19),vec3(.44,.16,.21),vec3(.79,.29,.095),vec3(.71,-.07,.14),vec3(.52,-.26,.10),vec3(-.66,.30,.25),vec3(-.64,.02,.24),vec3(-.24,-.33,.19),vec3(-.57,-.40,.12),vec3(.05,.20,.10),vec3(-.36,-.05,.17),vec3(.30,.30,.12),vec3(.02,.83,.07));
float mers(vec3 n){vec2 w=n.xy+.15*(vec2(f3(n*3.5),f3(n*3.5+9.))-.5)*2.+.06*(vec2(f3(n*13.),f3(n*13.+5.))-.5)*2.;float m=0.;for(int i=0;i<14;i++){vec2 d=w-MER[i].xy;if(i==13)d.x*=.18;m=max(m,smoothstep(1.24,.66,length(d)/MER[i].z));}return m*step(0.,n.z);}
float rais(vec3 n,vec2 c,float len,float k){vec2 d=n.xy-c;float r=length(d),a=atan(d.y,d.x);float s=pow(n2(vec2(a*k,c.x*31.)),2.6)*1.9+pow(n2(vec2(a*k*2.7,c.y*17.)),3.)*.9;return s*exp(-r/len)*smoothstep(.02,.07,r)*(.6+.8*f3(n*16.))+exp(-r*r/(.0011*(1.+len)))*.9;}
// Lune : xyz couleur, w opacité ; dis = avancée de la dissolution
vec4 moon(vec2 q,float dis){float r=length(q);if(r>1.02)return vec4(0);vec3 n=vec3(q,sqrt(max(0.,1.-r*r)));float ry=-.10+T*.006,rz=.16;n.xy=mat2(cos(rz),-sin(rz),sin(rz),cos(rz))*n.xy;vec3 L=normalize(vec3(-.42,.32,.90));L.xy=mat2(cos(rz),-sin(rz),sin(rz),cos(rz))*L.xy;
 mat2 Y=mat2(cos(ry),-sin(ry),sin(ry),cos(ry));n.xz=Y*n.xz;L.xz=Y*L.xz;
 float e=.006,h=mh(n),m=mers(n);vec3 g=vec3(mh(n+vec3(e,0,0))-h,mh(n+vec3(0,e,0))-h,mh(n+vec3(0,0,e))-h)/e;vec3 N=normalize(n-(g-dot(g,n)*n)*mix(.62,.26,m));
 float l=pow(max(0.,dot(N,L)),.85);float ra=rais(n,vec2(-.14,-.66),.42,4.5)+.7*rais(n,vec2(-.33,.17),.13,3.5)+.55*rais(n,vec2(-.60,.14),.08,3.)+.6*rais(n,vec2(-.66,.40),.06,3.)+.4*rais(n,vec2(.62,.44),.07,3.);
 vec3 c=mix(vec3(.74,.67,.55)*(.55+.75*f3(n*6.)),vec3(.120,.117,.122)*(.35+1.3*f3(n*4.5+3.)),m*.94);c*=.86+.28*f3(n*28.);c+=vec3(.52,.48,.40)*min(ra,1.3)*mix(1.,.42,m);c*=l*1.12+.02;
 float v=.6*(q.x*.5+.5)+.4*f3(n*6.),d=v-dis,al=smoothstep(0.,.012,d);c+=vec3(1.,.62,.28)*2.2*exp(-max(d,0.)*38.)*step(.001,dis);
 return vec4(c,al*smoothstep(1.005,.99,r));}
vec3 sky0(vec2 p,float lit,vec2 mp){vec3 c=mix(vec3(.05,.10,.21),vec3(.008,.016,.05),smoothstep(-.25,.85,p.y));c=mix(c*.42,c,lit);float d=length(p-mp);
 c+=lit*(vec3(.36,.44,.62)*exp(-d*3.6)*.75+vec3(.9,.8,.6)*exp(-max(d-.25,0.)*13.)*.3);
 float cl=smoothstep(.48,.85,f2(vec2(p.x*2.2+T*.03,p.y*6.)+2.))*smoothstep(.55,-.1,p.y);c+=cl*mix(vec3(.012,.018,.035),vec3(.13,.15,.2),lit)*(1.+exp(-d*4.)*1.6*lit);return c;}
vec2 wav(vec2 q,float t){vec2 g=vec2(0);float a=1.,f=1.;for(int i=0;i<6;i++){float an=float(i)*2.4+.6;vec2 d=vec2(cos(an),sin(an));float ph=dot(q,d)*f+t*(1.1+.35*float(i))+n2(q*f*.35+float(i))*4.;g+=d*cos(ph)*a*f*.5;f*=1.75;a*=.52;}return g;}
void seaRay(vec2 p,float hy,float t,float amp,out vec3 rd,out vec3 rf,out float dist,out vec3 N){rd=normalize(vec3(p.x,p.y-hy,1.15));dist=1./max(-rd.y,.0015);vec2 q=rd.xz*dist;vec2 g=wav(q*1.5,t)*amp/(1.+dist*.10);N=normalize(vec3(-g.x,1.,-g.y));rf=reflect(rd,N);rf.y=abs(rf.y);}
vec3 tone(vec3 c){c=c*(2.51*c+.03)/(c*(2.43*c+.59)+.14);return pow(clamp(c,0.,1.),vec3(.4545));}
vec3 nuit(vec2 p){ // 0 : Lune sur la mer. A dissolution, B lumière restante
 vec2 mp=vec2(0,.31);float hy=-.20;vec3 c;
 if(p.y>hy){c=sky0(p,B,mp)+stars(p,mix(.95,.35,B))*smoothstep(hy,.2,p.y)*(1.-B*exp(-length(p-mp)*2.));vec4 m=moon((p-mp)/.27,A);c=mix(c,m.rgb*1.15,m.a);}
 else{vec3 rd,rf,N;float d;seaRay(p,hy,T,.16,rd,rf,d,N);vec2 sp=vec2(rf.x/rf.z*1.15,hy+rf.y/max(rf.z,.1)*1.15);vec3 sk=sky0(vec2(sp.x,min(sp.y,.8)),B,mp);float fr=.03+.97*pow(1.-max(0.,dot(-rd,N)),5.);
  c=vec3(.004,.013,.026)*(1.+B)+sk*fr*1.15;float md=length((sp-mp)*vec2(1.,.55));c+=B*vec3(1.,.9,.68)*(smoothstep(.30,.1,md)*1.5+exp(-md*5.)*.16)*(.25+fr);
  c=mix(c,sky0(vec2(p.x,hy),B,mp),smoothstep(9.,120.,d)*.75);}
 return c;}
vec3 ciel(vec2 p){ // 1 et 5 : A voie lactée, B clarté, C Lune qui revient
 vec3 c=mix(vec3(.055,.11,.20),vec3(.006,.012,.036),smoothstep(-.35,.75,p.y));c+=B*vec3(.05,.10,.19)*(1.-.4*p.y);c+=vec3(.05,.10,.10)*exp(-abs(p.y+.26)*7.)*(.6+.4*sin(p.x*4.+T*.3))*A;
 c+=stars(p,mix(.3,1.,A));c+=milky(p-vec2(0,.25))*A*1.05;
 if(C>.001){vec2 q=(p-vec2(0,.31))/.27;c*=1.-.6*C;c+=C*vec3(.36,.44,.62)*exp(-length(q)*1.)*.8;vec4 m=moon(q,1.02*(1.-C));c=mix(c,m.rgb*1.15,m.a);}
 return c;}
vec3 jourSky(vec2 p,vec2 sp){float y=p.y+.02;vec3 c=mix(vec3(1.,.55,.27),vec3(.10,.30,.55),smoothstep(-.05,.65,y));c=mix(c,vec3(.05,.16,.38),smoothstep(.5,1.,y));float d=length(p-sp);c+=vec3(1.,.55,.2)*exp(-d*4.)*.7+vec3(1.,.85,.6)*exp(-d*22.)*1.6;
 vec2 q=vec2(p.x*1.3+T*.10,p.y*3.4);float n=f2(q+f2(q*1.7+T*.05)*.8),cl=smoothstep(.47,.8,n)*smoothstep(-.03,.12,y);vec3 cc=mix(vec3(.50,.32,.40),vec3(1.3,.80,.52),smoothstep(.75,.45,n)+exp(-d*3.)*.5);return mix(c,cc,cl*.85);}
vec3 jour(vec2 p){ // 2 : A Lune visible
 vec2 sp=vec2(.0,.12);float hy=0.;vec3 c;
 if(p.y>hy){c=jourSky(p,sp);c+=vec3(3.,2.3,1.4)*smoothstep(.058,.05,length(p-sp));vec2 q=(p-vec2(-.22,.47))/.115;vec4 m=moon(q,1.02*(1.-A));c+=A*vec3(.5,.55,.6)*exp(-length(q)*1.6)*.35;c=mix(c,m.rgb*.9+c*.35,m.a*.95);}
 else{vec3 rd,rf,N;float d;seaRay(p,hy,T*1.5,.26,rd,rf,d,N);vec2 s2=vec2(rf.x/rf.z*1.15,rf.y/max(rf.z,.1)*1.15);vec3 sk=jourSky(vec2(s2.x,min(s2.y,.8)),sp);float fr=.04+.96*pow(1.-max(0.,dot(-rd,N)),5.);
  c=mix(vec3(.006,.075,.10),vec3(.02,.19,.20),exp(-d*.25))+sk*fr*.9;float md=length((s2-sp)*vec2(1.,.6));c+=vec3(1.6,.95,.45)*(smoothstep(.13,.02,md)*1.8+exp(-md*9.)*.3)*(.2+fr);c=mix(c,jourSky(vec2(p.x,.01),sp),smoothstep(10.,140.,d)*.7);}
 return c;}
vec3 plage(vec2 p){ // 3 : vue du ciel
 float sw=.045*sin(T*1.3),sh=.30+.035*sin(p.x*5.+T*.4)+.06*(f2(vec2(p.x*3.,T*.25))-.5)-sw,d=p.y-sh;
 float gr=f2(p*60.),du=f2(vec2(p.x*3.,p.y*9.+f2(p*4.)*2.));vec3 sand=mix(vec3(.17,.17,.24),vec3(.40,.35,.35),du)*(.82+.36*gr);sand+=.10*vec3(.5,.6,.9)*smoothstep(.5,.75,f2(vec2(p.x*7.,p.y*24.+f2(p*5.)*7.)));
 float wet=smoothstep(-.20,-.02,d+sw*.6);sand=mix(sand,sand*vec3(.36,.46,.62),wet);
 vec3 sea=mix(vec3(.04,.24,.30),vec3(.006,.045,.10),smoothstep(0.,.38,d));float ca=1.-abs(2.*f2(p*9.+vec2(T*.25,-T*.35))-1.);sea+=vec3(.05,.17,.20)*pow(ca,5.)*smoothstep(.5,0.,d);
 vec3 c=mix(sand,sea,smoothstep(-.004,.03,d));float lace=f2(p*26.+vec2(0,T*.5));float fo=smoothstep(.055,0.,abs(d-.012))*smoothstep(.32,.6,lace+.18)+smoothstep(.05,0.,abs(d-.15-.02*sin(p.x*8.+T)))*smoothstep(.45,.7,lace)*.7+smoothstep(.04,0.,abs(d-.33-.02*sin(p.x*6.-T)))*smoothstep(.5,.72,lace)*.4;
 c=mix(c,vec3(.72,.86,.95),clamp(fo,0.,1.)*.9);return c*1.15;}
vec3 terre(vec2 p){ // 4 : A inclinaison, B rotation, C glace
 vec3 c=vec3(.004,.008,.022)+stars(p*mat2(.96,-.28,.28,.96),.8)+milky(p*.8+vec2(.35,-.1))*.35;vec2 e=p-vec2(0,.235);float rr=.325,r=length(e)/rr;vec3 L=normalize(vec3(-.72,.30,.62));
 float side=clamp(dot(normalize(vec3(e,.12)),L)*.8+.45,0.,1.);if(r>1.)c+=vec3(.22,.52,1.)*exp(-(r-1.)*13.)*side*1.1;
 if(r<1.004){vec3 n=vec3(e/rr,sqrt(max(0.,1.-r*r)));vec3 l=n;l.xy=mat2(cos(A),sin(A),-sin(A),cos(A))*l.xy;float la=asin(clamp(l.y,-1.,1.)),lo=atan(l.x,l.z)-B;vec2 uv=vec2(lo/6.28318+.5,la/3.14159+.5);
  vec3 s=vec3(cos(la)*cos(lo),l.y,cos(la)*sin(lo));float det=f3(s*7.),fine=f3(s*22.);float m=textureLod(M,uv+vec2(fine-.5,det-.5)*.008,0.).r;float land=smoothstep(.42,.56,m+(fine-.5)*.35);
  float al=abs(la)*57.3;vec3 g=mix(vec3(.05,.17,.05),vec3(.55,.40,.20),smoothstep(9.,20.,al+det*14.-7.)*smoothstep(42.,28.,al+det*10.-5.));g=mix(g,vec3(.17,.23,.10),smoothstep(38.,55.,al));g*=.6+.8*fine;
  float sh=smoothstep(.0,.42,m);vec3 oc=mix(vec3(.006,.045,.15),vec3(.02,.20,.30),sh*.7);vec3 alb=mix(oc,g,land);float ice=smoothstep(C-3.,C+3.,al+(det-.5)*26.)*mix(.55,1.,max(land,smoothstep(C+6.,C+14.,al)));alb=mix(alb,vec3(.85,.91,.97),ice);
  vec3 cs=s;float ct=B*.25;cs.xz=mat2(cos(ct),-sin(ct),sin(ct),cos(ct))*cs.xz;float cl=smoothstep(.50,.74,f3(cs*vec3(3.2,5.2,3.2)+f3(cs*5.)*1.3));
  float df=dot(n,L),li=smoothstep(-.12,.95,df)*1.75;vec3 k=alb*li;vec3 hv=normalize(L+vec3(0,0,1));k+=(1.-land)*(1.-ice)*pow(max(0.,dot(n,hv)),55.)*vec3(1.,.85,.6)*.8;k=mix(k,vec3(1.)*li*.95,cl*.85);
  k+=vec3(1.,.42,.15)*exp(-pow(df*9.,2.))*.035;float ri=pow(1.-n.z,2.6);k+=vec3(.20,.50,1.)*ri*side*1.4;k+=vec3(.004,.008,.02);c=mix(c,k,smoothstep(1.004,.996,r));}
 return c;}
void main(){vec2 p=(gl_FragCoord.xy-.5*R)/R.x;vec3 c=S==0?nuit(p):S==1?ciel(p):S==2?jour(p):S==3?plage(p):terre(p);c*=1.-.32*dot(p*vec2(1.,.62),p*vec2(1.,.62))*1.6;c=tone(c);c+=(h1(gl_FragCoord.xy+fract(T)*61.)-.5)*.018;O=vec4(c,1);}
