// What the viewer sees: the men, the cameras, the replays.
var VIEW=(function(){
const T=THREE,cl=(v,a,b)=>v<a?a:v>b?b:v,H=Math.hypot,PI=Math.PI;
function make(canvas,q){q=q||{};const R=new T.WebGLRenderer({canvas,antialias:q.aa!==false,powerPreference:'high-performance',preserveDrawingBuffer:!!q.keep});R.outputEncoding=T.sRGBEncoding;R.toneMapping=T.ACESFilmicToneMapping;R.toneMappingExposure=1.12;R.shadowMap.enabled=true;R.shadowMap.type=T.PCFSoftShadowMap;
const S=new T.Scene();S.background=new T.Color('#06090b');S.fog=new T.Fog('#0a1013',85,230);ST.pitch(S);const nets=[ST.goal(S,1),ST.goal(S,-1)],fl=ST.flags(S),ball=ST.ball(S),lit=ST.light(S,q.shadow||2048),C=new T.PerspectiveCamera(16,1.3,1,300);
const V={R,S,C,men:[],crowd:null,ratio:q.ratio||Math.min(2,window.devicePixelRatio||1),w:0,h:0,zoom:1,mode:'tv'};let G=null,cam={p:[0,18,66],t:[0,1,0],f:16},blob;
const old=[];V.ring=new T.Mesh(new T.RingGeometry(.40,.50,40).rotateX(-PI/2),new T.MeshBasicMaterial({color:'#ffffff',transparent:true,opacity:0,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2}));V.ring.visible=false;S.add(V.ring);
V.teams=(t,men)=>{V.ink=t.map(x=>x.c);V.ringS=null;for(const o of old.splice(0)){S.remove(o);if(o.geometry&&!o.isSkinnedMesh)o.geometry.dispose()}V.men=[];if(V.crowdG){S.remove(V.crowdG);V.crowd.free();V.crowdG.traverse(o=>{if(o.isMesh){o.geometry.dispose();o.material.dispose()}})}for(const x of V.trash||[])x.dispose();V.trash=[];const g=new T.Group();V.crowd=ST.stands(g,t[0].crowd,t[1].crowd);S.add(g);V.crowdG=g;
const kits=t.map(x=>PL.kit(x.kit)),gk=t.map(x=>PL.kit(x.keeper,512)),rf=PL.kit({shirt:'#17181a',trim:'#d9e021',shorts:'#17181a',socks:'#17181a',ink:'#17181a',boots:'#151515'},512);
V.trash.push(...kits,...gk,rf);// a mixed squad: faces and skin tones shared out so that neighbours differ
const heads=[[4,1],[3,1],[7,1],[0,1],[1,1],[2,1],[5,1],[8,1],[7,.66],[3,.82],[6,1],[9,1],[10,1],[11,1],[2,.74],[7,.8],[5,.9],[0,1]];let k=Math.floor(Math.random()*18);const five=[1,5,7,11,13][Math.floor(Math.random()*5)];
for(const s of[0,1])for(let i=0;i<11;i++){const h=heads[k%18];k+=five;const m=PL.man({kit:i?kits[s]:gk[s],ink:i?t[s].kit.ink:t[s].keeper.ink,n:GAME.NUM[i],head:h[0],tone:h[1]});m.mesh.scale.setScalar(i==0?1.04:i==2||i==3||i==9?1.03:.97+((i*7)%5)*.012);m.mesh.receiveShadow=true;S.add(m.mesh);old.push(m.mesh);V.trash.push(m.mesh.material,m.mesh.skeleton);V.men.push(m)}
const r=PL.man({kit:rf,ink:'#17181a',n:0,head:10,tone:1});r.u.num.value.set(-1,20,0,0);r.mesh.receiveShadow=true;S.add(r.mesh);old.push(r.mesh);V.trash.push(r.mesh.material,r.mesh.skeleton);V.men.push(r);
V.card=new T.Mesh(new T.PlaneGeometry(.085,.12),new T.MeshBasicMaterial({color:'#f5d21c',side:T.DoubleSide}));V.card.visible=false;S.add(V.card);old.push(V.card)};
V.size=(w,h)=>{if(w==V.w&&h==V.h&&V.pr==V.ratio)return;V.w=w;V.h=h;V.pr=V.ratio;R.setPixelRatio(V.ratio);R.setSize(w,h,false);C.aspect=w/h};
V.game=g=>{G=g;V.rec=[];V.rt=0;V.rp=null;V.netE=[null,null];nets.forEach(n=>n.hit={y:1,z:0,t:9,a:0})};
// for a slower phone: a soft round patch under each man in place of worked-out shadows
V.simple=()=>{V.flat=true;lit.L.castShadow=false;const c=document.createElement('canvas');c.width=c.height=64;const x=c.getContext('2d'),g=x.createRadialGradient(32,32,2,32,32,31);g.addColorStop(0,'rgba(0,0,0,.62)');g.addColorStop(.55,'rgba(0,0,0,.30)');g.addColorStop(1,'rgba(0,0,0,0)');x.fillStyle=g;x.fillRect(0,0,64,64);
blob=new T.InstancedMesh(new T.PlaneGeometry(1.25,1.25).rotateX(-PI/2),new T.MeshBasicMaterial({map:new T.CanvasTexture(c),transparent:true,depthWrite:false}),24);blob.frustumCulled=false;S.add(blob)};
// ---- memory of the last seconds, for the replay
const W=95;V.keep=dt=>{V.rt+=dt;if(V.rt<1/30)return;V.rt-=1/30;const f=new Float32Array(3+23*W);f[0]=G.B.x;f[1]=G.B.y;f[2]=G.B.z;G.all.forEach((p,i)=>{const o=3+i*W,M=p.M;f[o]=M.x;f[o+1]=M.z;f[o+2]=M.yaw;f[o+3]=M.h[0];f[o+4]=M.h[1];f[o+5]=M.h[2];f.set(M.q,o+6)});f.time=G.time;V.rec.push(f);if(V.rec.length>330)V.rec.shift()};
V.replay=shot=>{const r=V.rec,i0=r.findIndex(f=>f.time>=shot.t-1.9),i1=r.findIndex(f=>f.time>=shot.t+1.75);if(i0<0)return;G.rp={i:i0,e:i1<0?r.length-1:i1,shot,cam:window.RC||(Math.random()<.5?'behind':'side')};G.snap=true;V.note&&V.note('Replay')};
const wear=(m,x,z,yaw,h,q,o)=>{const b=m.bones;for(let k=0;k<22;k++){const j=o+k*4;b[k].quaternion.set(q[j+1],q[j+2],q[j+3],q[j])}b[0].position.set(h[0],h[1],h[2]);m.mesh.position.set(x,0,z);m.mesh.rotation.y=yaw};
const hh=[0,0,0];let bx=0,by=0,bz=0,look=[0,0];
V.pose=dt=>{if(G.rp){const p=G.rp;p.i+=dt*30*.52;if(p.i>=p.e){G.rp=null;G.snap=true;return V.pose(0)}const i=Math.floor(p.i),u=p.i-i,a=V.rec[i],b=V.rec[Math.min(i+1,V.rec.length-1)],mix=(k)=>a[k]+(b[k]-a[k])*u;ball.to(bx=mix(0),by=mix(1),bz=mix(2),dt);const Q=V.Q||(V.Q=new Float32Array(88));
for(let n=0;n<23;n++){const o=3+n*W;V.men[n].mesh.visible=!G.all[n].off;let y=b[o+2]-a[o+2];y=Math.atan2(Math.sin(y),Math.cos(y));for(let k=0;k<3;k++)hh[k]=mix(o+3+k);for(let k=0;k<88;k+=4){const A=o+6+k;let s=a[A]*b[A]+a[A+1]*b[A+1]+a[A+2]*b[A+2]+a[A+3]*b[A+3]<0?-u:u,l=0;for(let j=0;j<4;j++){Q[k+j]=a[A+j]*(1-u)+b[A+j]*s;l+=Q[k+j]**2}l=1/Math.sqrt(l);for(let j=0;j<4;j++)Q[k+j]*=l}wear(V.men[n],mix(o),mix(o+1),a[o+2]+y*u,hh,Q,0)}}
else{ball.to(bx=G.B.x,by=G.B.y,bz=G.B.z,dt);G.all.forEach((p,n)=>{V.men[n].mesh.visible=!p.off;wear(V.men[n],p.M.x,p.M.z,p.M.yaw,p.M.h,p.M.q,0)});V.card.visible=!!G.cardup;if(G.cardup){V.card.material.color.set(G.cardup=='red'?'#d8232a':'#f5d21c').convertSRGBToLinear();const j=MO.joint(G.ref.M,13);V.card.position.set(j[0],j[1]+.14,j[2]);V.card.rotation.y=G.ref.M.yaw+.2}}
if(blob){const q=V.m4||(V.m4=new T.Matrix4());V.men.forEach((m,n)=>{const k=m.mesh.visible?1:0;blob.setMatrixAt(n,q.makeScale(k,k,k).setPosition(m.mesh.position.x+.12,.014,m.mesh.position.z-.14))});const e=.34+cl(by,0,6)*.12;blob.setMatrixAt(23,q.makeScale(e,1,e).setPosition(bx+.02,.013,bz-.02));blob.instanceMatrix.needsUpdate=true}
for(let k=0;k<2;k++)if(G.nets[k]){if(!G.rp||Math.abs(bx)>53.5){nets[k].hit={...G.nets[k]};if(!G.rp)G.nets[k]=null}}
if(!G.rp)for(let k=0;k<2;k++)nets[k].step(dt);else{const k=G.rp.shot.a>0?0:1;if(Math.abs(bx)>53.7&&!G.rp.hit){G.rp.hit=1;nets[k].hit={y:cl(by,.3,2.2),z:bz,t:0,a:.75}}nets[k].step(dt*.52)}
fl.step(G.time+(G.rp?G.rp.i/30:0));V.crowd.step(dt)};
// ---- cameras. `wide` = how many metres of the pitch the picture shows from left to right
V.shoot=dt=>{
  const a=V.w/V.h||1.3,m=G.rp?'replay':G.view=='tv'?(V.mode=='near'?'near':'tv'):G.view,free=G.B.st=='free'&&!G.rp,lead=t=>free&&!G.look?cl(G.B.vx*t,-6,6):0,qx=G.look&&!G.rp?G.look.x:bx,qz=G.look&&!G.rp?G.look.z:bz;let P,L,wide,k=2.4,fast=2.6;
  if(m=='replay'){const s=G.rp.shot,g=s.a*52.5;
    if(G.rp.cam=='behind'){const c=Math.sign(s.z||1);P=[s.a*60.5,3.6,-c*6.5];L=[g-s.a*cl(Math.abs(g-bx)*.75,0,18),.9+by*.25,cl(bz*.8,-10,10)];wide=8+7*a}
    else{const c=-Math.sign(s.z||1);P=[s.a*55.2,5.2,c*15.5];L=[g-s.a*cl(Math.abs(g-bx)*.62,0,13),.7+by*.2,cl(bz*.72+c*.6,-7.5,7.5)];wide=7+6.5*a}fast=6}
  else if(m=='party'&&G.star){const M=G.star.M,v=H(M.vx,M.vz),d=v>1?Math.atan2(M.vx,M.vz):M.yaw;V.pd=V.pd==null||G.snap?d:V.pd+Math.atan2(Math.sin(d-V.pd),Math.cos(d-V.pd))*Math.min(1,dt*1.2);const e=V.pd+.42;P=[cl(M.x+Math.sin(e)*8.4,-56.4,56.4),1.9,cl(M.z+Math.cos(e)*8.4,-37.6,60)];L=[M.x,1.12,M.z];wide=2.2+3.1*a;fast=4;k=3.2}
  else if(m=='corner'&&G.star){const A=G.A(G.own),g=Math.sign(G.star.M.z);P=[A*58.3,1.95,g*39.4];L=[A*44,.95,g*8];wide=37}          // low behind the flag: the taker near, the box in front of him
  else if(m=='near'&&G.view=='near'&&G.star){const f=G.star.M;P=[f.x*.94+2,3.4,f.z+15];L=[f.x,1,f.z];wide=3.4+3.4*a}
  else if(m=='near'){const x=cl(qx+lead(.3),-49,49);P=[x*.93,13.5,qz*.82+31];L=[x,.4+by*.15,Math.max(qz-1.6,-25)];wide=7+9.4*a}
  else{const x=cl(qx+lead(.42),-46,46),n=cl((Math.abs(qx)-24)/16,0,1);P=[x*.86,24.5,51+qz*.32];L=[x-Math.sign(x)*n*1.5,.2+by*.12,qz>0?qz*.86-1.5:Math.max(qz*.52-1.5,-13.5)];wide=(10.5+15.5*a)*(1-.1*n);k=2;fast=2.2}
  ball.m.scale.setScalar(m=='tv'?1.5:m=='corner'||m=='near'&&G.view!='near'?1.25:1);
  const D=H(P[0]-L[0],P[1]-L[1],P[2]-L[2]);let F=Math.atan(wide/a/2/D)*360/PI/V.zoom;
  const jump=V.lastm!=m&&V.lastm!=null&&(['party','replay','corner'].includes(m)||['party','replay','corner'].includes(V.lastm)||G.view=='near'||V.lastv=='near');V.lastm=m;V.lastv=G.view;
  if(G.snap||jump){cam.p=P.slice();cam.t=L.slice();cam.f=F;G.snap=false}
  else{const u=1-Math.exp(-dt*k),w=1-Math.exp(-dt*fast);for(let i=0;i<3;i++){cam.p[i]+=(P[i]-cam.p[i])*u;cam.t[i]+=(L[i]-cam.t[i])*w}cam.f+=(F-cam.f)*u}
  C.position.set(...cam.p);C.lookAt(...cam.t);C.fov=cam.f;C.updateProjectionMatrix();
  const d=H(cam.p[0]-cam.t[0],cam.p[1]-cam.t[1],cam.p[2]-cam.t[2]),r=cl(d*Math.tan(cam.f*PI/360)*a*1.2+3,9,30);lit.at(cam.t[0],cam.t[2]-(m=='tv'?2:0),r);
  // the ring under the man on the ball
  const p=!G.rp&&G.view=='tv'&&G.mode=='play'&&G.B.p,g=V.ring;if(p){g.position.set(p.M.x,.02,p.M.z);if(V.ringS!==p.s){V.ringS=p.s;g.material.color.set(V.ink[p.s]).convertSRGBToLinear()}}g.material.opacity+=((p?.85:0)-g.material.opacity)*Math.min(1,dt*10);g.visible=g.material.opacity>.03};
V.draw=()=>R.render(S,C);return V}
return{make}})();
