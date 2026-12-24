// Movement: every player looks for the recorded moment that fits where he is going, and flows from one to the next.
var MO=(function(){
const NB=22,FPS=30,DB={},PAR=[-1,0,1,2,3,4,3,6,7,8,3,10,11,12,0,14,15,16,0,18,19,20],SW=[0,1,2,3,4,5,10,11,12,13,6,7,8,9,18,19,20,21,14,15,16,17];
const neg=x=>1/(1+x+.48*x*x+.235*x*x*x),damp=h=>2.77258872/(h+1e-5),wrap=a=>{while(a>Math.PI)a-=2*Math.PI;while(a<-Math.PI)a+=2*Math.PI;return a};
// ---- small turns-and-vectors kit on plain arrays
const qm=(o,oi,a,ai,b,bi)=>{const aw=a[ai],ax=a[ai+1],ay=a[ai+2],az=a[ai+3],bw=b[bi],bx=b[bi+1],by=b[bi+2],bz=b[bi+3];o[oi]=aw*bw-ax*bx-ay*by-az*bz;o[oi+1]=aw*bx+ax*bw+ay*bz-az*by;o[oi+2]=aw*by-ax*bz+ay*bw+az*bx;o[oi+3]=aw*bz+ax*by-ay*bx+az*bw};
const qc=(o,oi,a,ai,b,bi)=>{const aw=a[ai],ax=-a[ai+1],ay=-a[ai+2],az=-a[ai+3],bw=b[bi],bx=b[bi+1],by=b[bi+2],bz=b[bi+3];o[oi]=aw*bw-ax*bx-ay*by-az*bz;o[oi+1]=aw*bx+ax*bw+ay*bz-az*by;o[oi+2]=aw*by-ax*bz+ay*bw+az*bx;o[oi+3]=aw*bz+ax*by-ay*bx+az*bw};   // inverse(a)*b
const qv=(o,oi,q,qi,x,y,z)=>{const w=q[qi],a=q[qi+1],b=q[qi+2],c=q[qi+3],tx=2*(b*z-c*y),ty=2*(c*x-a*z),tz=2*(a*y-b*x);o[oi]=x+w*tx+b*tz-c*ty;o[oi+1]=y+w*ty+c*tx-a*tz;o[oi+2]=z+w*tz+a*ty-b*tx};
const qn=(q,i)=>{const l=1/Math.hypot(q[i],q[i+1],q[i+2],q[i+3]);q[i]*=l;q[i+1]*=l;q[i+2]*=l;q[i+3]*=l};
function init(D){const m=D.m,c=m.clips,n=c.n,A=(k,T)=>new T(D.buf,D.at+c[k][0],c[k][2].reduce((a,b)=>a*b,1)),q=A('q',Int16Array),h=A('hip',Int16Array),r=A('root',Int16Array),W=q.length/n;
DB.n=n;DB.list=c.list;DB.bind=m.bind;DB.q=new Float32Array(n*NB*4);DB.h=new Float32Array(n*3);DB.r=new Float32Array(n*3);DB.con=A('con',Uint8Array);
for(let i=0;i<n;i++){for(let k=0;k<4;k++)DB.q[i*88+k]=q[i*W+k]/32767;qn(DB.q,i*88);for(let b=1;b<NB;b++){const o=i*W+4+(b-1)*3,x=q[o]/32767,y=q[o+1]/32767,z=q[o+2]/32767,p=i*88+b*4;DB.q[p]=Math.sqrt(Math.max(0,1-x*x-y*y-z*z));DB.q[p+1]=x;DB.q[p+2]=y;DB.q[p+3]=z}
DB.h[i*3]=h[i*3]/16000;DB.h[i*3+1]=h[i*3+1]/16000;DB.h[i*3+2]=h[i*3+2]/16000;DB.r[i*3]=r[i*3]/3000;DB.r[i*3+1]=r[i*3+1]/3000;DB.r[i*3+2]=r[i*3+2]/1500}
DB.off=new Float32Array(NB*3);for(let b=1;b<NB;b++)for(let k=0;k<3;k++)DB.off[b*3+k]=m.bind[b][k]-m.bind[PAR[b]][k];
DB.kind={};for(const e of c.list)(DB.kind[e.k]=DB.kind[e.k]||[]).push(e);DB.clip=new Int16Array(n);c.list.forEach((e,i)=>DB.clip.fill(i,e.a,e.a+e.l));
features();for(const e of DB.kind.kick){const F=toes(e.a+e.hit),d=[0,1].map(s=>Math.hypot(F[s*2]-e.ball[0],F[s*2+1]-e.ball[1]));e.foot=d[0]<d[1]?1:0}return DB}
function toes(i){const Q=new Float32Array(24),P=new Float32Array(3),o=[];for(const s of[14,18]){let x=DB.h[i*3],z=DB.h[i*3+2],c=0;Q.set(DB.q.subarray(i*88,i*88+4),0);for(let b=s;b<s+4;b++){qv(P,0,Q,c,DB.off[b*3],DB.off[b*3+1],DB.off[b*3+2]);x+=P[0];z+=P[2];qm(Q,c+4,Q,c,DB.q,i*88+b*4);c+=4}o.push(x,z)}return o}
// what the search compares: feet and hips now, and the path and facing for the next second
const NF=27,T3=[10,20,30],HB=8;
function feet(i,o){const Q=new Float32Array(20),P=new Float32Array(3);let w=0;for(const s of[14,18]){let x=DB.h[i*3],y=DB.h[i*3+1],z=DB.h[i*3+2];Q.set(DB.q.subarray(i*88,i*88+4),0);let c=0;for(let b=s;b<s+3;b++){qv(P,0,Q,c,DB.off[b*3],DB.off[b*3+1],DB.off[b*3+2]);x+=P[0];y+=P[1];z+=P[2];qm(Q,c+4,Q,c,DB.q,i*88+b*4);c+=4}o[w++]=x;o[w++]=y;o[w++]=z}}
function features(){const n=DB.n,F=DB.F=new Float32Array(n*2*NF),f=new Float32Array(n*6),t=new Float32Array(6);for(let i=0;i<n;i++){feet(i,t);f.set(t,i*6)}
for(const e of DB.list){if(e.k!='go')continue;const a=e.a,z=e.a+e.l;for(let i=a;i<z;i++){const o=i*NF,p=Math.max(a,i-1),q=Math.min(z-1,i+1),d=FPS/(q-p),r=DB.r;
for(let k=0;k<6;k++){F[o+k]=f[i*6+k];const v=(f[q*6+k]-f[p*6+k])*d;F[o+6+k]=v}
for(let s=0;s<2;s++){const x=f[i*6+s*3],zz=f[i*6+s*3+2],w=r[i*3+2];F[o+6+s*3]+=r[i*3]+w*zz;F[o+8+s*3]+=r[i*3+1]-w*x}
F[o+12]=r[i*3]+(DB.h[q*3]-DB.h[p*3])*d;F[o+13]=(DB.h[q*3+1]-DB.h[p*3+1])*d;F[o+14]=r[i*3+1]+(DB.h[q*3+2]-DB.h[p*3+2])*d;
let x=0,y=0,g=0,j=i,k=0;for(let u=1;u<=30;u++){const c=Math.cos(g),s=Math.sin(g),l=j<z-1?1:Math.pow(.93,u);x+=(r[j*3]*c+r[j*3+1]*s)/FPS;y+=(-r[j*3]*s+r[j*3+1]*c)/FPS;g+=r[j*3+2]*l/FPS;if(j<z-1)j++;if(u==T3[k]){F[o+15+k*2]=x;F[o+16+k*2]=y;F[o+21+k*2]=Math.sin(g);F[o+22+k*2]=Math.cos(g);k++}}}}
// the mirrored half: left and right change places
for(let i=0;i<n;i++){const a=i*NF,b=(n+i)*NF;for(let s=0;s<2;s++)for(let k=0;k<3;k++){const sg=k==0?-1:1;F[b+s*3+k]=sg*F[a+(1-s)*3+k];F[b+6+s*3+k]=sg*F[a+6+(1-s)*3+k]}F[b+12]=-F[a+12];F[b+13]=F[a+13];F[b+14]=F[a+14];for(let k=15;k<27;k+=2){F[b+k]=-F[a+k];F[b+k+1]=F[a+k+1]}}
const ok=DB.ok=new Uint8Array(n);let cnt=0;for(const e of DB.list)if(e.k=='go')for(let i=e.a;i<e.a+e.l-HB;i++)if(!(DB.con[i]&4)){ok[i]=1;cnt++}
// even weights: each group is divided by its own spread
const G=[[0,3,.75],[3,6,.75],[6,9,1],[9,12,1],[12,15,1],[15,21,1.15],[21,27,1.6]];DB.mean=new Float32Array(NF);DB.w=new Float32Array(NF);for(const[a,b,w]of G){let sd=0;for(let k=a;k<b;k++){let m=0,v=0;for(let i=0;i<n;i++)if(ok[i])m+=F[i*NF+k];m/=cnt;for(let i=0;i<n;i++)if(ok[i])v+=(F[i*NF+k]-m)**2;DB.mean[k]=m;sd+=Math.sqrt(v/cnt)/(b-a)}for(let k=a;k<b;k++)DB.w[k]=w/sd}
for(const k of[0,3,6,9,12,15,17,19,21,23,25])DB.mean[k]=0;
for(let i=0;i<n*2;i++)for(let k=0;k<NF;k++)F[i*NF+k]=(F[i*NF+k]-DB.mean[k])*DB.w[k];
// boxes around every 16 moments, so most of them can be passed over at once
const L=[];for(let m=0;m<2;m++)for(const e of DB.list)if(e.k=='go')for(let i=e.a;i<e.a+e.l-HB;){if(!ok[i]){i++;continue}let c=1;while(c<16&&i+c<e.a+e.l-HB&&ok[i+c])c++;L.push([m*n+i,c,DB.con[i]&8?1:0]);i+=c}DB.bl=L.length;DB.bs=new Int32Array(L.map(x=>x[0]));DB.bc=new Uint8Array(L.map(x=>x[1]));DB.bg=new Uint8Array(L.map(x=>x[2]));DB.lo=new Float32Array(L.length*12);DB.hi=new Float32Array(L.length*12);L.forEach(([a,c],b)=>{for(let k=0;k<12;k++){let l=1e9,h=-1e9;for(let i=a;i<a+c;i++){const v=F[i*NF+15+k];if(v<l)l=v;if(v>h)h=v}DB.lo[b*12+k]=l;DB.hi[b*12+k]=h}})}
function search(q,best,cost,low){const F=DB.F,lo=DB.lo,hi=DB.hi;for(let b=0;b<DB.bl;b++){if(!low&&DB.bg[b])continue;let c=0,o=b*12;for(let k=0;k<12;k++){const v=q[15+k],l=lo[o+k],h=hi[o+k],d=v<l?l-v:v>h?v-h:0;c+=d*d}if(c>=cost)continue;const s=DB.bs[b],e=s+DB.bc[b];for(let i=s;i<e;i++){let c=0,p=i*NF;for(let k=15;k<27;k++){const d=q[k]-F[p+k];c+=d*d}if(c>=cost)continue;for(let k=0;k<15;k++){const d=q[k]-F[p+k];c+=d*d}if(c<cost){cost=c;best=i}}}return[best,cost]}
const Qk=new Float32Array(88),Hk=new Float32Array(3),SOFT14=[1,2,3,6,7,8,10,11,12,14,15,16],SOFT18=[1,2,3,6,7,8,10,11,12,18,19,20];
const Qa=new Float32Array(88),Qb=new Float32Array(88),Qs=new Float32Array(88),Qt=new Float32Array(88),Ha=new Float32Array(3),Hb=new Float32Array(3),q4=new Float32Array(4),r4=new Float32Array(4),v3=new Float32Array(3),query=new Float32Array(NF);
// one recorded moment (also between two pictures, also mirrored)
function pose(f,mir,z,Q,H){let i=Math.floor(f),u=f-i;if(i>=z-1){i=z-1;u=0}const a=i*88,b=u>0?a+88:a,D=DB.q;for(let k=0;k<NB;k++){const p=(mir?SW[k]:k)*4,o=k*4;let w=D[a+p],x=D[a+p+1],y=D[a+p+2],zz=D[a+p+3];if(u>0){const s=w*D[b+p]+x*D[b+p+1]+y*D[b+p+2]+zz*D[b+p+3]<0?-u:u,t=1-u;w=w*t+D[b+p]*s;x=x*t+D[b+p+1]*s;y=y*t+D[b+p+2]*s;zz=zz*t+D[b+p+3]*s;const l=1/Math.sqrt(w*w+x*x+y*y+zz*zz);w*=l;x*=l;y*=l;zz*=l}Q[o]=w;Q[o+1]=x;Q[o+2]=mir?-y:y;Q[o+3]=mir?-zz:zz}
const j=u>0?i+1:i;for(let k=0;k<3;k++)H[k]=DB.h[i*3+k]*(1-u)+DB.h[j*3+k]*u;if(mir)H[0]=-H[0]}
const logq=(o,oi,q)=>{const s=q[0]<0?-1:1,l=Math.hypot(q[1],q[2],q[3]);if(l<1e-6){o[oi]=o[oi+1]=o[oi+2]=0;return}const a=2*Math.atan2(l,s*q[0])*s/l;o[oi]=q[1]*a;o[oi+1]=q[2]*a;o[oi+2]=q[3]*a};
const expq=(q,x,y,z)=>{const a=Math.hypot(x,y,z);if(a<1e-6){q[0]=1;q[1]=x/2;q[2]=y/2;q[3]=z/2;return}const s=Math.sin(a/2)/a;q[0]=Math.cos(a/2);q[1]=x*s;q[2]=y*s;q[3]=z*s};
class Mover{
constructor(o){o=o||{};this.x=o.x||0;this.z=o.z||0;this.yaw=o.yaw||0;this.sx=this.x;this.sz=this.z;this.syaw=this.yaw;this.vx=this.vz=this.ax=this.az=this.sw=0;this.gx=this.gz=0;this.gyaw=this.yaw;this.f=0;this.mir=0;this.clip=null;this.t=Math.random()*.2;this.rate=1;this.or=new Float32Array(66);this.ov=new Float32Array(66);this.oh=new Float32Array(6);this.q=new Float32Array(88);this.h=new Float32Array(3);this.act=null;this.look=null;this.lyaw=this.lpit=0;this.arms=0;this.armk=0;
this.lk=[0,1].map(()=>({on:false,x:0,z:0,ox:0,oz:0,tx:0,ty:0,tz:0}));this.agile=o.agile||.24;this.start(DB.kind.go.find(e=>e.n=='m_idle_neutral_01').a+Math.floor(Math.random()*200),0)}
// the recorded moment, and for a soft kick the leg, the back and the arms held closer to the moment the ball is met
base(f,mir,z,Q,H){
  pose(f,mir,z,Q,H);
  const a=this.soft;if(!a)return;
  const g=1-(1-a.gain)*Math.min(1,a.t/.12);
  pose(a.e.a+a.at,mir,z,Qk,Hk);
  for(const b of a.leg==14?SOFT14:SOFT18){const o=b*4;let d=Qk[o]*Q[o]+Qk[o+1]*Q[o+1]+Qk[o+2]*Q[o+2]+Qk[o+3]*Q[o+3]<0?-g:g;for(let k=0;k<4;k++)Q[o+k]=Qk[o+k]*(1-g)+Q[o+k]*d;qn(Q,o)}
}
start(f,mir){this.f=f;this.mir=mir;this.clip=DB.list[DB.clip[Math.floor(f)]]}
end(){return this.clip.a+this.clip.l}
// the wish: a speed over the ground and a direction to face
want(vx,vz,face){this.gx=vx;this.gz=vz;if(face!=null)this.gyaw=face}
path(dt){const y=damp(this.agile)/2,e=neg(y*dt),px=(g,x,v,a)=>{const j0=v-g,j1=a+j0*y;return[e*((-j1)/(y*y)+(-j0-j1*dt)/y)+j1/(y*y)+j0/y+g*dt+x,e*(j0+j1*dt)+g,e*(a-j1*y*dt)]},X=px(this.gx,this.sx,this.vx,this.ax),Z=px(this.gz,this.sz,this.vz,this.az),yy=damp(.24)/2,d=wrap(this.syaw-this.gyaw),j=this.sw+d*yy,ey=neg(yy*dt);return[X[0],X[1],X[2],Z[0],Z[1],Z[2],this.gyaw+ey*(d+j*dt),ey*(this.sw-j*yy*dt)]}
vel(f,mir,z,o){const a=Math.max(this.clip.a,Math.min(f,z-1.01));pose(a,mir,z,Qs,Ha);pose(a+.99,mir,z,Qt,Hb);for(let b=0;b<NB;b++){qc(q4,0,Qs,b*4,Qt,b*4);const t=q4[0]<0?-1:1;for(let k=0;k<4;k++)q4[k]*=t;logq(o,b*3,q4);for(let k=0;k<3;k++)o[b*3+k]*=FPS}}
// change to another recorded moment without a jump: carry the difference over and let it fade
go(f,mir){const V=Mover.v1||(Mover.v1=new Float32Array(66)),U=Mover.v2||(Mover.v2=new Float32Array(66)),h0=Mover.h0||(Mover.h0=new Float32Array(6)),z=this.end();this.base(this.f,this.mir,z,Qa,Ha);h0.set(Ha);pose(Math.min(this.f+.99,z-1),this.mir,z,Qs,Hb);for(let k=0;k<3;k++)h0[3+k]=(Hb[k]-h0[k])*FPS;this.vel(this.f,this.mir,z,V);
this.start(f,mir);this.soft=null;const y=this.end();pose(f,mir,y,Qb,Ha);const hx=Ha[0],hy=Ha[1],hz=Ha[2];pose(Math.min(f+.99,y-1),mir,y,Qs,Hb);this.vel(f,mir,y,U);
this.oh[0]+=h0[0]-hx;this.oh[1]+=h0[1]-hy;this.oh[2]+=h0[2]-hz;this.oh[3]+=h0[3]-(Hb[0]-hx)*FPS;this.oh[4]+=h0[4]-(Hb[1]-hy)*FPS;this.oh[5]+=h0[5]-(Hb[2]-hz)*FPS;
for(let b=0;b<NB;b++){const o=b*3;expq(q4,this.or[o],this.or[o+1],this.or[o+2]);qm(r4,0,Qa,b*4,q4,0);qc(q4,0,Qb,b*4,r4,0);logq(this.or,o,q4);for(let k=0;k<3;k++)this.ov[o+k]+=V[o+k]-U[o+k]}}
seek(force){const q=query,F=DB.F,i=Math.min(Math.floor(this.f),this.end()-1)+(this.mir?DB.n:0);let cost=1e9,cur=-1;if(!force&&this.clip.k=='go'&&this.f<this.end()-HB&&DB.ok[i%DB.n]&&(this.low||!(DB.con[i%DB.n]&8))){cur=i}
if(this.clip.k=='go'){for(let k=0;k<15;k++)q[k]=F[i*NF+k]}else{feetNow(this,q)}
const c=Math.cos(this.yaw),s=Math.sin(this.yaw);for(let k=0;k<3;k++){const p=this.path(T3[k]/FPS),dx=p[0]-this.x,dz=p[3]-this.z,g=p[6]-this.yaw;q[15+k*2]=dx*c-dz*s;q[16+k*2]=dx*s+dz*c;q[21+k*2]=Math.sin(g);q[22+k*2]=Math.cos(g)}
for(let k=15;k<27;k++)q[k]=(q[k]-DB.mean[k])*DB.w[k];if(cur>=0){cost=0;for(let k=0;k<NF;k++){const d=q[k]-F[cur*NF+k];cost+=d*d}cost*=.92}
const[b,bc]=search(q,cur,cost,this.low);this.cost=bc;if(b>=0&&b!=cur){const m=b>=DB.n?1:0,f=b-(m?DB.n:0);if(force||m!=this.mir||Math.abs(f-this.f)>5)this.go(f,m)}}
// a piece played on demand (kick, dive, fall, header, cheer). w = extra turn and shift spread over its first part
play(e,o){o=o||{};const v0x=this.vx,v0z=this.vz;this.go(e.a+(o.from||0),o.mir?1:0);this.act={e,mir:o.mir?1:0,to:e.a+(o.to||e.l)-1.5,ws:0,wd:o.wd||0,wx:o.wx||0,wz:o.wz||0,wt:o.wt||.4,t:0,hit:o.hit,hitf:o.hitf,done:o.done,still:o.still};this.rate=o.rate==null?1:o.rate;if(o.gain<1)this.soft={e,gain:o.gain,at:o.hit,t:0,leg:(e.foot==1)!=!!o.mir?14:18};const j=(e.a+(o.from||0))*3,c=Math.cos(this.yaw),s=Math.sin(this.yaw),sg=o.mir?-1:1,cx=DB.r[j]*sg*this.rate,cz=DB.r[j+1]*this.rate;this.act.ox=o.still?0:v0x-(cx*c+cz*s);this.act.oz=o.still?0:v0z-(-cx*s+cz*c)}
stop(){const a=this.act;if(!a)return;this.act=null;this.rate=1;this.sx=this.x;this.sz=this.z;this.syaw=this.yaw;this.sw=0;this.seek(true);if(a.done)a.done()}
step(dt){const a=this.act,mir=this.mir,i=Math.min(Math.floor(this.f),this.end()-1),sg=mir?-1:1,r=DB.r,n=this.rate*dt;let vx=r[i*3]*sg,vz=r[i*3+1],w=r[i*3+2]*sg;
if(a){let c=Math.cos(this.yaw),s=Math.sin(this.yaw);if(a.still){vx=vz=w=0}const px=this.x,pz=this.z;this.x+=(vx*c+vz*s)*n;this.z+=(-vx*s+vz*c)*n;this.yaw+=w*n;this.x+=a.ox*dt;this.z+=a.oz*dt;const od=Math.exp(-9*dt);a.ox*=od;a.oz*=od;if(a.t<a.wt){const u0=a.t/a.wt,u1=Math.min(1,(a.t+dt)/a.wt),g=u=>u*u*(3-2*u),d=g(u1)-g(u0);this.yaw+=a.wd*d;this.x+=a.wx*d;this.z+=a.wz*d}a.t+=dt;if(this.soft)this.soft.t=a.t;this.f+=FPS*n;this.vx=(this.x-px)/dt;this.vz=(this.z-pz)/dt;this.ax=this.az=0;this.sx=this.x;this.sz=this.z;this.syaw=this.yaw;this.sw=w;this.gyaw=this.yaw;if(a.hit!=null&&this.f>=a.e.a+a.hit){const h=a.hitf;a.hit=null;if(h)h()}if(this.f>=a.to)this.stop()}
else{const p=this.path(dt);this.sx=p[0];this.vx=p[1];this.ax=p[2];this.sz=p[3];this.vz=p[4];this.az=p[5];this.syaw=p[6];this.sw=p[7];
this.t-=dt;const rest=this.gx==0&&this.gz==0&&Math.hypot(this.vx,this.vz)<.06&&Math.abs(wrap(this.gyaw-this.yaw))<.2&&this.clip.n.startsWith('m_idle')&&this.f<this.end()-3;const cn=DB.con[i],mv=this.f>=this.end()-2||!!(cn&4)||(!this.low&&!!(cn&8));if(!rest&&(this.t<=0||mv)){this.t=.16+Math.random()*.06;this.seek(mv)}
// recorded speed against wished speed: play a little faster or slower so the feet keep up
const sp=Math.hypot(this.vx,this.vz),rs=Math.hypot(r[i*3],r[i*3+1]);this.rate+=(Math.max(.82,Math.min(1.28,rs>.6&&sp>.5?sp/rs:1))-this.rate)*Math.min(1,dt*6);
const c=Math.cos(this.yaw),s=Math.sin(this.yaw);this.x+=(vx*c+vz*s)*n;this.z+=(-vx*s+vz*c)*n;this.yaw+=w*n;this.f+=FPS*n;
// stay with the wished path, softly
let ex=this.sx-this.x,ez=this.sz-this.z,k=1-neg(damp(.14)*dt),l=Math.hypot(ex,ez),mx=Math.max(.06,.55*Math.max(sp,rs))*dt,m=l*k;if(m>mx)k*=mx/m;this.x+=ex*k;this.z+=ez*k;l=Math.hypot(ex=this.sx-this.x,ez=this.sz-this.z);if(l>.22){this.x+=ex*(1-.22/l);this.z+=ez*(1-.22/l)}
const ey=wrap(this.syaw-this.yaw);this.yaw+=ey*(1-neg(damp(.2)*dt))}
this.shape(dt)}
shape(dt){const Q=this.q,H=this.h;this.base(this.f,this.mir,this.end(),Q,H);const y=damp(.11)/2,e=neg(y*dt),R=this.or,V=this.ov;
for(let b=0;b<NB;b++){const o=b*3;for(let k=0;k<3;k++){const j=V[o+k]+R[o+k]*y;R[o+k]=e*(R[o+k]+j*dt);V[o+k]=e*(V[o+k]-j*y*dt)}expq(q4,R[o],R[o+1],R[o+2]);qm(r4,0,Q,b*4,q4,0);Q[b*4]=r4[0];Q[b*4+1]=r4[1];Q[b*4+2]=r4[2];Q[b*4+3]=r4[3];qn(Q,b*4)}
for(let k=0;k<3;k++){const j=this.oh[3+k]+this.oh[k]*y;this.oh[k]=e*(this.oh[k]+j*dt);this.oh[3+k]=e*(this.oh[3+k]-j*y*dt);H[k]+=this.oh[k]}
this.head(dt);this.wave(dt);if(this.tch&&(this.tch.t+=dt)>this.tch.d)this.tch=null;this.plant(dt,!this.act||this.act.e.k=='kick')}
// arms: 'out' like an aeroplane, 'up', 'card', 'hold' the ball, 'over' the head for a throw-in, 'throw'. They swing from one to the next
wave(dt){
  this.armk+=((this.arms?1:0)-this.armk)*(1-Math.exp(-dt*(this.arms?9:6)));if(this.arms)this.armw=this.arms;if(this.armk<.01||!this.armw)return;
  const A=ARM[this.armw],Q=this.q,W=Mover.W3||(Mover.W3=new Float32Array(32)),N=this.armn||(this.armn=new Float32Array(16)),r=1-Math.exp(-dt*(this.armw=='throw'?20:12));
  for(const[s,c]of[[0,6],[1,10]]){const d=A[s];if(!d)continue;
    W.set(Q.subarray(0,4),0);qm(W,4,W,0,Q,4);qm(W,8,W,4,Q,8);qm(W,12,W,8,Q,12);qm(W,16,W,12,Q,c*4);
    for(let j=0;j<2;j++){const b=c+1+j,o=20+j*4,p=j?20:16,m=(s*2+j)*4,t=aim(b,d[j]);
      if(!N[m]&&!N[m+1]&&!N[m+2]&&!N[m+3]||this.armk<.12)for(let k=0;k<4;k++)N[m+k]=t[k];else{const g=N[m]*t[0]+N[m+1]*t[1]+N[m+2]*t[2]+N[m+3]*t[3]<0?-r:r;for(let k=0;k<4;k++)N[m+k]=N[m+k]*(1-r)+t[k]*g;qn(N,m)}
      qm(W,28,W,p,Q,b*4);const u=W[28]*N[m]+W[29]*N[m+1]+W[30]*N[m+2]+W[31]*N[m+3]<0?-this.armk:this.armk;for(let k=0;k<4;k++)W[o+k]=W[28+k]*(1-this.armk)+N[m+k]*u;qn(W,o);qc(Q,b*4,W,p,W,o);qn(Q,b*4)}}
}
// eyes on the ball
head(dt){let ty=0,tp=0;if(this.look&&(!this.act||this.act.e.k=='mood')){const dx=this.look.x-this.x,dz=this.look.z-this.z,d=Math.hypot(dx,dz);if(d>.6){const y=wrap(Math.atan2(dx,dz)-this.yaw);if(Math.abs(y)<2.3)ty=Math.max(-1.05,Math.min(1.05,y));tp=Math.max(this.look.up?-.62:-.35,Math.min(.45,Math.atan2(1.6-(this.look.y||0),d)-.08))}}
const k=1-Math.exp(-dt*5);this.lyaw+=(ty-this.lyaw)*k;this.lpit+=(tp-this.lpit)*k;if(Math.abs(this.lyaw)+Math.abs(this.lpit)<.01)return;
// turn neck and head in the player's own frame
const Q=this.q,W=Mover.W||(Mover.W=new Float32Array(88));let c=[0,1,2,3];W.set(Q.subarray(0,4),0);for(const b of[1,2,3])qm(W,b*4,W,(b-1)*4,Q,b*4);for(const[b,p,sh]of[[4,3,.38],[5,4,.62]]){qm(W,b*4,W,p*4,Q,b*4);const a=this.lyaw*sh/2,g=this.lpit*sh/2;q4[0]=Math.cos(a);q4[1]=0;q4[2]=Math.sin(a);q4[3]=0;const cc=Math.cos(this.lyaw),ss=Math.sin(this.lyaw);r4[0]=Math.cos(g);r4[1]=Math.sin(g)*cc;r4[2]=0;r4[3]=-Math.sin(g)*ss;const t=Mover.t4||(Mover.t4=new Float32Array(8));qm(t,0,q4,0,r4,0);qm(t,4,t,0,W,b*4);W[b*4]=t[4];W[b*4+1]=t[5];W[b*4+2]=t[6];W[b*4+3]=t[7];qc(Q,b*4,W,p*4,W,b*4);qn(Q,b*4)}}
// a foot goes to the ball: x, y, z in the stadium, there after `at` seconds and back again after d. The foot that is low and near does it; a leg that trails far behind is left alone
touch(x,y,z,d,at){
  const i=Math.min(Math.floor(this.f),this.end()-1),cn=DB.con[i],T=(at||.1);let best=-1,k=.72;
  for(let sd=0;sd<2;sd++){const t=joint(this,17+sd*4),bit=(this.mir?1-sd:sd)?2:1,e=Math.hypot(t[0]+this.vx*T-x,t[2]+this.vz*T-z)+t[1]*.7+(cn&bit?.12:0);if(e<k){k=e;best=sd}}
  if(best>=0)this.tch={x,y,z,t:0,d:d||.3,at:T,sd:best};
}
// a standing foot stays where it stands
plant(dt,hold){const Q=this.q,H=this.h,i=Math.min(Math.floor(this.f),this.end()-1),cn=DB.con[i],c=Math.cos(this.yaw),s=Math.sin(this.yaw),W=Mover.W2||(Mover.W2=new Float32Array(20)),P=Mover.P2||(Mover.P2=new Float32Array(15));
for(let sd=0;sd<2;sd++){const st=14+sd*4,bit=(this.mir?1-sd:sd)?2:1,on=hold&&!!(cn&bit),L=this.lk[sd];W.set(Q.subarray(0,4),0);let x=H[0],y=H[1],z=H[2],o=0;for(let b=st;b<st+4;b++){qv(v3,0,W,o,DB.off[b*3],DB.off[b*3+1],DB.off[b*3+2]);x+=v3[0];y+=v3[1];z+=v3[2];P[(b-st)*3]=x;P[(b-st)*3+1]=y;P[(b-st)*3+2]=z;qm(W,o+4,W,o,Q,b*4);o+=4}
const wx=this.x+x*c+z*s,wz=this.z-x*s+z*c;              // toe on the ground, in the stadium
let tx=wx,tz=wz;if(on){if(!L.on){L.on=true;L.x=wx+L.ox;L.z=wz+L.oz}tx=L.x;tz=L.z;let d=Math.hypot(tx-wx,tz-wz);if(d>.24){L.on=false;L.ox=tx-wx;L.oz=tz-wz;tx=wx;tz=wz;L.hold=.12}else{L.ox=tx-wx;L.oz=tz-wz}}else if(L.on){L.on=false}
if(!L.on){const e=Math.exp(-dt*11);L.ox*=e;L.oz*=e}
const h=this.tch;let ax=0,az=0,ay=0,w=0;
if(h&&h.sd==sd){                                          // where the ball is, seen from the toe
  const u=h.t<h.at?h.t/h.at:Math.max(0,1-(h.t-h.at)/(h.d-h.at));w=u*u*(3-2*u);const ex=h.x-wx-L.ox,ez=h.z-wz-L.oz,l=Math.hypot(ex,ez),r=l>.1?Math.min(l-.09,.34)/l:0;ax=ex*r*w;az=ez*r*w;
  ay=Math.max(-.22,Math.max(.05,h.y-.02)-(P[10]-DB.bind[17][1]))*w;if(w>.3)L.on=false;
}
const e=1-Math.exp(-dt*(w>0?38:20));L.tx+=(ax-L.tx)*e;L.ty+=(ay-L.ty)*e;L.tz+=(az-L.tz)*e;const gx=L.ox+L.tx,gz=L.oz+L.tz,up=L.ty;
const dx=gx*c-gz*s,dz=gx*s+gz*c,low=P[10]+up-DB.bind[17][1],dy=(low<0?-low:0)+up;if(Math.abs(dx)+Math.abs(dz)+dy<.002)continue;
// bend hip and knee so the ankle moves by that much
reach(Q,H,W,P,st,P[6]+dx,P[7]+dy,P[8]+dz)}}
}
const ARM={out:[[[1,.12,-.1],[1,.2,.1]],[[-1,.12,-.1],[-1,.2,.1]]],up:[[[.55,1,.1],[.25,1,.1]],[[-.55,1,.1],[-.25,1,.1]]],one:[null,[[-.3,1,.2],[-.05,1,.15]]],card:[null,[[-.35,.9,.35],[-.05,1,.25]]],hold:[[[.42,-.9,.35],[-.42,.10,1]],[[-.42,-.9,.35],[.42,.10,1]]],guard:[[[.8,-.75,.45],[.35,-.05,1]],[[-.8,-.75,.45],[-.35,-.05,1]]],over:[[[.42,.9,.12],[-.42,.35,-.85]],[[-.42,.9,.12],[.42,.35,-.85]]],throw:[[[.3,.62,.72],[-.12,.25,.96]],[[-.3,.62,.72],[.12,.25,.96]]],catch:[[[.4,-.1,.9],[-.35,.15,.93]],[[-.4,-.1,.9],[.35,.15,.93]]],back:[[[.6,-.2,.8],[.2,.1,.98]],[[-.8,.35,-.5],[-.35,.85,-.4]]],bowl:[[[.7,-.7,.1],[.3,-.5,.8]],[[-.3,.75,.6],[.02,.45,.9]]]},AIM={};
function aim(b,d){const k=b+'|'+d,h=AIM[k];if(h)return h;const r=[0,1,2].map(i=>DB.bind[b+1][i]-DB.bind[b][i]),l=Math.hypot(...r),m=Math.hypot(...d),u=r.map(v=>v/l),w=d.map(v=>v/m),c=A3(u,w),q=new Float32Array([1+u[0]*w[0]+u[1]*w[1]+u[2]*w[2],...c]);qn(q,0);return AIM[k]=q}
const A3=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
function reach(Q,H,W,P,st,tx,ty,tz){const hx=P[0],hy=P[1],hz=P[2],kx=P[3],ky=P[4],kz=P[5],ax=P[6],ay=P[7],az=P[8],l1=Math.hypot(kx-hx,ky-hy,kz-hz),l2=Math.hypot(ax-kx,ay-ky,az-kz);let ex=tx-hx,ey=ty-hy,ez=tz-hz,d=Math.hypot(ex,ey,ez),mx=(l1+l2)*.9985;if(d>mx){ex*=mx/d;ey*=mx/d;ez*=mx/d;d=mx}
const ux=ax-hx,uy=ay-hy,uz=az-hz,d0=Math.hypot(ux,uy,uz),ang=(a,b,c)=>Math.acos(Math.max(-1,Math.min(1,(a*a+b*b-c*c)/(2*a*b))));
// knee: open or close
let n=A3([kx-hx,ky-hy,kz-hz],[ax-kx,ay-ky,az-kz]),ln=Math.hypot(...n);if(ln<1e-5){n=[1,0,0];ln=1}n=n.map(v=>v/ln);const k0=ang(l1,l2,d0),k1=ang(l1,l2,d),h0=ang(l1,d0,l2),h1=ang(l1,d,l2),turn=(a,o)=>{const s=Math.sin(a/2);o[0]=Math.cos(a/2);o[1]=n[0]*s;o[2]=n[1]*s;o[3]=n[2]*s};
const T=reach.t||(reach.t=new Float32Array(24));turn(h0-h1,T);                      // thigh in the plane of the leg
qm(T,4,T,0,W,4);turn((h0-h1)+(k0-k1),T);qm(T,8,T,0,W,8);
// swing the whole leg so the ankle lies on the line to the target
qv(v3,0,T,4,DB.off[(st+1)*3],DB.off[(st+1)*3+1],DB.off[(st+1)*3+2]);let mxx=v3[0],my=v3[1],mz=v3[2];qv(v3,0,T,8,DB.off[(st+2)*3],DB.off[(st+2)*3+1],DB.off[(st+2)*3+2]);mxx+=v3[0];my+=v3[1];mz+=v3[2];const lm=Math.hypot(mxx,my,mz),cx=my*ez-mz*ey,cy=mz*ex-mxx*ez,cz=mxx*ey-my*ex;T[0]=lm*d+mxx*ex+my*ey+mz*ez;T[1]=cx;T[2]=cy;T[3]=cz;qn(T,0);qm(T,12,T,0,T,4);qm(T,16,T,0,T,8);
qc(Q,st*4,W,0,T,12);qc(Q,(st+1)*4,T,12,T,16);qc(Q,(st+2)*4,T,16,W,12);qn(Q,st*4);qn(Q,(st+1)*4);qn(Q,(st+2)*4)}
function feetNow(m,q){for(let k=0;k<15;k++)q[k]=0;const W=new Float32Array(20),Q=m.q;for(let sd=0;sd<2;sd++){const st=14+sd*4;W.set(Q.subarray(0,4),0);let x=m.h[0],y=m.h[1],z=m.h[2],o=0;for(let b=st;b<st+3;b++){qv(v3,0,W,o,DB.off[b*3],DB.off[b*3+1],DB.off[b*3+2]);x+=v3[0];y+=v3[1];z+=v3[2];qm(W,o+4,W,o,Q,b*4);o+=4}q[sd*3]=x;q[sd*3+1]=y;q[sd*3+2]=z}const c=Math.cos(m.yaw),s=Math.sin(m.yaw),vx=m.vx*c-m.vz*s,vz=m.vx*s+m.vz*c;q[6]=q[9]=q[12]=vx;q[8]=q[11]=q[14]=vz;for(let k=0;k<15;k++)q[k]=(q[k]-DB.mean[k])*DB.w[k]}
// a joint's place in the stadium, or the place of the point p that is fixed to it: [0,0,1] of the head = a metre in front of his face
function joint(m,b,p){const ch=[];for(let k=b;k>=0;k=PAR[k])ch.unshift(k);const W=joint.w||(joint.w=new Float32Array(8));W.set(m.q.subarray(0,4),0);let x=m.h[0],y=m.h[1],z=m.h[2];for(let k=1;k<ch.length;k++){const j=ch[k];qv(v3,0,W,0,DB.off[j*3],DB.off[j*3+1],DB.off[j*3+2]);x+=v3[0];y+=v3[1];z+=v3[2];qm(W,4,W,0,m.q,j*4);W.copyWithin(0,4,8)}if(p){qv(v3,0,W,0,p[0],p[1],p[2]);x+=v3[0];y+=v3[1];z+=v3[2]}const c=Math.cos(m.yaw),s=Math.sin(m.yaw);return[m.x+x*c+z*s,y,m.z-x*s+z*c]}
// how far a piece carries the player: shift and turn between two of its pictures, seen from the start
function carry(e,a,b,mir,turn){let x=0,z=0,y=0;const sg=mir?-1:1,n=b-a;for(let i=0;i<n;i++){const j=(e.a+a+i)*3,g=u=>u*u*(3-2*u),yy=y+(turn||0)*g(i/n),c=Math.cos(yy),s=Math.sin(yy),vx=DB.r[j]*sg,vz=DB.r[j+1];x+=(vx*c+vz*s)/FPS;z+=(-vx*s+vz*c)/FPS;y+=DB.r[j+2]*sg/FPS}return[x,z,y+(turn||0)]}
return{init,DB,Mover,joint,carry,wrap,search,pose}})();
if(typeof module!='undefined')module.exports=MO;
