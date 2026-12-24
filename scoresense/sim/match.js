// The match: two teams keep their shape, pass, press, attack and defend; the listed events are then played out for real.
var GAME=(function(){
const MO_=typeof MO!='undefined'?MO:require('./motion.js'),{wrap,Mover,DB,carry,joint}=MO_;
const rn=(a,b)=>a+Math.random()*(b-a),pick=a=>a[Math.floor(Math.random()*a.length)],cl=(v,a,b)=>v<a?a:v>b?b:v,H=Math.hypot,at=Math.atan2,PI=Math.PI;
// keeper, right back, two centre backs, left back, holding, two midfielders, right wing, striker, left wing
const SL=[[.02,0],[.25,.74],[.17,.25],[.17,-.25],[.25,-.74],[.33,.02],[.44,.36],[.44,-.38],[.66,.74],[.70,0],[.66,-.74]],NUM=[1,2,5,6,3,4,8,10,7,9,11],R=.112;
const REACH=[[1.15,.27,1.45],[1.58,.33,1.42],[1.98,.40,1.29],[2.31,.47,1.14],[2.60,.53,.93],[2.86,.60,.68]];
function reach(L){let i=0;while(i<4&&L>REACH[i+1][0])i++;const a=REACH[i],b=REACH[i+1],u=cl((L-a[0])/(b[0]-a[0]),0,1);return[a[1]+(b[1]-a[1])*u,a[2]+(b[2]-a[2])*u]}
function create(o){
const G={P:[[],[]],B:{x:0,y:R,z:0,st:'feet',vx:0,vz:0,p:null,tt:0},own:0,clock:0,half:1,run:false,sc:[0,0],i:0,ev:o.events,fade:0,view:'tv',focus:null,done:false,time:0,nets:[null,null],snap:true,st:o.stats||null};
const P=G.P,B=G.B,on=o.on||{},A=s=>(s?-1:1)*(G.half==1?1:-1),K=n=>DB.list.find(e=>e.n==n),name=s=>o.names[s];
for(const s of[0,1])for(let i=0;i<11;i++)P[s].push({s,i,num:NUM[i],slot:SL[i],M:new Mover({x:0,z:0}),ph:rn(0,9),still:true,go:null,left:i==4||i==10||(i==7&&Math.random()<.5),top:rn(5.9,6.6)});
G.ref={M:new Mover({x:-6,z:-8}),ref:true,still:true,go:null,ph:0};G.all=[...P[0],...P[1],G.ref];for(const p of G.all)p.M.look=B;
const all=[...P[0],...P[1]],dist=(p,x,z)=>H(p.M.x-x,p.M.z-z),near=(s,x,z,no,keep)=>P[s].filter(p=>(p.i||keep)&&p!==no&&!p.M.act).sort((a,b)=>dist(a,x,z)-dist(b,x,z))[0]||P[s][5];
function place(p,x,z,yaw){const M=p.M;M.act=null;M.arms=0;M.armk=0;M.x=M.sx=x;M.z=M.sz=z;M.yaw=M.syaw=M.gyaw=yaw==null?at(B.x-x,B.z-z):yaw;M.vx=M.vz=M.ax=M.az=M.sw=0;M.gx=M.gz=0;M.or.fill(0);M.ov.fill(0);M.oh.fill(0);M.rate=1;M.lk.forEach(l=>{l.on=false;l.ox=l.oz=0});M.start(K('m_idle_neutral_01').a+Math.floor(rn(0,200)),0);p.go=null;p.still=true;p.C=null}
// ---- little scripts that run side by side
const TK=[];const run=g=>{TK.push({g,w:0});return TK[TK.length-1]};
function scripts(dt){for(const t of TK.slice()){if(typeof t.w=='number'){t.w-=dt;if(t.w>0)continue}else if(t.w&&!t.w())continue;const r=t.g.next();if(r.done)TK.splice(TK.indexOf(t),1);else t.w=r.value||0}}
const until=(f,mx)=>{const e=G.time+(mx||4);return()=>f()||G.time>e};
// ---- where everybody goes
function shape(p){const s=p.s,a=A(s),has=G.own==s,bx=(B.x*a+52.5)/105,[d,w0]=p.slot,w=w0*a;let D,z;const nz=Math.sin(G.time*.27+p.ph)*1.5,nx=Math.cos(G.time*.21+p.ph*2)*1.3;
if(!p.i){const out=has?cl((bx-.25)*17,1.2,14):cl((bx-.12)*15,1.0,11);return[-a*(52.5-out),cl(B.z*.16*(1-out/20),-3,3)]}
if(has){D=.09+d*.60+(bx-.30)*.62;z=w*31+(B.z-w*31)*.10}else{D=d*.50+bx*.55+.01;if(p.i<5)D=Math.min(D,bx-.055);else if(p.i<8)D=Math.min(D,bx+.03);z=w*20.5+B.z*.36}
D=cl(D,.045,.93);let x=a*(D*105-52.5)+nx;z=cl(z+nz,-32.5,32.5);
if(!has&&p.mark){const q=p.mark.M,gx=-a*52.5,l=H(gx-q.x,q.z)||1,mx=q.x+(gx-q.x)/l*2.4,mz=q.z-q.z/l*2.4,k=cl(1.15-H(mx-x,mz-z)/(B.x*a<-14?26:14),0,B.x*a<-14?.95:.8);x+=(mx-x)*k;z+=(mz-z)*k}
if(has&&p.run){if(G.time>p.run.t)p.run=null;else{x=p.run.x;z=p.run.z}}return[x,z]}
let mk=0;function marks(dt){mk-=dt;if(mk>0)return;mk=.3;const d=1-G.own,a=A(d),op=P[G.own].filter(q=>q.i&&q!==B.p).sort((p,q)=>(p.M.x-q.M.x)*a),fr=P[d].filter(p=>p.i&&p.i<9&&p!==G.press);P[d].forEach(p=>p.mark=null);for(const q of op){let b=null,c=11;for(const p of fr){if(p.mark)continue;const e=H(p.M.x-q.M.x,p.M.z-q.M.z);if(e<c){c=e;b=p}}if(b)b.mark=q}
G.press=B.st=='hand'||G.calm?null:P[d].filter(p=>p.i&&!p.M.act&&!p.go).sort((p,q)=>dist(p,B.x,B.z)-dist(q,B.x,B.z))[0]||null;
if(Math.random()<.10){const p=pick(P[G.own].filter(q=>q.i>5&&q!==B.p&&!q.run)),c=A(G.own);if(p)p.run={t:G.time+rn(1.4,2.4),x:cl(p.M.x+c*rn(9,15),-46,46),z:cl(p.M.z*rn(.5,1.1)+rn(-4,4),-30,30)}}}
function steer(p,x,z,v,face,tight){const M=p.M;let dx=x-M.x,dz=z-M.z,d=H(dx,dz);if(p.still){if(d<(tight?.35:1.7))v=0;else p.still=false}else if(d<(tight?.14:.45)){p.still=true;v=0}
if(v>0){v=Math.min(v,Math.max(.85,d*(tight?2.2:.95)));dx*=v/d;dz*=v/d}else dx=dz=0;
if(!tight)for(const q of all){if(q===p)continue;const ex=M.x-q.M.x,ez=M.z-q.M.z,e=H(ex,ez),r=q.s==p.s?2.6:1.55;if(e<r&&e>.01){const k=(r-e)/r*1.5;if(v>0||k>.7){dx+=ex/e*k;dz+=ez/e*k}}}
const sp=H(dx,dz);if(face==null)face=sp>1.9?at(dx,dz):at(B.x-M.x,B.z-M.z);M.want(dx,dz,face)}
function think(){for(const p of all){const M=p.M;if(M.act)continue;const nb=dist(p,B.x,B.z);M.low=p.i?p===G.press&&nb<5&&G.own!=p.s:nb<32&&G.own!=p.s&&!G.calm;
if(p.go){const g=p.go,d=dist(p,g.x,g.z);let v=g.v||4.5;if(g.T){const l=g.T-G.time;v=l>.05?cl(d/l*1.06,0,7):d*5}steer(p,g.x,g.z,v,g.face!=null?g.face:d<2.2&&!g.fast?at(B.x-M.x,B.z-M.z):null,true);continue}
if(p===B.p&&(B.st=='feet'||B.st=='glide')){const C=p.C||drift(p);M.want(Math.sin(C.d)*C.v,Math.cos(C.d)*C.v,C.d);continue}
if(p===G.press&&G.own!=p.s&&B.p){const q=B.p.M,a=A(p.s),gx=-a*52.5,l=H(gx-B.x,B.z)||1,k=1.5,d=dist(p,B.x,B.z);steer(p,B.x+(gx-B.x)/l*k,B.z-B.z/l*k,d>6?5.4:d>3?4.2:3.2,d<4?at(B.x-M.x,B.z-M.z):null);continue}
const[x,z]=shape(p),d=dist(p,x,z);let v=p.run?p.top:d>17?5.6:d>9?4.4:d>4?3.1:1.5;if(G.own!=p.s&&p.mark&&p.i<9&&B.x*A(p.s)<-14&&d>1.2)v=Math.max(v,Math.min(p.top,d*2));if(G.calm)v=Math.min(v,1.7);const back=(x-M.x)*A(p.s)<0&&G.own!=p.s&&v<2.3&&d<6;steer(p,x,z,v,back?at(B.x-M.x,B.z-M.z):null)}
const r=G.ref,M=r.M;if(!M.act){if(r.go)steer(r,r.go.x,r.go.z,r.go.v||5,null,true);else{const x=B.x*.86-Math.sign(B.x||1)*3,z=B.z*.62-9,d=H(x-M.x,z-M.z);steer(r,x,z,d>12?5:d>5?3.3:1.6)}}}
// the man on the ball looks for space
function drift(p){const M=p.M,a=A(p.s);if(!p.dr||G.time>p.dr.t){let d=a*PI/2+rn(-.7,.7);if(Math.abs(M.z)>25)d=a*PI/2-Math.sign(M.z)*a*.7*(1);p.dr={t:G.time+rn(.8,1.6),d,v:rn(1.8,3.6)}}
let sx=Math.sin(p.dr.d),sz=Math.cos(p.dr.d);const q=near(1-p.s,M.x,M.z),e=dist(q,M.x,M.z);if(e<4){const k=(4-e)/4*1.3;sx+=(M.x-q.M.x)/e*k;sz+=(M.z-q.M.z)/e*k}if(Math.abs(M.z+sz*3)>32)sz=-Math.sign(M.z)*.6;if(M.x*a>47)sx=-a*.4;const g=at(sx,sz),v=p.dr.v;p.sd=p.sd==null?g:p.sd+wrap(g-p.sd)*.12;return{d:p.sd,v}}
// ---- the ball
function ball(dt){const p=B.p;B.tt+=dt;
if(B.st=='feet'&&p){const M=p.M,sp=H(M.vx,M.vz),h=sp>.5?at(M.vx,M.vz):M.yaw,hx=Math.sin(h),hz=Math.cos(h);B.x+=B.vx*dt;B.z+=B.vz*dt;const f=Math.exp(-.7*dt);B.vx*=f;B.vz*=f;B.y+=(R-B.y)*Math.min(1,dt*14);
const rx=B.x-M.x,rz=B.z-M.z,ah=rx*hx+rz*hz,sd=Math.abs(rx*hz-rz*hx),nr=.44+.045*sp,fa=.62+.17*sp;if((ah<nr||sd>.30+.03*sp||ah>fa*1.7)&&B.tt>.24){const T=.5,ft=(p.foot=-(p.foot||1))*.09,k=1.18/T;let vx=(M.x+M.vx*T+hx*fa+hz*ft-B.x)*k,vz=(M.z+M.vz*T+hz*fa-hx*ft-B.z)*k;const l=H(vx,vz),m=sp+3.2;if(l>m){vx*=m/l;vz*=m/l}B.vx=vx;B.vz=vz;B.tt=0}}
else if(B.st=='glide'){const g=B.g;g.t+=dt;const u=Math.min(1,g.t/g.d),u2=u*u,u3=u2*u,a=2*u3-3*u2+1,b=(u3-2*u2+u)*g.d,c=-2*u3+3*u2,e=(u3-u2)*g.d;B.x=a*g.a[0]+b*g.v[0]+c*g.b[0]+e*g.w[0];B.z=a*g.a[1]+b*g.v[1]+c*g.b[1]+e*g.w[1];B.y+=((g.y||R)-B.y)*Math.min(1,dt*14)}
else if(B.st=='fly'){const f=B.f;f.t=Math.min(1,f.t+dt/f.d);const u=f.t,s=u*(1+f.k*(1-u)),ox=B.x,oz=B.z;B.x=f.a[0]+(f.b[0]-f.a[0])*s;B.z=f.a[2]+(f.b[2]-f.a[2])*s+(f.c||0)*4*u*(1-u);B.y=f.a[1]+(f.b[1]-f.a[1])*s+4*f.h*u*(1-u);if(f.hop&&u<1)B.y=Math.max(R,B.y);B.vx=(B.x-ox)/dt;B.vz=(B.z-oz)/dt;if(u>=1){B.st='there';const g=f.then;if(g)g()}}
else if(B.st=='free'){B.x+=B.vx*dt;B.z+=B.vz*dt;B.vy=(B.vy||0)-9.8*dt;B.y+=B.vy*dt;if(B.y<R){B.y=R;B.vy=Math.abs(B.vy)>1?-B.vy*.5:0;B.vx*=.86;B.vz*=.86}const f=Math.exp(-(B.y<=R+.01?.75:.1)*dt);B.vx*=f;B.vz*=f;if(B.net){const n=B.net,a=n.a;if(B.x*a>54.05){B.x=a*54.05;B.vx*=-.08}if(B.x*a<52.75){B.x=a*52.75;B.vx=0}if(Math.abs(B.z)>3.5){B.z=Math.sign(B.z)*3.5;B.vz*=-.2}}}
else if(B.st=='hand'&&p){const l=joint(p.M,9),r=joint(p.M,13),c=Math.cos(p.M.yaw),s=Math.sin(p.M.yaw);B.x=(l[0]+r[0])/2;B.y=Math.max(R,(l[1]+r[1])/2);B.z=(l[2]+r[2])/2;if(p.M.arms=='hold'){B.x+=s*.10;B.z+=c*.10}}}
function fly(b,q){B.st='fly';B.p=q.keep?B.p:null;B.f={a:[B.x,B.y,B.z],b,t:0,d:q.d,h:q.h||0,k:q.k==null?.3:q.k,c:q.c||0,then:q.then}}
function take(p){B.p=p;G.own=p.s;B.st='feet';B.vx=B.vx*.16+p.M.vx*.8;B.vz=B.vz*.16+p.M.vz*.8;B.tt=.12;p.go=null;p.run=null;p.dr=null;p.sd=null;p.C=null;for(const q of all)if(q.go&&!q.go.keep)q.go=null}
// ---- a kick: choose the recorded one that needs the least turning, and bring boot and ball together
function strike(p,yaw,tw,hit){const M=p.M,n=Math.round(tw*30);let b=null;for(const e of DB.kind.kick)for(const mir of[0,1]){const f=e.hit-n;if(f<0)continue;const sg=mir?-1:1,c=carry(e,f,e.hit,mir,0),t=wrap(yaw-sg*e.dir-M.yaw-c[2]),k=Math.abs(t)+(!!mir!=p.left?.35:0)+Math.random()*.3;if(!b||k<b.k)b={e,mir,f,t,k,sg}}
const c=carry(b.e,b.f,b.e.hit,b.mir,b.t),cs=Math.cos(M.yaw),sn=Math.sin(M.yaw),y=M.yaw+c[2],j=(b.e.a+b.f)*3,ux=DB.r[j]*b.sg,uz=DB.r[j+1],q=(1-Math.exp(-9*tw))/9,rx=M.x+c[0]*cs+c[1]*sn+(M.vx-(ux*cs+uz*sn))*q,rz=M.z-c[0]*sn+c[1]*cs+(M.vz-(-ux*sn+uz*cs))*q,bx=b.e.ball[0]*b.sg,bz=b.e.ball[1],X=rx+bx*Math.cos(y)+bz*Math.sin(y),Z=rz-bx*Math.sin(y)+bz*Math.cos(y);
p.go=null;M.play(b.e,{mir:b.mir,from:b.f,wd:b.t,wt:tw,hit:b.e.hit,hitf:hit,to:b.e.l});return[X,Z]}
function glide(x,z,d,y){const l=H(x-B.x,z-B.z)||1,w=Math.min(3,l/d*.6);B.g={a:[B.x,B.z],v:[B.vx,B.vz],b:[x,z],w:[(x-B.x)/l*w,(z-B.z)/l*w],t:0,d,y};B.st='glide'}
function*kick(p,X,Z,tw,hit){const M=p.M;let yaw=at(X-B.x,Z-B.z);const e=G.time+.75;while(Math.abs(wrap(yaw-M.yaw))>1.15&&G.time<e){p.C={d:M.yaw+cl(wrap(yaw-M.yaw),-1.2,1.2),v:1.7};yield 0;yaw=at(X-B.x,Z-B.z)}
let ok=false;const[x,z]=strike(p,yaw,tw,()=>{B.x=x;B.z=z;ok=true;p.C=null;hit()});glide(x,z,tw);yield()=>ok}
function*pass(p,q,k){k=k||{};const D=dist(q,B.x,B.z),v=k.v||cl(8.5+D*.32,10,17),T=.36+D/v;let x=k.x,z=k.z;if(x==null){const a=A(p.s);x=q.M.x+q.M.vx*T*.75+a*rn(0,1.8);z=q.M.z+q.M.vz*T*.75}x=cl(x,-50.5,50.5);z=cl(z,-32.8,32.8);const L=H(x-B.x,z-B.z),up=k.h!=null?k.h:L>27?rn(2.6,4.6):0,d=Math.max(.42,L/(up?Math.min(v,19):v)+(up?.25:0));q.go={x,z,T:G.time+.40+d,fast:true};let got=false;
yield*kick(p,x,z,.36,()=>{if(q.go)q.go.T=G.time+d;fly([x,up?.28:R,z],{d,h:up||.03,k:up?.10:.34,c:up?0:rn(-.4,.4),then:()=>{got=true}})});yield until(()=>got,4);if(!k.no)take(q)}
// who is free? near the ball, in front, and nobody in the way
function option(p,k){k=k||{};const a=A(p.s),op=P[1-p.s],L=P[p.s].filter(q=>q!==p&&!q.M.act&&(q.i||(p.M.x*a<-26&&!k.fwd)));let b=null,c=-1e9;for(const q of L){const dx=q.M.x-B.x,dz=q.M.z-B.z,D=H(dx,dz);if(D<6||D>(k.far||33))continue;let cr=9,op_=9;for(const r of op){const u=cl(((r.M.x-B.x)*dx+(r.M.z-B.z)*dz)/(D*D),0,1);if(u>.12)cr=Math.min(cr,H(B.x+dx*u-r.M.x,B.z+dz*u-r.M.z));op_=Math.min(op_,H(q.M.x-r.M.x,q.M.z-r.M.z))}const v=Math.min(cr,3.5)*.9+Math.min(op_,6)*.45+dx*a*(k.fwd||.06)-Math.abs(D-15)*.06+rn(0,2)-(q===G.lastp?1.2:0)-(q.i?0:1.5);if(v>c){c=v;b=q}}return b||near(p.s,p.M.x,p.M.z,p)}
function*steal(){const p=B.p,q=option(p),dx=q.M.x-B.x,dz=q.M.z-B.z,D=H(dx,dz);let b=null,c=1e9,E=null;for(const r of P[1-p.s]){if(!r.i||r.M.act)continue;const u=cl(((r.M.x-B.x)*dx+(r.M.z-B.z)*dz)/(D*D),.38,.92),x=B.x+dx*u,z=B.z+dz*u,e=dist(r,x,z);if(e<c){c=e;b=r;E=[x,z]}}
const L=H(E[0]-B.x,E[1]-B.z),d=Math.max(.45,L/12,c/6.5);let got=false;yield*kick(p,E[0],E[1],.36,()=>{b.go={x:E[0],z:E[1],T:G.time+d,fast:true};fly([E[0],R,E[1]],{d,k:.34,then:()=>{got=true}})});b.go=b.go||{x:E[0],z:E[1],T:G.time+d};yield until(()=>got,4);take(b)}
function*need(s){let n=0;while(G.own!=s&&n++<2){yield rn(.3,.7);yield*steal()}if(G.own!=s)yield*cut(()=>{const p=P[s][6];B.x=p.M.x;B.z=p.M.z;take(p)})}
function*ahead(s,X,mx){const a=A(s);let n=0;while(B.x*a<X&&n++<mx){yield rn(.25,.7);const p=B.p,q=option(p,{fwd:.2});G.lastp=p;yield*pass(p,q)}
if(B.x*a<X-9){yield .3;const p=B.p,q=P[s][pick([8,9,10])];q.run=null;yield*pass(p,q,{x:a*(X+rn(3,8)),z:cl(q.M.z,-24,24),h:rn(4,6),v:19})}}
function*cut(f){G.fade=1;yield .17;f();G.snap=true;G.fade=0;yield .05}
// ---- shot and keeper
function shoot(p,res,o){o=o||{};const s=p.s,a=A(s),k=P[1-s][0],gx=a*52.5,far=-Math.sign(B.z||rn(-1,1));let g=Math.random()<.68?far:-far,T={g,res};const kz=k.M.z;
if(res=='save'){if(Math.abs(kz+g*1.6)>3.2)g=-g;const L=cl(rn(1.25,2.6),1.2,Math.max(1.25,3.35-kz*g)),[t,y]=reach(L);T.x=k.M.x-a*.30;T.z=kz+g*L;T.y=y;T.L=L;T.td=t}
else if(res=='goal'){T.z=g*rn(2.35,3.32);T.y=Math.random()<.5?rn(.2,.7):rn(1.0,2.15);T.x=gx+a*.1;const L=cl(Math.abs(T.z-kz)-rn(.55,.95),1.2,2.6);T.L=L;T.td=reach(L)[0]-.03;T.dg=Math.sign(T.z-kz)||g;if(Math.random()<.14)T.dg=-T.dg}
else{const ov=Math.random()<.45;T.z=ov?g*rn(.3,3.3):g*rn(4.4,7);T.y=ov?rn(3.0,4.4):rn(.3,2.6);T.x=gx+a*.4;T.L=2.5;T.td=.56;T.nod=Math.random()<.45||ov}
T.g=g;return T}
function send(p,T,v,then){const s=p.s,a=A(s),k=P[1-s][0],D=H(T.x-B.x,T.z-B.z),d=Math.max(D/v,T.td+.07);G.shot={x:B.x,z:B.z,a,t:G.time};
// past the line and into the net, or on past the post
const run_=T.res=='goal'?1.75:T.res=='save'?0:5,ux=(T.x-B.x)/D,uz=(T.z-B.z)/D;fly([T.x+ux*run_,Math.max(R+.02,T.y+(run_?-.12:0)),T.z+uz*run_],{d:d*(D+run_)/D,h:v>18?rn(.05,.35):.5,k:.12,c:rn(-.5,.5)*(T.res=='save'?0:.6),then});
if(!T.nod)run(function*(){yield Math.max(0,d-T.td);if(k.M.act&&k.M.act.e.k=='dive'){k.M.act.rate=1;k.M.rate=1}const e=DB.kind.dive[0],g=T.res=='goal'?T.dg:T.g,left=g*a<0;k.go=null;/* his left is where he turns when he faces the ball */k.M.yaw+=wrap(at(-a,0)-k.M.yaw)*.8;k.M.play(e,{mir:left?0:1,to:Math.min(e.l,78)})}())}
function out(T){const s=B.f?0:0;}
function*finish(p,e){const s=e.s,a=A(s),T=shoot(p,e.k);let done=false;if(p.i)yield*kick(p,T.x,T.z,.43,()=>send(p,T,e.k=='wide'?rn(21,26):rn(22,28),()=>{done=true}));yield until(()=>done,3);yield*after(p,e,T)}
function*after(p,e,T){const s=e.s,a=A(s),k=P[1-s][0];
if(e.k=='goal'){G.nets[a>0?1:0]={y:cl(B.y,.3,2.2),z:B.z,t:0,a:.75};B.st='free';B.net={a};B.vx*=.05;B.vz*=.1;B.vy=0;G.run=false;note(e);if(on.sound)on.sound('goal');yield .55;yield*party(p,s);if(on.replay){on.replay(G.shot);yield()=>!G.rp}
yield*cut(()=>kickoff(1-s));yield*start(1-s);G.view='tv'}
else if(e.k=='save'){note(e);if(on.sound)on.sound('ooh');if(Math.random()<.45){B.st='hand';B.p=k;G.calm=true;yield 1.7;yield*cut(()=>{G.calm=false;goalkick(k,true)});yield .5}
else{B.st='free';const g=T.g;B.vx=-a*rn(1,3.5)*(Math.random()<.5?-1:1);B.vz=g*rn(6,9);B.vy=rn(1.5,3.2);B.net=null;yield .75;const d=near(1-s,B.x,B.z);G.own=1-s;yield*fetch(d)}}
else{if(on.cap)on.cap(T.y>2.6?'Over the bar':'Just wide',s);if(on.sound)on.sound('ooh');yield .9;p.M.look=B;yield*cut(()=>goalkick(k));yield .4}}
function*fetch(d){B.p=null;d.go={x:B.x,z:B.z,v:6.2,fast:true};yield until(()=>{d.go={x:B.x+B.vx*.25,z:cl(B.z+B.vz*.25,-33.4,33.4),v:6.2,fast:true};if(Math.abs(B.z)>33.6){B.z=Math.sign(B.z)*33.6;B.vz=0}if(Math.abs(B.x)>51.8){B.x=Math.sign(B.x)*51.8;B.vx=0}return dist(d,B.x,B.z)<.75&&B.y<.6},3.5);take(d)}
function goalkick(k,hand){const a=A(k.s);B.net=null;B.x=-a*44;B.z=rn(-5,5);B.y=R;B.st='feet';G.own=k.s;place(k,B.x-a*1.0,B.z,a*PI/2);for(const p of all)if(p!==k){const[x,z]=shape(p);place(p,x,z)}take(k);k.C={d:a*PI/2,v:0}}
// ---- goal!
function*party(p,s){const a=A(s),o_=1-s,c=Math.sign(p.M.z||rn(-1,1)),X=a*rn(41,46),Z=c*rn(25,28);G.view='party';G.star=p;G.calm=true;const arm=pick(['out','up','one','out']);for(const q of all){q.go=null;q.run=null;q.mark=null}yield until(()=>!p.M.act,.7);if(p.M.act)p.M.stop();p.go={x:X,z:Z,v:6,fast:true,keep:true};yield .35;p.M.arms=arm;
const F=P[s].filter(q=>q.i&&q!==p).sort((u,v)=>dist(u,X,Z)-dist(v,X,Z)).slice(0,5);F.forEach((q,i)=>{const g=i*1.2+rn(0,.4);q.go={x:X+Math.sin(g)*1.5,z:Z+Math.cos(g)*1.5,v:rn(5.2,6.2),fast:true,keep:true};if(i%2)q.M.arms=pick(['up','one'])});
P[o_].forEach(q=>{if(q.i&&Math.random()<.4)run(function*(){yield rn(.8,1.6);if(!q.M.act){q.M.play(K('m_idle_angry_01'),{still:true})}}())});
yield until(()=>dist(p,X,Z)<1.2,4.2);p.M.arms=0;p.go={x:p.M.x,z:p.M.z,v:1,keep:true,face:at(-X*.2,60)};yield .25;if(!p.M.act)p.M.play(K(pick(['m_cheer_05','m_cheer_03'])),{still:true});F.forEach(q=>run(function*(){yield until(()=>dist(q,q.go?q.go.x:q.M.x,q.go?q.go.z:q.M.z)<.7,2.4);q.M.arms=0;if(!q.M.act)q.M.play(K(pick(['m_cheer_03','m_cheer_04','m_claphands_01'])),{still:true})}()));yield 2.4;G.calm=false;all.forEach(q=>{q.M.arms=0;q.go=null})}
function kickoff(s){B.net=null;B.x=0;B.z=0;B.y=R;B.vx=B.vz=0;for(const q of[0,1])P[q].forEach((p,i)=>{const a=A(q);let x=-a*(i?Math.max(1.6,52.5-p.slot[0]*78):51.3),z=i?p.slot[1]*a*27:0;if(q!=s&&H(x,z)<10)x=-a*10.4;place(p,x,z)});const a=A(s);place(P[s][9],-a*.55,.12,a*PI/2);place(P[s][7],-a*9,-a*6,a*PI/2);place(G.ref,a*3,-8);G.own=s;B.p=P[s][9];B.st='feet';P[s][9].C={d:-a*PI/2,v:0};G.view='tv'}
function*start(s){const p=P[s][9];yield .9;if(on.sound)on.sound('whistle');p.C=null;yield*pass(p,P[s][5],{v:11})}
// ---- the plays
function box(s,no){const a=A(s),f=pick([-1,1]),L=[9,f>0?8:10,7,6,f>0?10:8].map(i=>P[s][i]).filter(p=>p!==no&&!p.M.act),S=[[46.5,-1.5],[42.5,3.2],[41,-5],[37,1.5]];L.slice(0,4).forEach((p,i)=>{p.go={x:a*(S[i][0]+rn(-1,1)),z:S[i][1]*f+rn(-1,1),v:5.6,keep:true}});return L}
function clear(){for(const p of all)if(p.go&&p.go.keep)p.go=null}
function*chance(e){const s=e.s,a=A(s);yield*need(s);yield*ahead(s,6,2);let kind=e.how||pick(e.k=='wide'?['long','cross','cut']:e.k=='save'?['through','long','cut','cross']:['through','cross','cut','through','long']);G.view='tv';
if(kind=='through'){const p=B.p,st=[9,8,10,7].map(i=>P[s][i]).find(q=>q!==p&&!q.M.act),z=cl(st.M.z*.45+rn(-4,4),-11,11);st.go={x:a*31,z:z*1.4,v:4.6,keep:true};yield until(()=>st.M.x*a>25&&Math.abs(st.M.x*a-B.x*a)<30,1.8);const X=a*rn(37.5,41);yield*pass(p,st,{x:X,z,v:15});const kp=P[1-s][0];kp.go={x:a*49.6,z:z*.2,v:3.5,keep:true};st.C={d:at(a*52.5-B.x,rn(-1.5,1.5)-B.z),v:5.4};yield rn(.25,.5);clear();yield*finish(st,e)}
else if(kind=='long'){let p=B.p;const q=[7,6,9,5].map(i=>P[s][i]).find(q=>q!==p&&!q.M.act),z=rn(-9,9);if(B.x*a<24||Math.abs(B.z)>16){yield*pass(p,q,{x:a*rn(27,31),z});p=q}p.C={d:a*PI/2-a*Math.sign(B.z)*.25,v:3.6};yield rn(.4,.7);yield*finish(p,e)}
else if(kind=='cut'){const f=pick([-1,1]),w=P[s][f*a>0?8:10];let p=B.p;if(p!==w)yield*pass(p,w,{x:a*rn(31,35),z:f*rn(19,23)});box(s,w);const Q=[a*39,f*9];const e0=G.time+2.6;while(H(B.x-Q[0],B.z-Q[1])>3&&G.time<e0){w.C={d:at(Q[0]-B.x,Q[1]-B.z),v:5};yield 0}clear();yield*finish(w,e)}
else{const f=pick([-1,1]),w=P[s][f*a>0?8:10];let p=B.p;if(p!==w)yield*pass(p,w,{x:a*rn(34,38),z:f*rn(23,27)});const L=box(s,w),e0=G.time+1.9;while(B.x*a<44&&G.time<e0){w.C={d:at(a*47-B.x,f*24-B.z),v:5};yield 0}yield*cross(w,L[0]||P[s][9],e,[a*rn(44.5,46.5),-f*rn(.5,3.5)])}}
// ball in the air, head to it
function*cross(w,h,e,Z,nohdr){const s=w.s,a=A(s),hc=K('header'),TA=.60;let there=false;const D=H(Z[0]-B.x,Z[1]-B.z),d=cl(D/17,1.05,1.7);h.go={x:Z[0]-a*.3,z:Z[1],T:G.time+.4+d-TA,fast:true,keep:true,face:at(B.x-Z[0],B.z-Z[1])*.5+a*PI/4};
yield*kick(w,Z[0],Z[1],.40,()=>{fly([Z[0],2.02,Z[1]],{d,h:rn(2.6,3.8),k:.10,c:rn(-1,1),then:()=>{there=true}});run(function*(){yield d-TA;const M=h.M,face=e&&e.k!='clear'?at(a*52.5-Z[0],-Z[1]):at(-a,rn(-.6,.6)),wd=wrap(face-M.yaw)*.8;h.go=null;const yw=M.yaw+wd,hx=Z[0]-Math.sin(yw)*.26,hz=Z[1]-Math.cos(yw)*.26;M.play(hc,{wx:cl(hx-M.x-M.vx*.11,-1.6,1.6),wz:cl(hz-M.z-M.vz*.11,-1.6,1.6),wd,wt:.55})}())});
yield until(()=>there,4);clear();if(e&&e.k!='clear'){let done=false;const T=shoot(h,e.k);send(h,T,rn(14,17),()=>{done=true});yield until(()=>done,3);yield*after(h,e,T)}}
function*corner(e){const s=e.s,a=A(s),f=pick([-1,1]),tk=P[s][f*a>0?6:7];let Z;yield*cut(()=>{G.run=false;B.net=null;B.x=a*52.1;B.z=f*33.6;B.y=R;B.vx=B.vz=0;B.st='dead';B.p=null;G.own=s;for(const p of all){const[x,z]=shape(p);place(p,x,z)}place(tk,a*53.4,f*35.2);const S=[[46.8,1],[45,-3.2],[43,2.8],[41.5,-1],[47.5,-4.6]],at_=[9,8,10,2,3].map(i=>P[s][i]).filter(p=>p!==tk);at_.forEach((p,i)=>place(p,a*S[i][0],S[i][1]*f));[1,2,3,4,5,6,8].forEach((i,n)=>{const q=S[n]||[[50.8,3.2],[44.5,.2]][n-5]||[40,5];place(P[1-s][i],a*(q[0]+(n<5?1.1:0)),q[1]*f+(n<5?rn(-.5,.5):0))});place(P[1-s][0],a*51.4,f*.6);Z=[a*rn(44.5,47),f*rn(-3,2)];G.view='corner';G.star=tk;all.forEach(p=>{if(p!==tk)p.go={x:p.M.x+rn(-.8,.8),z:p.M.z+rn(-.8,.8),v:1.4,keep:true}})});
note(e);yield 1.1;const d=near(1-s,Z[0],Z[1]);d.go={x:Z[0],z:Z[1],v:4,keep:true};P[s].filter(p=>p.go&&p!==tk).forEach(p=>{p.go={x:p.go.x+a*rn(.5,2),z:p.go.z+rn(-1.5,1.5),v:4.5,keep:true}});B.p=tk;B.st='glide';G.view='tv';
yield*cross(tk,d,{k:'clear'},Z);let got=false;const s2=Math.random()<.5?s:1-s,X=a*rn(20,30),W=rn(-17,17),q=near(s2,X,W);q.go={x:X,z:W,T:G.time+1.25,fast:true,keep:true};fly([X,R,W],{d:1.25,h:3.2,k:.15,then:()=>{got=true}});yield until(()=>got,3);clear();take(q)}
function*card(e){const s=e.s,v=1-s;yield*need(v);yield*ahead(v,-8,1);const p=B.p,t=near(s,B.x,B.z);G.tackler=t;p.C={d:p.M.yaw,v:3.6};const e0=G.time+2.4;t.go={x:B.x,z:B.z,v:6.4,fast:true,keep:true};yield until(()=>{const M=p.M;t.go={x:M.x+M.vx*.12,z:M.z+M.vz*.12,v:6.4,fast:true,keep:true};return dist(t,M.x,M.z)<1.0},2.4);
G.run=false;const f=K(pick(['fall_127_23','fall_127_24','fall_128_10']));p.M.play(f,{});p.C=null;B.st='free';B.p=null;B.vx=p.M.vx*1.4+rn(-1,1);B.vz=p.M.vz*1.4+rn(-1,1);B.vy=.6;t.go={x:t.M.x+t.M.vx*.35,z:t.M.z+t.M.vz*.35,v:3,keep:true};if(on.sound)on.sound('whistle');G.calm=true;G.view='near';G.star=t;yield .7;
t.M.arms='out';const M=t.M,rx=M.x+(G.ref.M.x>M.x?1.9:-1.9),rz=M.z-.8;if(H(G.ref.M.x-rx,G.ref.M.z-rz)>9){G.ref.M.x=G.ref.M.sx=rx+(rx>M.x?6:-6);G.ref.M.z=G.ref.M.sz=rz-3}G.ref.go={x:rx,z:rz,v:5};yield until(()=>H(G.ref.M.x-rx,G.ref.M.z-rz)<.5,2.6);G.ref.M.look=t.M;t.M.arms=0;G.ref.M.arms='card';G.cardup=e.k;note(e);t.go={x:t.M.x,z:t.M.z,v:1,keep:true,face:at(G.ref.M.x-t.M.x,G.ref.M.z-t.M.z)};G.ref.go={x:rx,z:rz,v:1,face:at(t.M.x-rx,t.M.z-rz)};yield 1.9;
yield*cut(()=>{G.ref.M.arms=0;G.ref.M.look=B;G.cardup=null;G.ref.go=null;G.calm=false;G.view='tv';if(e.k=='red')sendOff(t);const X=cl(p.M.x,-44,44),Z=cl(p.M.z,-30,30);B.x=X;B.z=Z;B.y=R;const q=near(v,X,Z,p)||P[v][6];clear();G.own=v;for(const r of all){const[x,z]=shape(r);place(r,x,z)}place(q,X-A(v)*1.1,Z,A(v)*PI/2);for(const r of P[s])if(dist(r,X,Z)<9)place(r,X+A(v)*9.5,Z+rn(-3,3));take(q);q.C={d:A(v)*PI/2,v:0}});yield .9;B.p.C=null}
// a red card: he leaves the ground, the holding midfielder covers his place, and wherever a position is now empty the nearest team-mate stands in
function sendOff(t){const L=P[t.s];t.off=true;t.go=t.run=t.mark=t.C=null;all.splice(all.indexOf(t),1);place(t,0,-43);const men=[...new Set(L)].filter(q=>q!==t),h=men.find(q=>q.i==5);if(h){h.i=t.i;h.slot=t.slot}
for(let k=0;k<11;k++)L[k]=men.find(q=>q.i==k)||men.filter(q=>q.i).sort((p,q)=>H(p.slot[0]-SL[k][0],p.slot[1]-SL[k][1])-H(q.slot[0]-SL[k][0],q.slot[1]-SL[k][1]))[0]}
function*offside(e){const s=e.s,a=A(s);yield*need(s);yield*ahead(s,2,1);const p=B.p,st=P[s][9]===p?P[s][8]:P[s][9],X=a*rn(33,38),z=rn(-9,9);st.go={x:X-a*3,z,v:6.3,keep:true,fast:true};yield .7;yield*pass(p,st,{x:X,z,v:15});G.run=false;if(on.sound)on.sound('whistle');note(e);st.C={d:a*PI/2,v:1};G.calm=true;yield 1.3;yield*cut(()=>{G.calm=false;const v=1-s,q=P[v][3];B.x=cl(X,-46,46);B.z=z;B.y=R;G.own=v;for(const r of all){const[x,y]=shape(r);place(r,x,y)}place(q,B.x-A(v)*1,B.z,A(v)*PI/2);take(q);q.C={d:A(v)*PI/2,v:0}});yield .6;B.p.C=null}
function note(e){if(e.k=='goal')G.sc[e.s]++;if(on.note)on.note(e,G)}
function*story(){kickoff(0);G.snap=true;yield*start(0);G.run=true;while(true){const e=G.ev[G.i];
if(G.half==1&&G.clock>=45&&(!e||e.m>=45)){if(on.sound)on.sound('whistle');G.run=false;G.calm=true;G.ht=true;if(on.cap)on.cap('Half time',-1);yield 1.6;yield*cut(()=>{G.half=2;G.ht=false;G.calm=false;kickoff(1)});yield*start(1);G.run=true;continue}
if(G.clock>=90&&!e){G.run=false;if(on.sound)on.sound('end');G.calm=true;B.st='free';B.p=null;const w=G.sc[0]>G.sc[1]?0:G.sc[1]>G.sc[0]?1:-1;if(w>=0)P[w].forEach(p=>run(function*(){yield rn(.2,1.4);if(!p.M.act)p.M.play(K(pick(['m_cheer_03','m_cheer_04','m_cheer_05','m_claphands_01'])),{still:true})}()));G.done=true;if(on.end)on.end(G);return}
if(e&&e.m<=G.clock){G.i++;if(e.quiet){note(e);continue}G.clock=Math.max(G.clock,e.m);G.run=false;yield*(e.k=='corner'?corner(e):e.k=='card'||e.k=='red'?card(e):e.k=='offside'?offside(e):chance(e));G.run=true;continue}
yield rn(.45,1.5);if(!B.p||B.st!='feet')continue;const p=B.p;if(Math.random()<.13)yield*steal();else{const q=option(p);G.lastp=p;yield*pass(p,q)}}}
run(story());
// the clock waits at the minute of the next event, and at half time, until the ball is there for it
G.step=dt=>{G.time+=dt;if(G.run&&!G.done){const e=G.ev[G.i],top=Math.min(e?Math.max(G.clock,e.m):90,G.half==1?45:90);if(G.clock<top)G.clock=Math.min(top,G.clock+dt*(o.rate||3.2))}scripts(dt);marks(dt);think();for(const p of G.all)p.M.step(dt);ball(dt)};G.name=name;G.A=A;return G}
return{create,NUM,SL}})();
if(typeof module!='undefined')module.exports=GAME;
