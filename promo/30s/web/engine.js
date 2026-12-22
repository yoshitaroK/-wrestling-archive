// 30秒プロモ動画の映像エンジン(three.js + 自作の仕上げ処理)
import * as T from './three.module.min.js';
export {T};
const Q=new URLSearchParams(location.search);
export const W=+(Q.get('w')||1920),H=+(Q.get('h')||1080),SUB=+(Q.get('sub')||8),FPS=+(Q.get('fps')||30),SHUT=+(Q.get('shut')||.55);
export const B=.375,BAR=1.5;                     // 160BPM
export const PX=H/1080;                          // 1080 を基準にした画面の大きさ
export const VW=W/PX,VH=1080;                    // 仮の画面(高さは必ず 1080)
// ---------- 数学 ----------
export const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),lerp=(a,b,x)=>a+(b-a)*x,lin=(a,b,x)=>clamp((x-a)/(b-a)),ss=(a,b,x)=>{x=lin(a,b,x);return x*x*(3-2*x)};
export const E={outExpo:x=>x>=1?1:1-2**(-10*x),inExpo:x=>x<=0?0:2**(10*x-10),outCubic:x=>1-(1-x)**3,inCubic:x=>x**3,outQuint:x=>1-(1-x)**5,inQuint:x=>x**5,inQuart:x=>x**4,outQuart:x=>1-(1-x)**4,
 inOutCubic:x=>x<.5?4*x**3:1-(-2*x+2)**3/2,inOutQuint:x=>x<.5?16*x**5:1-(-2*x+2)**5/2,inOutExpo:x=>x<=0?0:x>=1?1:x<.5?2**(20*x-10)/2:(2-2**(-20*x+10))/2,
 outBack:(x,s=1.7)=>1+(s+1)*(x-1)**3+s*(x-1)**2,inBack:(x,s=1.7)=>(s+1)*x**3-s*x*x,outElastic:x=>x<=0?0:x>=1?1:2**(-10*x)*Math.sin((x*10-.75)*2.0944)+1};
