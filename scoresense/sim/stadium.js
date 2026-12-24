// The ground: pitch, goals with nets that move, stands, boards, light and shadow, and the ball.
var ST=(function(){
const T=THREE,rn=(a,b)=>a+Math.random()*(b-a),pick=a=>a[Math.floor(Math.random()*a.length)];
const cv=(w,h,f)=>{const c=document.createElement('canvas');c.width=w;c.height=h;f(c.getContext('2d'));const t=new T.CanvasTexture(c);t.encoding=T.sRGBEncoding;return t};
function pitch(S){const N=cv(256,256,x=>{const d=x.createImageData(256,256);for(let i=0;i<65536;i++){const v=128+rn(-46,46);d.data[i*4]=v;d.data[i*4+1]=128+rn(-60,60);d.data[i*4+2]=v;d.data[i*4+3]=255}x.putImageData(d,0,0);x.globalAlpha=.5;for(let k=0;k<3;k++){x.filter='blur('+(k+1)+'px)';x.drawImage(x.canvas,0,0)}});N.encoding=T.LinearEncoding;N.wrapS=N.wrapT=T.RepeatWrapping;
const m=new T.MeshLambertMaterial({color:'#ffffff'});m.extensions={derivatives:true};m.onBeforeCompile=s=>{s.uniforms.N={value:N};s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying vec2 vP;').replace('#include <begin_vertex>','#include <begin_vertex>\nvP=(modelMatrix*vec4(position,1.)).xz;');
s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
varying vec2 vP;uniform sampler2D N;
float ln(float d){float a=max(fwidth(d),1e-4);return clamp((.062-abs(d))/a+.5,0.,1.)*min(1.,.14/a+.25);}`).replace('#include <map_fragment>',`
vec2 p=vP,q=abs(vP);float st=step(.5,fract(p.x/10.5+.25)),cr=step(.5,fract(p.y/11.33+.25));
float n1=texture2D(N,p*.37).r-.5,n2=texture2D(N,p*.043+.3).g-.5,n3=texture2D(N,p*2.1).r-.5,far=clamp(1.-fwidth(p.x)*7.,0.,1.);
vec3 g=mix(vec3(.030,.092,.020),vec3(.038,.113,.025),st);g*=1.+.05*(cr-.5)+n2*.34+(n1*.42+n3*.50)*far;
g=mix(g,vec3(.085,.085,.036),clamp((.5-length((p-vec2(sign(p.x)*50.6,0.))*vec2(.5,.22)))*.55,0.,.28));
float L=0.,inx=step(q.x,52.56),iny=step(q.y,34.06);
L=max(L,ln(q.x-52.5)*iny);L=max(L,ln(q.y-34.)*inx);L=max(L,ln(p.x)*iny);
float r=length(p);L=max(L,ln(r-9.15));L=max(L,step(r,.16));
L=max(L,ln(q.x-36.)*step(q.y,20.2));L=max(L,ln(q.y-20.15)*step(36.,q.x)*inx);
L=max(L,ln(q.x-47.)*step(q.y,9.2));L=max(L,ln(q.y-9.15)*step(47.,q.x)*inx);
float a=length(vec2(q.x-41.5,p.y));L=max(L,ln(a-9.15)*step(q.x,36.));L=max(L,step(a,.14));
L=max(L,ln(length(vec2(q.x-52.5,q.y-34.))-1.)*inx*iny);
g=mix(g,vec3(.52,.56,.52)*(1.+n1*.5*far),L*.93);
float out_=max(q.x-57.5,q.y-39.);g=mix(g,vec3(.016,.024,.023),smoothstep(0.,.25,out_));
diffuseColor.rgb*=g;`)};
const g=new T.Mesh(new T.PlaneGeometry(150,110),m);g.rotation.x=-Math.PI/2;g.receiveShadow=true;S.add(g);return g}
function goal(S,side){const G=new T.Group();G.position.x=side*52.5;S.add(G);const w=new T.MeshPhongMaterial({color:'#f4f4f4',specular:'#444444'}),cyl=(l,x,y,z,rx,rz,r)=>{const o=new T.Mesh(new T.CylinderGeometry(r||.06,r||.06,l,12),w);o.position.set(x,y,z);o.rotation.set(rx||0,0,rz||0);o.castShadow=true;G.add(o)};
for(const z of[-3.66,3.66])cyl(2.5,0,1.25,z);cyl(7.44,0,2.5,0,Math.PI/2);const d=2.0,dk=new T.MeshLambertMaterial({color:'#8a9690'});
const net=cv(64,64,x=>{x.clearRect(0,0,64,64);x.strokeStyle='rgba(255,255,255,.85)';x.lineWidth=5;x.strokeRect(0,0,64,64)});net.wrapS=net.wrapT=T.RepeatWrapping;net.anisotropy=4;
const mk=(W,H,nx,ny,f,rx,ry)=>{const g=new T.PlaneGeometry(W,H,nx,ny),t=net.clone();t.needsUpdate=true;t.repeat.set((rx||W)/.2,(ry||H)/.2);const o=new T.Mesh(g,new T.MeshBasicMaterial({map:t,transparent:true,side:T.DoubleSide,depthWrite:false,opacity:.62}));f(o,g);G.add(o);return o};
// back, roof and sides as one bendable sheet each
const back=mk(7.32,2.5,28,10,(o,g)=>{const p=g.attributes.position;for(let i=0;i<p.count;i++){const z=p.getX(i),y=p.getY(i)+1.25,u=y/2.5;p.setXYZ(i,side*(d-.55*u*u),y,z)}});
mk(7.32,1.5,20,5,(o,g)=>{const p=g.attributes.position;for(let i=0;i<p.count;i++){const z=p.getX(i),u=(p.getY(i)+.75)/1.5;p.setXYZ(i,side*(d-.55)*u,2.5-.10*Math.sin(u*Math.PI),z)}});
for(const s of[-1,1])mk(1,1,5,8,(o,g)=>{const p=g.attributes.position;for(let i=0;i<p.count;i++){const u=p.getX(i)+.5,v=p.getY(i)+.5,y=v*2.5;p.setXYZ(i,side*u*(d-.55*v*v),y,s*3.66)}},2,2.5);
const base=back.geometry.attributes.position.array.slice();return{back,base,hit:null,step(dt){if(!this.hit)return;const h=this.hit,p=back.geometry.attributes.position;h.t+=dt;const a=h.a*Math.exp(-h.t*2.6)*(.35+.65*Math.cos(h.t*13)*Math.exp(-h.t*2)+(h.t<.12?0:0));for(let i=0;i<p.count;i++){const y=base[i*3+1],z=base[i*3+2],e=Math.exp(-((y-h.y)**2/.9+(z-h.z)**2/2.2))*Math.min(1,y/.5+.35);p.setX(i,base[i*3]+side*a*e)}p.needsUpdate=true;if(h.t>2.6)this.hit=null}}}
function stands(S,home,away){const skin=['#e6b48c','#c98d62','#8a5a3a','#5a3824','#d9a47c'],W=1024,H=512,neutral=['#26313c','#3a4652','#5b6670','#8d959b','#c9ced1','#33271f','#6d5a48','#a8a39a','#1d232a'];
const crowd=(col,mix)=>cv(W,H,x=>{x.fillStyle='#0c1112';x.fillRect(0,0,W,H);const rows=16,rh=H/rows;for(let r=0;r<rows;r++){const y=r*rh,n=54;x.fillStyle='#151d1f';x.fillRect(0,y+rh*.82,W,rh*.2);for(let i=0;i<n;i++){if(Math.random()<.05)continue;const px=(i+.5+(r%2)*.5)*W/n%W+rn(-1.6,1.6),py=y+rh*.30+rn(-2.5,2.5),c=Math.random()<mix?pick(col):pick(neutral),up=Math.random()<.07;
x.fillStyle=c;x.beginPath();x.moveTo(px-8.2,y+rh);x.quadraticCurveTo(px-8.6,py+7,px-3.5,py+5.4);x.lineTo(px+3.5,py+5.4);x.quadraticCurveTo(px+8.6,py+7,px+8.2,y+rh);x.fill();const sk=pick(skin);if(up){x.strokeStyle=sk;x.lineWidth=2.6;x.beginPath();x.moveTo(px-7,py+9);x.lineTo(px-9,py-7);x.moveTo(px+7,py+9);x.lineTo(px+9,py-7);x.stroke()}
x.fillStyle=sk;x.beginPath();x.ellipse(px,py,3.9,4.9,0,0,7);x.fill();x.fillStyle=pick(['#15100c','#2a1c12','#4a3320','#6d5232','#101010']);x.beginPath();x.ellipse(px,py-2.1,4.1,3.3,0,Math.PI,0);x.fill()}
const g=x.createLinearGradient(0,y,0,y+rh);g.addColorStop(0,'rgba(0,0,0,.30)');g.addColorStop(.35,'rgba(0,0,0,0)');g.addColorStop(1,'rgba(0,0,0,.42)');x.fillStyle=g;x.fillRect(0,y,W,rh)}});
const A=crowd(home,.62),B=crowd(away,.70);for(const t of[A,B]){t.wrapS=T.RepeatWrapping;t.wrapT=T.RepeatWrapping;t.anisotropy=8}
const uvs=(g,ku,kv,ou)=>{const a=g.attributes.uv;for(let i=0;i<a.count;i++)a.setXY(i,a.getX(i)*ku+(ou||0),a.getY(i)*kv)},mats=[];
const tier=(tex,len,y0,y1,d0,d1,x,z,ry,dim,off)=>{const sl=Math.hypot(y1-y0,d1-d0),pg=new T.PlaneGeometry(len,sl);uvs(pg,len/28,sl/13.2,off);const o=new T.Mesh(pg,new T.MeshBasicMaterial({map:tex,color:new T.Color(dim,dim,dim*1.03)}));const g=new T.Group();g.position.set(x,0,z);g.rotation.y=ry;o.position.set(0,(y0+y1)/2,-(d0+d1)/2);o.rotation.x=-Math.atan2(d1-d0,y1-y0);g.add(o);S.add(g);return g};
const flat=(c,w,h,x,y,z,ry,rx,sd)=>{const o=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({color:c,side:sd==null?T.DoubleSide:sd}));o.position.set(x,y,z);o.rotation.set(rx||0,ry||0,0);S.add(o);return o};
const ring=[[0,-41.2,0,126],[-60.2,0,Math.PI/2,86],[60.2,0,-Math.PI/2,86],[0,41.2,Math.PI,126]];
ring.forEach(([x,z,ry,len],i)=>{const a=i==2?B:A,F=i==3?T.FrontSide:T.DoubleSide;tier(a,len,1.7,10.5,0,15,x,z,ry,.50,i*.21);tier(i==2?B:A,len+22,14.2,27,15.5,31,x,z,ry,.30,i*.37+.4);
const c=Math.cos(ry),s=Math.sin(ry),at=(d,y)=>[x-s*d,y,z-c*d];let p=at(15.2,12.4);flat('#141c1e',len+20,3.7,p[0],p[1],p[2],ry,0,F);p=at(14.9,12.5);const led=flat('#1fd36e',len+14,.16,p[0],14.05,p[2],ry,0,F);p=at(31.5,29.5);flat('#0c1112',len+40,7,p[0],p[1],p[2],ry,0,F);if(i!=3){p=at(24,31.6);flat('#10171a',len+36,18,p[0],p[1],p[2],ry,0).rotation.set(Math.PI/2,0,-ry)}
for(let k=-3;k<=3;k++){p=at(15.6,30.9);flat('#ffffff',9,1.0,p[0]+c*k*len/7.2,p[1],p[2]-s*k*len/7.2,ry,0,F)}});
// corners between the stands
for(const sx of[-1,1])for(const sz of[-1,1]){const r=sz<0?-sx*Math.PI/4:-sx*Math.PI*.75;tier(sx>0?B:A,30,1.7,10.5,0,15,sx*60.5,sz*41.5,r,.44,.6);tier(sx>0?B:A,56,14.2,27,15.5,31,sx*60.5,sz*41.5,r,.27,.1)}
// boards: a light strip that slowly runs
const adc=cv(2048,64,x=>{const W=2048,s=['ProofPick','18+  Play responsibly','ProofPick','Free football and basketball predictions'];const bg=['#062b1f','#0f1a17','#1fd36e','#0f1a17'],fg=['#1fd36e','#e8f0ea','#04342c','#9fe8c0'];for(let i=0;i<4;i++){x.fillStyle=bg[i];x.fillRect(i*W/4,0,W/4,64);x.fillStyle=fg[i];x.font='600 '+(s[i].length>24?24:s[i].length>12?32:40)+'px sans-serif';x.textAlign='center';x.fillText(s[i],(i+.5)*W/4,s[i].length>24?40:46)}});adc.wrapS=T.RepeatWrapping;adc.anisotropy=8;
const board=(len,x,z,ry)=>{const pg=new T.PlaneGeometry(len,.95);uvs(pg,len/40,1);const m=new T.Mesh(pg,new T.MeshBasicMaterial({map:adc}));m.position.set(x,.5,z);m.rotation.y=ry;S.add(m);};
board(118,0,-38.6,0);board(118,0,38.6,Math.PI);board(33,-57.2,-20.6,Math.PI/2);board(33,-57.2,20.6,Math.PI/2);board(33,57.2,-20.6,-Math.PI/2);board(33,57.2,20.6,-Math.PI/2);
let tm=0,joy=0;return{cheer(v){joy=v},step(dt){adc.offset.x=(adc.offset.x+dt*.012)%1;tm+=dt;joy=Math.max(0,joy-dt*.16);[A,B].forEach((t,i)=>{t.offset.y=joy>0?-Math.abs(Math.sin(tm*7+i))*.0075*Math.min(1,joy*2):0})},free(){A.dispose();B.dispose();adc.dispose()}}}
function flags(S){const m=new T.MeshLambertMaterial({color:'#f3d13b',side:T.DoubleSide}),p=new T.MeshLambertMaterial({color:'#e9e9e9'}),F=[];for(const x of[-52.5,52.5])for(const z of[-34,34]){const o=new T.Mesh(new T.CylinderGeometry(.022,.022,1.5,6),p);o.position.set(x,.75,z);o.castShadow=true;S.add(o);const g=new T.PlaneGeometry(.46,.32,6,1);g.translate(.23,0,0);const f=new T.Mesh(g,m);f.position.set(x,1.32,z);S.add(f);F.push(f)}return{step(t){for(const f of F){const p=f.geometry.attributes.position;for(let i=0;i<p.count;i++){const x=p.getX(i);p.setZ(i,Math.sin(x*11-t*7+f.position.z)*x*.22)}p.needsUpdate=true}}}}
function ball(S){const v=[],t=(1+Math.sqrt(5))/2;for(const a of[-1,1])for(const b of[-t,t]){v.push([0,a,b],[a,b,0],[b,0,a])}const V=v.map(p=>new T.Vector3(...p).normalize()),tx=cv(512,256,x=>{const d=x.createImageData(512,256),P=new T.Vector3();for(let j=0;j<256;j++)for(let i=0;i<512;i++){const u=i/512*Math.PI*2,w=j/256*Math.PI;P.set(-Math.cos(u)*Math.sin(w),Math.cos(w),Math.sin(u)*Math.sin(w));let a=-1,b=-1;for(const q of V){const k=P.dot(q);if(k>a){b=a;a=k}else if(k>b)b=k}const o=(j*512+i)*4,pen=a>.927,sm=Math.abs(a-b)<.018||Math.abs(a-.927)<.008,c=pen?28:sm?168:244;d.data[o]=c;d.data[o+1]=c;d.data[o+2]=pen?34:c;d.data[o+3]=255}x.putImageData(d,0,0)});tx.anisotropy=4;
const m=new T.Mesh(new T.SphereGeometry(.112,24,16),new T.MeshPhongMaterial({map:tx,specular:'#333333',shininess:30}));m.castShadow=true;S.add(m);const ax=new T.Vector3(),q=new T.Quaternion();return{m,to(x,y,z,dt){const dx=x-m.position.x,dy=y-m.position.y,dz=z-m.position.z,d=Math.hypot(dx,dz);if(d>1e-5&&d<3){ax.set(dz/d,0,-dx/d);q.setFromAxisAngle(ax,Math.min(d/.112,1.2));m.quaternion.premultiply(q)}m.position.set(x,y,z)}}}
function light(S,size){S.add(new T.HemisphereLight('#dbe8ff','#3d5a35',.62));const L=new T.DirectionalLight('#fff8ec',1.18);L.castShadow=true;L.shadow.mapSize.set(size,size);L.shadow.bias=-.0007;L.shadow.normalBias=.02;const c=L.shadow.camera;c.near=10;c.far=110;S.add(L,L.target);const M=new T.DirectionalLight('#cfe0ff',.42);M.position.set(30,30,-40);S.add(M);let last=0;
return{L,at(x,z,r){const k=2*r/size;x=Math.round(x/k)*k;z=Math.round(z/k)*k;L.target.position.set(x,0,z);L.position.set(x-20,46,z+26);if(Math.abs(r-last)>.5){last=r;c.left=-r;c.right=r;c.top=r;c.bottom=-r;c.updateProjectionMatrix()}}}}
return{pitch,goal,stands,flags,ball,light}})();
