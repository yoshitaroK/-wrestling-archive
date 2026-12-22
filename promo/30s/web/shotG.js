// 16.5–22.5秒:決勝が、始まる。→ 組・崩・投・勝 → 6,668の成績 → 勝った日も、負けた日も。
export default async function(X,D,want){
const {T,B,VW,VH,E,lin,ss,lerp,clamp,noise,hash}=X;
const cutPlace=(i)=>D.box[String(i)];
if(want('G1')){
 // 再生画面の枠を、選手が突き破る
 const id=116,bg=await X.img(`img/p${id}.jpg`),ct=await X.img(`img/cut/${id}.png`),[x0,y0,x1,y1,pw,ph]=cutPlace(id);
 const sc=new T.Scene(),cam=new T.PerspectiveCamera(40,VW/VH,.1,400);const FW=32,FH=18,Z=1.0;           // 枠 16:9
 const IW=FW*Z,IH=IW*ph/pw,oy=-.6;                                                                    // 写真の置き方(枠の中では上下が切れる)
 const fr=X.photo(bg,{sat:.9,con:1.15,gain:.5,lod:2.2,round:[.7,FW,FH],depth:true});fr.scale.set(FW,FH,1);fr.material.uniforms.uvt.value.set(1/Z,FH/IH,0,-oy/IH);
 const cu=X.photo(ct,{sat:1.05,con:1.18,gain:1.22});const cw=(x1-x0)/pw*IW,chh=(y1-y0)/ph*IH,cx=((x0+x1)/2/pw-.5)*IW,cy=(.5-(y0+y1)/2/ph)*IH+oy;cu.scale.set(cw,chh,1);
 const sh=X.photo(ct,{fill:[0,0,0],fillK:1,lod:4.5});sh.scale.set(cw,chh,1);
 // 枠の線・再生バー
 const edge=new T.Mesh(new T.PlaneGeometry(FW+.5,FH+.5),new T.ShaderMaterial({transparent:true,depthTest:false,uniforms:{},vertexShader:'varying vec2 v;void main(){v=uv-.5;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:`varying vec2 v;void main(){vec2 s=vec2(${FW+.5},${FH+.5});vec2 q=abs(v*s)-(vec2(${FW}.,${FH}.)*.5-.7);float d=length(max(q,0.))+min(max(q.x,q.y),0.)-.7;float a=smoothstep(.07,.03,abs(d));gl_FragColor=vec4(vec3(1.4),a);}`}));
 const bar=(w,h,x,y,c)=>{const m=X.solid(c);m.scale.set(w,h,1);m.position.set(x,y,.02);return m;};
 const b0=bar(FW-2.4,.16,0,-FH/2+1.25,[.35,.35,.38]),b1=bar(1,.2,0,-FH/2+1.25,[1.6,.03,.06]),kn=new T.Mesh(new T.CircleGeometry(.34,40),new T.MeshBasicMaterial({color:new T.Color(1.8,.05,.08),depthTest:false,transparent:true}));
 const tm=X.label(await X.text('6:00',{font:X.FONT.num,weight:600,size:100}));const tk=.0105;tm.scale.set(tm.pw*tk,tm.ph*tk,1);tm.position.set(FW/2-1.9,-FH/2+2.05,.03);
 const pf=new T.Mesh(new T.ShapeGeometry((()=>{const s=new T.Shape();s.moveTo(0,0);s.lineTo(0,1);s.lineTo(.86,.5);s.closePath();return s;})()),new T.MeshBasicMaterial({color:new T.Color(1.6,1.6,1.6),depthTest:false,transparent:true}));pf.position.set(-FW/2+1.25,-FH/2+1.72,.03);pf.scale.setScalar(.8);
 // うしろを流れる巨大な FINAL
 const mk=X.label(await X.text('FINAL  FINAL  FINAL  ',{font:X.FONT.num,weight:700,size:900,stroke:5,res:.8}),{c:[.55,.03,.05]});const mk2=X.label(mk.material.uniforms.map.value,{c:[.55,.03,.05]});const ms=.040;[mk,mk2].forEach((m,i)=>{m.scale.set(m.pw*ms,m.ph*ms,1);m.position.set(0,i?-13:13,-16);});
 const rg=X.glow([.75,.03,.06],{p:2.0});rg.scale.set(90,60,1);rg.position.z=-22;
 [rg,mk,mk2,fr,edge,sh,b0,b1,kn,tm,pf,cu].forEach((m,i)=>{m.renderOrder=i;sc.add(m);});
 const o=X.ortho();const cs=[];const str=['決','勝','が','、','始','ま','る','。'];const sz=[232,232,150,150,232,150,150,150];let x=0;for(let i=0;i<str.length;i++){const m=X.label(await X.text(str[i],{font:X.FONT.min,weight:900,size:sz[i]}));m.adv=(str[i]==='、'||str[i]==='。')?sz[i]*.55:sz[i]*.98;m.bx=x+m.adv/2;m.bl=str[i]==='、'?-sz[i]*.36:str[i]==='。'?-sz[i]*.34:(232-sz[i])*-.36;if('、。'.includes(str[i]))m.bx=x+m.pw/2-4;x+=m.adv;cs.push(m);o.add(m);}const totW=x;
 const dk=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,uniforms:{op:{value:0}},vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 v;uniform float op;void main(){gl_FragColor=vec4(0.,0.,0.,op*smoothstep(1.,.0,v.y)*smoothstep(1.02,.55,v.x));}'}));dk.scale.set(VW,520,1);dk.position.set(0,-VH/2+260,0);dk.renderOrder=-1;o.add(dk);
 X.addShot({name:'G1',t0:16.5,t1:18.0,sub:lt=>lt<.25||lt>1.33?2.4:1.2,shut:1,draw(t,lt,u){
  const p=E.outExpo(lin(.02,.62,lt)),q=E.outCubic(lin(.0,1.4,lt)),w=E.inCubic(lin(1.22,1.5,lt));
  const yaw=lerp(0,.52,p)-.10*lin(.4,1.5,lt)-w*1.0,pit=lerp(0,.10,p),d=lerp(23.5,34.5,p)-1.8*lin(.4,1.5,lt)-10*w;cam.position.set(Math.sin(yaw)*d+w*10,Math.sin(pit)*d,Math.cos(yaw)*d);const s=X.shake(t);cam.up.set(s.r*2-.03*p-w*.3,1,0);cam.lookAt(lerp(0,-1.6,p)+s.x*.014+w*8,lerp(oy*0,-.6,p)+s.y*.014,2*p);
  const z=9.5*p+1.5*lin(.4,1.5,lt),g=1+.10*p;cu.position.set(cx*g,cy*g+.6*p,z);cu.scale.set(cw*g,chh*g,1);cu.rotation.z=-.02*p;sh.position.set(cx-1.6*p,cy-1.0*p,.04);sh.material.uniforms.op.value=.62*p;
  const pr=.02+lin(0,1.5,lt)*.05;const L=FW-2.4;b1.scale.x=L*pr;b1.position.x=-L/2+L*pr/2;kn.position.set(-L/2+L*pr,-FH/2+1.25,.03);
  mk.position.x=-30*lt;mk2.position.x=30*lt-10;rg.material.uniforms.op.value=.55;fr.material.uniforms.gain.value=lerp(1.2,.42,p);fr.material.uniforms.lod.value=lerp(.01,2.6,p);
  X.draw(sc,cam);
  const k=.98,ox=-900,oyy=-352;dk.material.uniforms.op.value=.78*ss(.15,.5,lt)*(1-w);cs.forEach((m,i)=>{const at=.1875+i*.0469*(1),a=E.outExpo(lin(at,at+.30,lt)),h=lt>at?1:0;X.put(m,ox+m.bx*k,oyy+m.bl+60*(1-a),k*(1+.5*(1-a)));m.material.uniforms.op.value=h*Math.min(1,a*1.4)*(1-w);});X.applyShake(o.cam,t,.7);X.draw(o,o.cam);},
  post:(t,lt)=>({bloom:.26,hal:.06,vig:.45,grain:.05,ca:.003+.016*Math.exp(-lt*7),exposure:1+1.8*Math.exp(-lt*13),flash:.75*Math.exp(-lt*22),zb:.12*Math.exp(-lt*9)+.10*E.inCubic(lin(1.25,1.5,lt)),dist:-.06*Math.exp(-lt*8),con:1.1})});
}
if(want('G2')){
 // 組・崩・投・勝(漢字がまず出て、16分音符おくれて選手が飛び込む)
 const C=[{k:'組',e:'TIE UP',id:100,bg:[.86,.86,.85],ink:[.012,.012,.016],h:1.02,x:380,y:-60,kx:-400,ky:10},{k:'崩',e:'BREAK DOWN',id:92,bg:[.62,.010,.026],ink:[.010,.0,.004],h:.70,x:-330,y:-196,kx:360,ky:20},{k:'投',e:'THROW',id:165,bg:[.006,.006,.009],ink:[.92,.92,.92],h:1.10,x:330,y:-6,kx:-370,ky:10},{k:'勝',e:'WIN',id:168,bg:[.92,.90,.88],ink:[.72,.010,.03],h:1.20,x:-380,y:-120,kx:370,ky:10}];
 const o=X.ortho(),bg=X.solid([1,1,1]);bg.scale.set(VW*1.3,VH*1.3,1);bg.renderOrder=0;o.add(bg);
 for(const c of C){c.km=X.label(await X.text(c.k,{font:X.FONT.min,weight:900,size:1080,res:.95}));c.em=X.label(await X.text(c.e,{font:X.FONT.num,weight:700,size:120,ls:.03}));const tx=await X.img(`img/cut/${c.id}.png`);c.m=X.photo(tx,{sat:1.05,con:1.2,gain:1.25});c.s=X.photo(tx,{fill:[0,0,0],fillK:1,lod:3.5});c.km.renderOrder=1;c.s.renderOrder=2;c.m.renderOrder=3;c.em.renderOrder=4;o.add(c.km,c.s,c.m,c.em);}
 X.addShot({name:'G2',t0:18.0,t1:19.5,cuts:[18.375,18.75,19.125],sub:lt=>{const b=lt%B;return b>.03&&b<.21?3.2:1.2;},draw(t,lt){const i=clamp(Math.floor(lt/B),0,3),bt=lt-i*B,c=C[i],d=c.x>0?1:-1;C.forEach((q,j)=>{for(const m of [q.km,q.s,q.m,q.em])m.visible=j===i;});
  const D4=B/4,ct=bt-D4,a=Math.exp(-bt*20),p=E.outExpo(lin(D4*.55,D4*.55+.20,bt)),b=ct>0?Math.exp(-ct*14):1;                       // p:選手が入ってくる度合い
  bg.material.color.setRGB(...c.bg);X.put(c.km,lerp(c.kx*.70,c.kx,p),c.ky,lerp(1.05,1.0,p)+.16*a+.03*bt/B);c.km.material.uniforms.c1.value.setRGB(...c.ink);c.km.rotation.z=-d*.03*a;
  const h=VH*c.h*(1+.30*(1-p)+.05*bt/B);c.m.scale.set(h*c.m.asp,h,1);c.m.position.set(c.x+d*(1500*(1-p)-14*bt/B),c.y,0);c.m.rotation.z=-d*.10*(1-p);c.s.scale.copy(c.m.scale);c.s.position.set(c.m.position.x-d*30,c.y-30,0);c.s.rotation.z=c.m.rotation.z;c.s.material.uniforms.op.value=.45;
  c.em.visible=false;X.applyShake(o.cam,t,1.0);X.draw(o,o.cam);},
  post:(t,lt)=>{const bt=lt%B,ct=bt-B/4;return{bloom:.10,vig:.28,grain:.06,ca:.003+.012*Math.exp(-bt*18)+(ct>0?.010*Math.exp(-ct*16):0),exposure:1+.35*Math.exp(-bt*26),dist:-.05*Math.exp(-bt*12),con:1.12};}});
}
if(want('G3')){
 // 影のレスラーのまわりを、本物の成績の行が回る
 const tx=await X.img('img/cut/83.png'),sc=new T.Scene(),cam=new T.PerspectiveCamera(42,VW/VH,.1,400);
 const man=X.photo(tx,{sat:0,con:1.2,gain:.035,rim:[-26,-16,2.6,2.2],rimC:[1,.10,.12],depth:true,depthWrite:true,cut:.4});const mh=25;man.scale.set(mh*man.asp,mh,1);man.position.set(0,-1.2,0);
 const man2=X.photo(tx,{sat:0,con:1,gain:0,rim:[24,-20,1.2,2.4],rimC:[.85,.9,1],depth:true,add:true,cut:.4});man2.scale.copy(man.scale);man2.position.copy(man.position);man2.position.z=.01;
 const L=D.lines,rings=[];await X.needFont(700,X.FONT.sans,L.join(''));const ns=9;
 for(let i=0;i<ns;i++){const CW=8192,CH=96,cv=document.createElement('canvas');cv.width=CW;cv.height=CH;const x=cv.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,CW,CH);x.fillStyle='#fff';x.font='700 58px "Noto Sans JP"';x.textBaseline='middle';let q=0,j=i*23;const seg=[];while(q<CW-200){const s=L[j++%L.length];const w=x.measureText(s).width+70;if(q+w>CW)break;seg.push([s,q]);q+=w;}const ex=(CW-q)/seg.length;seg.forEach(([s,a],n)=>x.fillText(s,a+ex*n,CH*.5));
  const tex=X.ctex(cv,{an:16});tex.wrapS=T.RepeatWrapping;const R=[17,20.5,15.5,23,18.5,21.5,16.2,24.5,19][i],y=(i-(ns-1)/2)*2.75,hh=[1.15,.9,1.35,.8,1.6,.9,1.25,.8,1.1][i]*1.25;const g=new T.CylinderGeometry(R,R,hh,160,1,true);const rep=2*Math.PI*R/(hh*CW/CH);
  const m=new T.Mesh(g,new T.ShaderMaterial({side:T.DoubleSide,transparent:true,depthWrite:false,blending:T.AdditiveBlending,uniforms:{map:{value:tex},off:{value:0},rep:{value:Math.max(1,Math.round(rep))},c:{value:new T.Color(...(i===4?[1.5,.07,.10]:[.92,.92,.95]))},op:{value:1}},vertexShader:'varying vec2 v;varying float f;void main(){v=uv;vec4 p=modelViewMatrix*vec4(position,1.);f=(modelMatrix*vec4(position,1.)).z;gl_Position=projectionMatrix*p;}',fragmentShader:'precision highp float;varying vec2 v;varying float f;uniform sampler2D map;uniform float off,rep,op;uniform vec3 c;void main(){vec2 u=vec2(gl_FrontFacing?v.x:v.x,v.y);float a=texture2D(map,vec2(u.x*rep+off,u.y)).r;float k=smoothstep(-26.,14.,f);gl_FragColor=vec4(c*a*mix(.10,1.05,k*k)*op,1.);}'}));m.frustumCulled=false;m.renderOrder=3;m.position.y=y;m.rotation.x=[.10,-.06,.05,-.10,.03,.09,-.05,.07,-.09][i];m.rotation.z=[.04,-.05,.06,.03,-.04,.05,-.03,-.06,.04][i];rings.push([m,(i%2?1:-1)*[.55,.4,.7,.35,.85,.45,.6,.35,.5][i],R]);sc.add(m);}
 man.renderOrder=1;man2.renderOrder=2;sc.add(man,man2);const rg=X.glow([.95,.03,.06],{p:1.9});rg.scale.set(70,56,1);rg.position.set(0,2,-26);rg.renderOrder=0;sc.add(rg);
 const o=X.ortho(),dg=await X.Digits.make({size:430,ro:5,mat:{}}),l1=X.label(await X.text('の成績。',{font:X.FONT.min,weight:900,size:120,ls:.02}));l1.renderOrder=6;const sh=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,uniforms:{op:{value:0}},vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 v;uniform float op;void main(){gl_FragColor=vec4(0.,0.,0.,op*smoothstep(1.,.42,v.y)*smoothstep(1.,.62,v.x));}'}));sh.scale.set(1720,560,1);sh.position.set(-VW/2+860,-VH/2+270,0);sh.renderOrder=2;o.add(sh,dg.grp,l1);
 X.addShot({name:'G3',t0:19.5,t1:21.0,sub:lt=>lt<.3||lt>1.3?2.4:1.4,shut:1.1,draw(t,lt){
  const p=E.outExpo(lin(0,.9,lt)),w=E.inCubic(lin(1.22,1.5,lt));rings.forEach(([m,s],i)=>{m.material.uniforms.off.value=s*(lt*.16+.55*p)+i*.13;const e=E.outExpo(lin(i*.02,.45+i*.02,lt));m.scale.set(lerp(3.2,1,e),1,lerp(3.2,1,e));m.material.uniforms.op.value=e;});
  const a=lerp(-.75,.18,p)+.10*lt,d=lerp(34,42,p)-22*w;cam.position.set(Math.sin(a)*d,lerp(-7,2.5,p),Math.cos(a)*d);const s=X.shake(t);cam.up.set(lerp(.18,-.03,p)+s.r,1,0);cam.lookAt(s.x*.014,s.y*.014+.2,0);man.rotation.y=man2.rotation.y=a*.85;man.position.z=0;rg.material.uniforms.op.value=.42+.35*Math.exp(-lt*6);
  X.draw(sc,cam);const A=E.outExpo(lin(.1875,.62,lt)),A2=E.outExpo(lin(.28,.75,lt)),fo=1-ss(1.36,1.48,lt);sh.material.uniforms.op.value=.93*A;dg.set('6,668');dg.grp.scale.setScalar(.90);dg.grp.position.set(-VW/2+74+dg.w*.45,-334-40*(1-A),0);dg.ms.forEach(m=>{m.material.uniforms.op.value=A*fo;m.renderOrder=5;});X.put(l1,-VW/2+74+dg.w*.90+l1.pw/2+6,-390-40*(1-A2),1);l1.material.uniforms.op.value=A2*fo;X.applyShake(o.cam,t,.7);X.draw(o,o.cam);},
  post:(t,lt)=>({bloom:.30,hal:.08,vig:.5,grain:.05,ca:.003+.012*Math.exp(-lt*7),exposure:1+1.4*Math.exp(-lt*12),zb:.10*Math.exp(-lt*8)+.12*E.inCubic(lin(1.25,1.5,lt)),con:1.1})});
}
if(want('G4')){
 // 勝った日も、負けた日も。(影絵。顔は見せない)
 const w=await X.img('img/cut/305.png'),l=await X.img('img/cut/140.png');const o=X.ortho();
 const mk=(t,rim,rc)=>X.photo(t,{sat:.0,con:1.1,gain:.004,rim,rimC:rc});const mw=mk(w,[-20,-30,3.6,2.0],[1,.80,.50]),mw2=X.photo(w,{sat:0,gain:0,rim:[24,-22,2.4,2.2],rimC:[1,.62,.30],add:true}),ml=mk(l,[-22,-26,2.6,2.0],[.45,.75,1]),ml2=X.photo(l,{sat:0,gain:0,rim:[16,-26,1.5,2.4],rimC:[.35,.6,1],add:true});
 const g1=X.glow([1,.62,.28],{p:1.5}),g2=X.glow([1,.86,.62],{p:3.2}),h1=X.glow([.10,.30,.55],{p:1.5}),h2=X.glow([.35,.65,.95],{p:3.0});
 const ray=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,blending:T.AdditiveBlending,uniforms:{t:{value:0},c:{value:new T.Color(1,.7,.4)},o:{value:new T.Vector2(.5,.95)},op:{value:1},asp:{value:VW/VH}},vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'precision highp float;varying vec2 v;uniform vec2 o;uniform float t,op,asp;uniform vec3 c;float h(float n){return fract(sin(n*91.7)*43758.5);}float n1(float x){float i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(h(i),h(i+1.),f);}void main(){vec2 d=(v-o)*vec2(asp,1.);float a=atan(d.x,-d.y),r=length(d);float k=n1(a*9.+t*.35)*n1(a*23.-t*.5)*1.7+n1(a*5.-t*.2)*.35;gl_FragColor=vec4(c*k*exp(-r*1.15)*op,1.);}'}));ray.scale.set(VW,VH,1);
 const fl=X.solid([0,0,0]);const t1=X.label(await X.vtext(['勝った日も、'],{size:138})),t2=X.label(await X.vtext(['負けた日も。'],{size:138}));
 // ほこり
 const N=220,g=new T.BufferGeometry(),P=new Float32Array(N*3),S=new Float32Array(N);for(let i=0;i<N;i++){P[i*3]=(hash(i+3)-.5)*VW;P[i*3+1]=(hash(i+503)-.5)*VH*1.2;S[i]=2+hash(i+903)*6;}g.setAttribute('position',new T.BufferAttribute(P,3));g.setAttribute('s',new T.BufferAttribute(S,1));
 const dm=new T.ShaderMaterial({transparent:true,depthTest:false,blending:T.AdditiveBlending,uniforms:{t:{value:0},px:{value:X.PX},c:{value:new T.Color(1,.8,.5)}},vertexShader:'attribute float s;uniform float t,px;varying float a;void main(){vec3 p=position;p.y+=t*(26.+50.*fract(s*9.1));p.x+=sin(t*1.3+s*9.)*18.;p.y=mod(p.y+650.,1300.)-650.;a=.2+.8*fract(s*5.3);gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);gl_PointSize=s*px;}',fragmentShader:'varying float a;uniform vec3 c;void main(){float r=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(c*a*.6*pow(max(0.,1.-r),1.5),1.);}'});const dust=new T.Points(g,dm);dust.frustumCulled=false;
 [g1,h1,ray,g2,h2,mw,mw2,ml,ml2,dust,t1,t2].forEach((m,i)=>{m.renderOrder=i;o.add(m);});
 X.addShot({name:'G4',t0:21.0,t1:22.5,cuts:[21.75],draw(t,lt){const win=lt<.75,bt=win?lt:lt-.75,u=bt/.75;for(const m of [g1,g2,mw,mw2,t1])m.visible=win;for(const m of [h1,h2,ml,ml2,t2])m.visible=!win;
  dm.uniforms.t.value=t;dm.uniforms.c.value.setRGB(...(win?[1,.75,.45]:[.4,.7,1]));ray.material.uniforms.t.value=t*1.4;ray.material.uniforms.c.value.setRGB(...(win?[1,.62,.30]:[.16,.42,.75]));ray.material.uniforms.o.value.set(win?.62:.40,1.06);ray.material.uniforms.op.value=win?1.15:.85;
  if(win){const h=VH*(1.12+.05*u+.10*Math.exp(-bt*9)),x=230-10*u,y=-70;for(const m of [mw,mw2]){m.scale.set(h*mw.asp,h,1);m.position.set(x,y,0);}g1.scale.set(2300,1900,1);g1.position.set(260,220,0);g1.material.uniforms.op.value=.42;g2.scale.set(900,900,1);g2.position.set(262,395,0);g2.material.uniforms.op.value=1.5;X.put(t1,-560,0,1);const w=t1.material.uniforms;w.wipe.value.set(0,E.outCubic(lin(.02,.42,bt)),1,0);w.soft.value=.12;w.op.value=bt<.03?0:1;}
  else{const h=VH*(.80+.03*u+.05*Math.exp(-bt*7)),x=-210+8*u,y=-118;for(const m of [ml,ml2]){m.scale.set(h*ml.asp,h,1);m.position.set(x,y,0);}h1.scale.set(2200,1900,1);h1.position.set(-230,160,0);h1.material.uniforms.op.value=.55;h2.scale.set(820,820,1);h2.position.set(-250,470,0);h2.material.uniforms.op.value=.75;X.put(t2,560,0,1);const w=t2.material.uniforms;w.wipe.value.set(0,E.outCubic(lin(.02,.42,bt)),1,0);w.soft.value=.12;w.op.value=bt<.03?0:1;}
  X.applyShake(o.cam,t,.5);X.draw(o,o.cam);},
  post:(t,lt)=>{const bt=lt<.75?lt:lt-.75;return{bloom:.34,hal:.03,vig:.5,grain:.06,ca:.002+.007*Math.exp(-bt*8),exposure:1+.9*Math.exp(-bt*10),lb:.13*E.outExpo(lin(0,.3,lt)),con:1.08};}});
}
}