export const hash=n=>{const x=Math.sin(n*127.1+311.7)*43758.5453;return x-Math.floor(x)};
export const noise=(t,s=0)=>{const i=Math.floor(t),f=t-i,u=f*f*(3-2*f);return lerp(hash(i+s*57.3),hash(i+1+s*57.3),u)*2-1};
export function rng(seed){let a=seed>>>0;return()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
// ---------- 描画の土台 ----------
export const canvas=document.getElementById('c');canvas.width=W;canvas.height=H;
export const R=new T.WebGLRenderer({canvas,antialias:false,preserveDrawingBuffer:true,alpha:false,powerPreference:'high-performance'});
R.setPixelRatio(1);R.setSize(W,H,false);R.autoClear=false;R.outputColorSpace=T.LinearSRGBColorSpace;R.toneMapping=T.NoToneMapping;
const gl=R.getContext();gl.getExtension('EXT_color_buffer_float');gl.getExtension('EXT_color_buffer_half_float');gl.getExtension('OES_texture_float_linear');
const rt=(w,h,d=false)=>new T.WebGLRenderTarget(Math.max(1,w|0),Math.max(1,h|0),{type:T.HalfFloatType,format:T.RGBAFormat,minFilter:T.LinearFilter,magFilter:T.LinearFilter,depthBuffer:d,stencilBuffer:false,generateMipmaps:false});
export const rtS=rt(W,H,true),rtA=rt(W,H),rtX=rt(W,H);
const bl=[];for(let i=1;i<=6;i++)bl.push({d:rt(W/2**i,H/2**i),u:rt(W/2**i,H/2**i)});
const qs=new T.Scene(),qc=new T.OrthographicCamera(-1,1,1,-1,0,1),qm=new T.Mesh(new T.PlaneGeometry(2,2));qm.frustumCulled=false;qs.add(qm);
const VS='varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}';
export const pass=(fs,uniforms,o={})=>new T.ShaderMaterial({uniforms,vertexShader:VS,fragmentShader:'precision highp float;varying vec2 v;'+fs,depthTest:false,depthWrite:false,transparent:false,...o});
export function blit(m,target){qm.material=m;R.setRenderTarget(target);R.render(qs,qc);}
const mAdd=pass('uniform sampler2D t;uniform float k;void main(){gl_FragColor=vec4(min(texture2D(t,v).rgb,vec3(60.))*k,1.);}',{t:{value:rtS.texture},k:{value:1}},{transparent:true,blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor,blendEquation:T.AddEquation});
const mDown=pass('uniform sampler2D t;uniform vec2 p;uniform float th;vec3 s(vec2 o){vec3 c=texture2D(t,v+o*p).rgb;if(th>0.){float l=max(c.r,max(c.g,c.b));c*=smoothstep(th*.55,th*1.45,l);}return c;}void main(){vec3 c=s(vec2(0.))*4.;c+=s(vec2(1.,1.))+s(vec2(-1.,1.))+s(vec2(1.,-1.))+s(vec2(-1.,-1.));gl_FragColor=vec4(c/8.,1.);}',{t:{value:null},p:{value:new T.Vector2()},th:{value:0}});
const mUp=pass('uniform sampler2D t,b;uniform vec2 p;uniform float k;void main(){vec3 c=texture2D(t,v+vec2(-2.,0.)*p).rgb+texture2D(t,v+vec2(2.,0.)*p).rgb+texture2D(t,v+vec2(0.,2.)*p).rgb+texture2D(t,v+vec2(0.,-2.)*p).rgb;c+=2.*(texture2D(t,v+vec2(1.,1.)*p).rgb+texture2D(t,v+vec2(-1.,1.)*p).rgb+texture2D(t,v+vec2(1.,-1.)*p).rgb+texture2D(t,v+vec2(-1.,-1.)*p).rgb);gl_FragColor=vec4(texture2D(b,v).rgb+c/12.*k,1.);}',{t:{value:null},b:{value:null},p:{value:new T.Vector2()},k:{value:1}});
const mFinal=pass(`uniform sampler2D tS,tB,tH;uniform vec2 res;uniform float bloom,hal,ca,vig,grain,exposure,flash,fade,time,lb,dist,con,sat,zb,scan;uniform vec3 flashCol,lift,tint;
float h12(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec3 sh(vec3 x){const float a=.72;return mix(x,a+(1.-a)*tanh((x-a)/(1.-a)),step(a,x));}
void main(){vec2 p=v-.5;float asp=res.x/res.y;vec2 q=p*vec2(asp,1.);float r2=dot(q,q);vec2 uv=.5+p*(1.+dist*(r2-.25));
vec2 d=p*ca*(.25+r2*1.6);vec3 c;
if(zb>0.){c=vec3(0.);for(int i=0;i<10;i++){float k=float(i)/9.;vec2 w=.5+(uv-.5)*(1.-zb*k);c+=vec3(texture2D(tS,w+d).r,texture2D(tS,w).g,texture2D(tS,w-d).b);}c/=10.;}
else c=vec3(texture2D(tS,uv+d).r,texture2D(tS,uv).g,texture2D(tS,uv-d).b);
vec3 b=texture2D(tB,uv).rgb;c+=b*bloom;float hl=dot(texture2D(tH,uv).rgb,vec3(.3,.5,.2));c+=vec3(1.,.22,.10)*hl*hal;
c*=exposure*tint;c*=1.-vig*smoothstep(.12,1.05,r2);c=mix(c,flashCol,flash);c=sh(max(c,0.));
float l=dot(c,vec3(.2126,.7152,.0722));c=mix(vec3(l),c,sat);
c=mix(12.92*c,1.055*pow(max(c,1e-5),vec3(1./2.4))-.055,step(.0031308,c));
c=clamp((c-.5)*con+.5+lift*(1.-c),0.,1.);
float g=h12(gl_FragCoord.xy+vec2(time*911.7,time*523.3))+h12(gl_FragCoord.yx*1.37+vec2(time*311.1,time*797.9))-1.;l=dot(c,vec3(.3,.6,.1));c+=g*grain*(.35+.65*(1.-abs(l*2.-1.)));
c*=1.-scan*.5*(1.-step(.5,fract(gl_FragCoord.y/ (res.y/270.))));
c*=1.-fade;float e=abs(v.y-.5)*2.;c*=1.-smoothstep(1.-lb-.0015,1.-lb+.0015,e)*step(.0005,lb);
gl_FragColor=vec4(clamp(c,0.,1.),1.);}`,{tS:{value:rtA.texture},tB:{value:null},tH:{value:null},res:{value:new T.Vector2(W,H)},bloom:{value:.2},hal:{value:.05},ca:{value:.002},vig:{value:.35},grain:{value:.05},exposure:{value:1},flash:{value:0},fade:{value:0},time:{value:0},lb:{value:0},dist:{value:0},con:{value:1.04},sat:{value:1.05},zb:{value:0},scan:{value:0},flashCol:{value:new T.Color(1,1,1)},lift:{value:new T.Color(0,0,0)},tint:{value:new T.Color(1,1,1)}});
const POST0={bloom:.55,hal:.05,ca:.0025,vig:.4,grain:.055,exposure:1,flash:0,fade:0,lb:0,dist:0,con:1.05,sat:1.08,zb:0,scan:0,th:.85,flashCol:[1,1,1],lift:[0,0,0],tint:[1,1,1]};
// ---------- カット ----------
export const shots=[];
export const addShot=s=>{shots.push(s);shots.sort((a,b)=>a.t0-b.t0);};
export const shotAt=t=>{for(let i=shots.length-1;i>=0;i--)if(t>=shots[i].t0-1e-6)return shots[i];return shots[0];};
export const jit=new T.Vector2();                // 1コマの中で少しずつずらして輪郭をなめらかにする
const HALT=(i,b)=>{let f=1,r=0;while(i>0){f/=b;r+=f*(i%b);i=Math.floor(i/b);}return r;};
export const S={};                               // シーンどうしで使い回すもの
export const CUR={t:0,tf:0,i:0,n:1};
export function clearS(r=0,g=0,b=0){R.setRenderTarget(rtS);R.setClearColor(new T.Color(r,g,b),1);R.clear(true,true,false);}
export function draw(scene,cam,o={}){            // カメラに 1/N 画素のずれを足して描く
 R.setRenderTarget(rtS);if(o.clearDepth)R.clear(false,true,false);
 cam.updateProjectionMatrix();const e=cam.projectionMatrix.elements;
 if(cam.isPerspectiveCamera){e[8]+=jit.x*2/W;e[9]+=jit.y*2/H;}else{e[12]+=jit.x*2/W;e[13]+=jit.y*2/H;}
 cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();R.render(scene,cam);}
export function renderAt(t,N=SUB){
 const s=shotAt(t),n=Math.max(1,Math.round(N*(typeof s.sub==='function'?s.sub(t-s.t0):s.sub||1)));
 R.setRenderTarget(rtA);R.setClearColor(0,1);R.clear(true,false,false);
 for(let i=0;i<n;i++){let ts=t+(n>1?((i+.5)/n-.5)*SHUT/FPS*(typeof s.shut==='function'?s.shut(t):s.shut??1):0);{let a=s.t0,b=s.t1;if(s.cuts)for(const c of s.cuts){if(c<=t+1e-6)a=Math.max(a,c);else b=Math.min(b,c);}ts=clamp(ts,a+1e-5,b-1e-5);}
  jit.set(n>1?HALT(i+1,2)-.5:0,n>1?HALT(i+1,3)-.5:0);CUR.t=ts;CUR.i=i;CUR.n=n;CUR.tf=t;clearS();s.draw(ts,ts-s.t0,(ts-s.t0)/(s.t1-s.t0));mAdd.uniforms.k.value=1/n;blit(mAdd,rtA);}
 const P={...POST0,...(s.post?s.post(t,t-s.t0,(t-s.t0)/(s.t1-s.t0)):{})};
 let src=rtA;for(let i=0;i<bl.length;i++){mDown.uniforms.t.value=src.texture;mDown.uniforms.p.value.set(1/src.width,1/src.height);mDown.uniforms.th.value=i?0:P.th;blit(mDown,bl[i].d);src=bl[i].d;}
 for(let i=bl.length-2;i>=0;i--){const up=i===bl.length-2?bl[i+1].d:bl[i+1].u;mUp.uniforms.t.value=up.texture;mUp.uniforms.b.value=bl[i].d.texture;mUp.uniforms.p.value.set(1/up.width,1/up.height);mUp.uniforms.k.value=.95;blit(mUp,bl[i].u);}
 const u=mFinal.uniforms;u.tB.value=bl[0].u.texture;u.tH.value=bl[3].u.texture;u.time.value=(t*FPS|0)%97/97;
 for(const k of ['bloom','hal','ca','vig','grain','exposure','flash','fade','lb','dist','con','sat','zb','scan'])u[k].value=P[k];
 u.bloom.value=P.bloom/3;u.flashCol.value.setRGB(...P.flashCol);u.lift.value.setRGB(...P.lift);u.tint.value.setRGB(...P.tint);
 blit(mFinal,null);}
export function grab(){const b=new Uint8Array(W*H*4);R.setRenderTarget(null);gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,b);return b;}
// ---------- 素材 ----------
const cacheT={};
export function img(url,o={}){const k=url+JSON.stringify(o);if(cacheT[k])return cacheT[k];return cacheT[k]=(async()=>{const r=await fetch(url);if(!r.ok)throw new Error('no '+url);
 const bm=await createImageBitmap(await r.blob(),{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'none',...(o.rw?{resizeWidth:o.rw,resizeHeight:o.rh,resizeQuality:'high'}:{})});
 const t=new T.Texture(bm);t.colorSpace=o.data?T.NoColorSpace:T.SRGBColorSpace;t.flipY=false;t.generateMipmaps=true;t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;t.anisotropy=o.an||4;t.needsUpdate=true;t.w=bm.width;t.h=bm.height;return t;})();}
