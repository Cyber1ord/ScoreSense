// The players: one body, twelve faces, kits painted here, and the figure that wears them.
var PL=(function(){
const T=THREE,D={};
function read(buf){const n=new DataView(buf).getUint32(0,true),m=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,4,n)));D.m=m;D.buf=buf;D.at=4+n;return m}
const arr=(K,o,n)=>new K(D.buf,D.at+o,n);
const img=u=>new Promise((y,n)=>{const i=new Image();i.onload=()=>y(i);i.onerror=n;i.src=u});
function geo(h){const a=D.m.mesh.body,b=D.m.mesh['head'+h],g=new T.BufferGeometry(),nv=a.nv+b.nv,P=new Float32Array(nv*3),N=new Int8Array(nv*4),U=new Uint16Array(nv*2),B=new Uint8Array(nv*4),W=new Uint8Array(nv*4),K=new Float32Array(nv),I=new Uint16Array(a.ni+b.ni);
let v=0,q=0;for(const m of[a,b]){const p=arr(Int16Array,m.p,m.nv*4);for(let i=0;i<m.nv;i++){P[(v+i)*3]=p[i*4]*2/32767;P[(v+i)*3+1]=p[i*4+1]*2/32767;P[(v+i)*3+2]=p[i*4+2]*2/32767;K[v+i]=p[i*4+3]}
N.set(arr(Int8Array,m.n,m.nv*4),v*4);U.set(arr(Uint16Array,m.u,m.nv*2),v*2);B.set(arr(Uint8Array,m.b,m.nv*4),v*4);W.set(arr(Uint8Array,m.w,m.nv*4),v*4);const x=arr(Uint16Array,m.i,m.ni);for(let i=0;i<m.ni;i++)I[q+i]=x[i]+v;v+=m.nv;q+=m.ni}
g.setAttribute('position',new T.BufferAttribute(P,3));g.setAttribute('normal',new T.BufferAttribute(N,4,true));g.setAttribute('uv',new T.BufferAttribute(U,2,true));g.setAttribute('skinIndex',new T.BufferAttribute(B,4));g.setAttribute('skinWeight',new T.BufferAttribute(W,4,true));g.setAttribute('part',new T.BufferAttribute(K,1));g.setIndex(new T.BufferAttribute(I,1));g.boundingSphere=new T.Sphere(new T.Vector3(0,.9,0),4);return g}
const hex=c=>[parseInt(c.slice(1,3),16),parseInt(c.slice(3,5),16),parseInt(c.slice(5,7),16)];
// kit = {shirt,sleeve,trim,shorts,socks,boots,ink,stripes}
function kit(k,S){S=S||1024;const c=document.createElement('canvas');c.width=c.height=S;const x=c.getContext('2d',{willReadFrequently:true}),f=S/640,box=(a,b,w,h,s)=>{x.fillStyle=s;x.fillRect(a*f,b*f,w*f,h*f)};
x.clearRect(0,0,S,S);
if(k.stripes)for(let i=0;i<9;i+=2)box(214+i*24.6,60,24.6,480,k.stripes);
if(k.band){box(214,372,220,60,k.band)}
x.strokeStyle=k.trim;x.lineWidth=9*f;x.beginPath();x.ellipse(320*f,303*f,27*f,23*f,0,0,7);x.stroke();                           // collar
box(166,190,13,204,k.trim);box(462,190,13,204,k.trim);                                                                          // cuffs
box(0,120,184,9,k.trim);box(457,120,184,9,k.trim);                                                                              // hem of the shorts
if(k.side){box(0,0,9,122,k.side);box(631,0,9,122,k.side);box(84,0,9,122,k.side);box(548,0,9,122,k.side)}
box(0,204,165,12,k.trim);box(475,204,165,12,k.trim);if(k.hoop){for(const y of[240,262])for(const a of[0,475])box(a,y,165,9,k.hoop)}   // socks
x.fillStyle=k.ink;x.font='600 '+18*f+'px sans-serif';x.textAlign='center';x.fillText('ProofPick',320*f,408*f);
const over=x.getImageData(0,0,S,S).data;x.globalCompositeOperation='source-over';x.drawImage(D.base,0,0,S,S);const im=x.getImageData(0,0,S,S),o=im.data,C=[null,hex(k.shirt),hex(k.sleeve||k.shirt),hex(k.shorts),hex(k.socks),hex(k.boots||'#f2f2f2')];
if(!D.pm||D.ps!==S){const q=document.createElement('canvas');q.width=q.height=S;const y=q.getContext('2d');y.imageSmoothingEnabled=false;y.drawImage(D.part,0,0,S,S);const z=y.getImageData(0,0,S,S).data;D.pm=new Uint8Array(S*S);D.ps=S;const key={'200,150,120':0,'200,40,40':1,'240,120,40':2,'40,80,200':3,'60,180,90':4,'30,30,30':5};for(let i=0;i<S*S;i++)D.pm[i]=key[z[i*4]+','+z[i*4+1]+','+z[i*4+2]]||0}
for(let i=0,j=0;i<S*S;i++,j+=4){const p=D.pm[i];if(!p)continue;const a=p<5?over[j+3]/255:0,q=C[p],s=p<5?o[j]/232:o[j]/215;for(let n=0;n<3;n++)o[j+n]=(q[n]*(1-a)+over[j+n]*a)*s}
x.putImageData(im,0,0);const t=new T.CanvasTexture(c);t.anisotropy=4;t.encoding=T.sRGBEncoding;return t}
function digits(){const c=document.createElement('canvas');c.width=1024;c.height=128;const x=c.getContext('2d');x.fillStyle='#fff';x.font='700 122px "Arial Narrow",Arial,sans-serif';x.textAlign='center';for(let i=0;i<10;i++){x.save();x.translate(i*102.4+51.2,108);x.scale(1.08,1);x.fillText(i,0,0);x.restore()}const t=new T.CanvasTexture(c);t.anisotropy=4;return t}
const VS=s=>s.replace('#include <common>','#include <common>\nattribute float part;varying float vPart;').replace('#include <uv_vertex>','#include <uv_vertex>\nvPart=part;');
const FS=s=>s.replace('#include <common>',`#include <common>
varying float vPart;uniform sampler2D heads,digits;uniform vec3 skin,face,ink;uniform vec4 num;uniform vec2 cell;
float dig(vec2 b){float y=clamp(b.y,.02,.98);if(num.x<0.)return texture2D(digits,vec2((num.y+clamp(b.x*2.-.5,.03,.97))*.1,y)).a;return texture2D(digits,vec2((num.x+clamp(b.x*2.,.03,.97))*.1,y)).a+texture2D(digits,vec2((num.y+clamp(b.x*2.-1.,.03,.97))*.1,y)).a;}
float spc=.45;`).replace('#include <map_fragment>',`
vec3 c;if(vPart<5.5){c=mapTexelToLinear(texture2D(map,vUv)).rgb;
if(vPart>.5&&vPart<4.5)c*=.8;if(vPart<.5){c*=skin;spc=1.7;}else if(vPart<1.5){float a=dig(vec2((.566-vUv.x)/.132,(.805-vUv.y)/.17));c=mix(c,ink*(.35+.65*dot(c,vec3(.333))/max(dot(c,vec3(.333)),.001)),a);}
else if(vPart>2.5&&vPart<3.5){float a=dig(vec2((vUv.x-.115)/.05,(vUv.y-.812)/.052));c=mix(c,ink,a);}else if(vPart>4.5)spc=4.;}
else{vec4 h=vPart<6.5?texture2D(heads,(cell+vUv)*.25):texture2D(heads,(vec2(cell.x==1.?0.:1.,0.)+vUv)*.25);if(vPart>6.5&&h.a<.35)discard;c=sRGBToLinear(vec4(h.rgb,1.)).rgb*face;spc=1.5*smoothstep(.02,.2,c.r);}
diffuseColor.rgb*=c;`).replace('#include <normal_fragment_maps>',`
vec3 mapN=vPart<5.5?texture2D(normalMap,vUv).xyz*2.-1.:vec3(0.,0.,1.);mapN.xy*=normalScale*(vPart>.5&&vPart<4.5?1.7:1.);normal=perturbNormal2Arb(-vViewPosition,normal,mapN,faceDirection);`).replace('#include <specularmap_fragment>','float specularStrength=spc;')
// light from the lamps behind him along his outline, most of it from above
.replace('#include <envmap_fragment>',`float rim=pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),3.)*(.3+.7*clamp(dot(normal,vec3(viewMatrix[1])),0.,1.));outgoingLight+=rim*(diffuseColor.rgb*.9+.035)*vec3(.80,.90,1.);`);
function man(o){const u={heads:{value:D.heads},digits:{value:D.digits},skin:{value:new T.Color()},face:{value:new T.Color(1,1,1)},ink:{value:new T.Color(o.ink||'#ffffff').convertSRGBToLinear()},num:{value:new T.Vector4(o.n>9?Math.floor(o.n/10):-1,o.n%10,0,0)},cell:{value:new T.Vector2(o.head%4,3-Math.floor(o.head/4))}};
const L=v=>Math.pow(v/255,2.2),nk=D.m.neck[o.head],ar=D.m.arm,f=o.tone||1;u.face.value.setRGB(f,f*(f<1?.97:1),f*(f<1?.93:1));u.skin.value.setRGB(L(nk[0])/L(ar[0])*u.face.value.r,L(nk[1])/L(ar[1])*u.face.value.g,L(nk[2])/L(ar[2])*u.face.value.b);
const m=new T.MeshPhongMaterial({map:o.kit,normalMap:D.nor,skinning:true,specular:0x0b0b0b,shininess:14,side:o.head==1||o.head==2?T.DoubleSide:T.FrontSide});m.normalScale.set(1,1);m.onBeforeCompile=s=>{Object.assign(s.uniforms,u);s.vertexShader=VS(s.vertexShader);s.fragmentShader=FS(s.fragmentShader)};m.customProgramCacheKey=()=>'man'+(o.head==1||o.head==2?2:1);
const bones=D.m.bones.map(n=>{const b=new T.Bone();b.name=n;return b}),B=D.m.bind;D.m.par.forEach((p,i)=>{if(p<0)bones[i].position.fromArray(B[i]);else{bones[p].add(bones[i]);bones[i].position.set(B[i][0]-B[p][0],B[i][1]-B[p][1],B[i][2]-B[p][2])}});
const inv=B.map(p=>new T.Matrix4().makeTranslation(-p[0],-p[1],-p[2])),mesh=new T.SkinnedMesh(D.geo[o.head]||(D.geo[o.head]=geo(o.head)),m);mesh.add(bones[0]);mesh.bind(new T.Skeleton(bones,inv),new T.Matrix4());mesh.frustumCulled=false;mesh.castShadow=true;mesh.receiveShadow=false;return{mesh,bones,u}}
async function load(src){read(await src.bin());const[a,b,c,d]=await Promise.all([img(src.body),img(src.nor),img(src.heads),img(src.part)]);D.base=a;D.part=d;const tx=(i,s)=>{const t=new T.Texture(i);t.needsUpdate=true;t.anisotropy=4;return t};D.nor=tx(b);D.heads=tx(c);D.digits=digits();D.geo={};return D}
return{load,kit,man,D}})();