export function ctex(cv,o={}){const t=new T.CanvasTexture(cv);t.colorSpace=o.srgb?T.SRGBColorSpace:T.NoColorSpace;if(!o.srgb){t.format=T.RedFormat;}t.generateMipmaps=o.mip!==false;t.minFilter=o.mip===false?T.LinearFilter:T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;t.anisotropy=o.an||8;t.wrapS=t.wrapT=T.ClampToEdgeWrapping;t.w=cv.width;t.h=cv.height;return t;}
export const FONT={num:'"Teko"',min:'"Noto Serif JP"',sans:'"Noto Sans JP"'};
export async function needFont(weight,fam,text){await document.fonts.load(`${weight} 100px ${fam}`,text);}
// 文字 → 1色の板(白の濃さだけ)。o:{font,weight,size,ls(文字の間),res}
export async function text(str,o={}){const size=o.size||100,res=o.res||1.25,w=o.weight||900,f=o.font||FONT.sans;await needFont(w,f,str);
 const cv=document.createElement('canvas'),x=cv.getContext('2d');const set=()=>{x.font=`${w} ${size*res}px ${f}`;x.letterSpacing=(o.ls||0)*size*res+'px';x.textBaseline='alphabetic';x.fontKerning='normal';};set();
 const m=x.measureText(str),pad=Math.ceil(size*res*.08)+4,L=Math.ceil(m.actualBoundingBoxLeft)+pad,A=Math.ceil(m.actualBoundingBoxAscent)+pad,WW=Math.ceil(m.actualBoundingBoxRight)+L+pad,HH=Math.ceil(m.actualBoundingBoxDescent)+A+pad;
 cv.width=WW;cv.height=HH;x.fillStyle='#000';x.fillRect(0,0,WW,HH);set();x.fillStyle='#fff';if(o.stroke){x.strokeStyle='#fff';x.lineWidth=o.stroke*res;x.lineJoin='round';x.strokeText(str,L,A);}else x.fillText(str,L,A);
 const t=ctex(cv,{an:8});t.pw=WW/res;t.ph=HH/res;t.inkW=(m.actualBoundingBoxLeft+m.actualBoundingBoxRight)/res;t.inkH=(m.actualBoundingBoxAscent+m.actualBoundingBoxDescent)/res;return t;}
// たて書き。lines: 右から左へ。1文字ごとに大きさ・位置を変えられる
export async function vtext(lines,o={}){const size=o.size||100,res=o.res||1.25,w=o.weight||900,f=o.font||FONT.min,gap=(o.gap??1.32)*size,adv=(o.adv??1.03)*size;await needFont(w,f,lines.join(''));
 const n=Math.max(...lines.map((l,i)=>[...l].length+(o.drop?.[i]||0))),pad=size*.3,PW=gap*(lines.length-1)+size+pad*2,PH=adv*n+pad*2;const cv=document.createElement('canvas');cv.width=Math.ceil(PW*res);cv.height=Math.ceil(PH*res);const x=cv.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,cv.width,cv.height);x.fillStyle='#fff';x.textAlign='center';x.textBaseline='middle';x.scale(res,res);
 lines.forEach((l,i)=>{const cx=PW-pad-size/2-gap*i;[...l].forEach((c,j)=>{const cy=pad+adv*(j+(o.drop?.[i]||0)+.5);x.font=`${w} ${size}px ${f}`;if('、。'.includes(c)){x.fillText(c,cx+size*.62,cy-size*.60);}else x.fillText(c,cx,cy+size*.02);});});
 const t=ctex(cv,{an:4});t.pw=PW;t.ph=PH;return t;}
// ---------- 板 ----------
const GRADE='vec3 grade(vec3 c){float l=dot(c,vec3(.2126,.7152,.0722));float mx=max(c.g,c.b);float red=smoothstep(.60,.84,(c.r-mx)/(c.r+.002))*smoothstep(.008,.05,c.r);vec3 g=mix(vec3(l),c,clamp(max(sat,keepRed*red),0.,2.));g=pow(max(g,0.)/mid,vec3(con))*mid;return g*gain*tint;}';
const plane=new T.PlaneGeometry(1,1);
export const col=(h)=>{const c=new T.Color(h);return c;};
export function photoMat(tex,o={}){return new T.ShaderMaterial({transparent:true,depthTest:!!o.depth,depthWrite:!!o.depthWrite,side:T.DoubleSide,blending:o.add?T.AdditiveBlending:T.NormalBlending,
 uniforms:{map:{value:tex},op:{value:1},sat:{value:o.sat??1},con:{value:o.con??1},gain:{value:o.gain??1},mid:{value:o.mid??.18},keepRed:{value:o.keepRed??0},tint:{value:new T.Color(...(o.tint||[1,1,1]))},uvt:{value:new T.Vector4(1,1,0,0)},fill:{value:new T.Color(...(o.fill||[0,0,0]))},fillK:{value:o.fillK??0},edge:{value:new T.Vector4(...(o.edge||[0,0,0,0]))},scr:{value:o.screen?1:0},res:{value:new T.Vector2(W,H)},cut:{value:o.cut??0},rim:{value:new T.Vector4(...(o.rim||[0,0,0,0]))},rimC:{value:new T.Color(...(o.rimC||[1,1,1]))},lod:{value:o.lod??0},px:{value:new T.Vector2(1/tex.w,1/tex.h)},rr:{value:new T.Vector3(...(o.round||[0,1,1]))}},
 vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:'precision highp float;varying vec2 v;uniform sampler2D map;uniform float op,sat,con,gain,mid,keepRed,fillK,scr,cut;uniform vec3 tint,fill;uniform vec4 uvt,edge;uniform vec2 res,px;uniform vec4 rim;uniform vec3 rimC,rr;uniform float lod;'+GRADE+'void main(){vec2 u=(v-.5)*uvt.xy+.5+uvt.zw;vec4 c=lod>0.?textureLod(map,u,lod):texture2D(map,u);c.rgb=grade(c.rgb);c.rgb=mix(c.rgb,fill,fillK);if(rim.z>0.){float e=0.;for(int i=1;i<=6;i++){float k=float(i)/6.;e+=(1.-texture2D(map,u+rim.xy*px*k).a);}e/=6.;c.rgb+=rimC*pow(e,rim.w)*rim.z*smoothstep(.3,1.,c.a);}float a=c.a*op;if(rr.x>0.){vec2 q=abs(v-.5)*rr.yz-(rr.yz*.5-rr.x);a*=1.-smoothstep(-.02,.02,length(max(q,0.))+min(max(q.x,q.y),0.)-rr.x);}if(edge.x>0.)a*=smoothstep(0.,edge.x,v.x);if(edge.y>0.)a*=smoothstep(0.,edge.y,1.-v.x);if(edge.z>0.)a*=smoothstep(0.,edge.z,v.y);if(edge.w>0.)a*=smoothstep(0.,edge.w,1.-v.y);if(a<cut)discard;gl_FragColor=vec4(c.rgb,a);}'});}
export function photo(tex,o={}){const m=new T.Mesh(plane,photoMat(tex,o));m.frustumCulled=false;m.asp=tex.w/tex.h;return m;}
// 画面いっぱいに置く(z=拡大, x,y=ずらし)
export function cover(m,z=1,x=0,y=0,rot=0){const a=m.asp,va=VW/VH;const h=(a>va?VH:VW/a)*z;m.scale.set(h*a,h,1);m.position.set(x,y,0);m.rotation.z=rot;return m;}
export function textMat(tex,o={}){return new T.ShaderMaterial({transparent:true,depthTest:!!o.depth,depthWrite:false,side:T.DoubleSide,blending:o.add?T.AdditiveBlending:T.NormalBlending,
 uniforms:{map:{value:tex},c1:{value:new T.Color(...(o.c||[1,1,1]))},op:{value:1},wipe:{value:new T.Vector4(0,1,0,0)},uvt:{value:new T.Vector4(1,1,0,0)},win:{value:o.win||null},winK:{value:o.win?1:0},wt:{value:new T.Vector4(1,1,0,0)},res:{value:new T.Vector2(W,H)},soft:{value:.04},sat:{value:o.sat??1},con:{value:o.con??1},gain:{value:o.gain??1},mid:{value:.18},keepRed:{value:o.keepRed??0},tint:{value:new T.Color(1,1,1)}},
 vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 // wipe: x=始まり y=終わり(0..1) z=向き(0:左→右 1:上→下)
 fragmentShader:'precision highp float;varying vec2 v;uniform sampler2D map,win;uniform vec3 c1,tint;uniform float op,winK,soft,sat,con,gain,mid,keepRed;uniform vec4 wipe,uvt,wt;uniform vec2 res;'+GRADE+'void main(){vec2 u=(v-.5)*uvt.xy+.5+uvt.zw;float a=texture2D(map,u).r;float d=mix(v.x,1.-v.y,wipe.z);a*=smoothstep(wipe.x-soft,wipe.x,d+1e-4)*(1.-smoothstep(wipe.y,wipe.y+soft,d));vec3 c=c1;if(winK>0.5){vec2 s=gl_FragCoord.xy/res;c=grade(texture2D(win,(s-.5)*wt.xy+.5+wt.zw).rgb);}if(a*op<.002)discard;gl_FragColor=vec4(c,a*op);}'});}
export function label(tex,o={}){const m=new T.Mesh(plane,textMat(tex,o));m.frustumCulled=false;m.pw=tex.pw;m.ph=tex.ph;m.scale.set(tex.pw,tex.ph,1);return m;}
export function put(m,x,y,s=1,sy){m.position.x=x;m.position.y=y;m.scale.set(m.pw*s,m.ph*(sy??s),1);return m;}
export function solid(c=[1,1,1],o={}){const m=new T.Mesh(plane,new T.MeshBasicMaterial({color:new T.Color(...c),transparent:true,depthTest:!!o.depth,depthWrite:false,side:T.DoubleSide,blending:o.add?T.AdditiveBlending:T.NormalBlending}));m.frustumCulled=false;return m;}
// 光のにじみ(加算)
export function glow(c=[1,1,1],o={}){const m=new T.Mesh(plane,new T.ShaderMaterial({transparent:true,depthTest:!!o.depth,depthWrite:false,blending:T.AdditiveBlending,side:T.DoubleSide,uniforms:{c:{value:new T.Color(...c)},op:{value:1},p:{value:o.p??2.2},streak:{value:o.streak??0}},vertexShader:'varying vec2 v;void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'precision highp float;varying vec2 v;uniform vec3 c;uniform float op,p,streak;void main(){float r=streak>0.?length(vec2(v.x,v.y*streak)):length(v);float a=pow(max(0.,1.-length(v)),p)*(streak>0.?exp(-r*2.):1.);gl_FragColor=vec4(c*a*op,1.);}'}));m.frustumCulled=false;return m;}
export function ortho(){const s=new T.Scene(),c=new T.OrthographicCamera(-VW/2,VW/2,VH/2,-VH/2,-2000,2000);s.cam=c;return s;}
export function order(...ms){ms.forEach((m,i)=>{m.renderOrder=i;});}
// ---------- 衝撃のゆれ ----------
export const HITS=[[0,.35],[1.5,.7],[1.875,.6],[2.25,.6],[2.625,.7],[3,.8],[3.375,.6],[3.75,.7],[4.5,1],[5.475,.35],[5.625,.35],[5.75,.35],[5.873,.4],[6,1.1],[7.125,.8],[7.5,.35],[7.875,.35],[8.25,.4],[8.625,.4],[9,1.2],[10.125,1],[11.625,.7],[12,.8],[13.5,.9],[16.5,1.3],[18,.9],[18.375,.9],[18.75,.9],[19.125,1],[19.5,.9],[24,.8],[25.5,1.8],[28.5,.25]]; // [秒, 強さ]
export function shake(t,o={}){let x=0,y=0,r=0;for(const [h,a] of HITS){const d=t-h;if(d<0||d>1.2)continue;const k=a*Math.exp(-d*(o.k||9));x+=k*noise(d*26,h*3+1);y+=k*noise(d*26,h*3+2);r+=k*noise(d*20,h*3+3);}return{x:x*34,y:y*34,r:r*.012};}
export function applyShake(cam,t,m=1){const s=shake(t);cam.position.x=s.x*m;cam.position.y=s.y*m;cam.rotation.z=s.r*m;}
// ---------- 数字(等幅) ----------
export class Digits{
 static async make(o={}){const d=new Digits();d.o=o;d.size=o.size||600;d.g={};const w=o.weight||700;const chars=o.chars||'0123456789:,';
  for(const c of chars)d.g[c]=await text(c,{font:FONT.num,weight:w,size:d.size,res:o.res||1,stroke:o.stroke});
  const cv=document.createElement('canvas').getContext('2d');cv.font=`${w} ${d.size}px ${FONT.num}`;d.adv={};d.off={};for(const c of chars){const m=cv.measureText(c);d.adv[c]=m.width;d.off[c]=(m.actualBoundingBoxRight-m.actualBoundingBoxLeft)/2;d.asc=Math.max(d.asc||0,m.actualBoundingBoxAscent);}
  d.cell=Math.max(...'0123456789'.split('').filter(c=>d.adv[c]).map(c=>d.adv[c]));d.grp=new T.Group();d.ms=[];return d;}
 mat(i,tex){let m=this.ms[i];if(!m){m=label(tex,this.o.mat||{});this.ms[i]=m;this.grp.add(m);m.renderOrder=this.o.ro||0;}return m;}
 set(str,o={}){const tr=o.track??0,mono=o.mono!==false;let xs=[],x=0;for(const c of str){const w=(/[0-9]/.test(c)&&mono?this.cell:this.adv[c])+tr;xs.push(x+w/2);x+=w;}
  [...str].forEach((c,i)=>{const tex=this.g[c],m=this.mat(i,tex);m.visible=true;m.material.uniforms.map.value=tex;m.pw=tex.pw;m.ph=tex.ph;m.scale.set(tex.pw,tex.ph,1);m.position.set(xs[i]-x/2,c===','?-(this.asc/2):0,0);if(o.each)o.each(m,i,c);});
  for(let i=str.length;i<this.ms.length;i++)this.ms[i].visible=false;this.w=x;return this;}
}

// なめらかに通る折れ線(行きすぎない)
export function pchip(xs,ys){const n=xs.length,h=[],d=[],m=[];for(let i=0;i<n-1;i++){h[i]=xs[i+1]-xs[i];d[i]=(ys[i+1]-ys[i])/h[i];}m[0]=d[0];m[n-1]=d[n-2];for(let i=1;i<n-1;i++)m[i]=d[i-1]*d[i]<=0?0:3*(h[i-1]+h[i])/((2*h[i]+h[i-1])/d[i-1]+(h[i]+2*h[i-1])/d[i]);
 return x=>{if(x<=xs[0])return ys[0]+m[0]*(x-xs[0]);if(x>=xs[n-1])return ys[n-1]+m[n-1]*(x-xs[n-1]);let i=0;while(x>xs[i+1])i++;const t=(x-xs[i])/h[i],a=t*t,b=a*t;return ys[i]*(2*b-3*a+1)+h[i]*m[i]*(b-2*a+t)+ys[i+1]*(-2*b+3*a)+h[i]*m[i+1]*(b-a);};}
