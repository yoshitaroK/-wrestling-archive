// 22.5–25.5秒:6,476枚の板が、マットを囲む巨大なアリーナになる。時計は 0:00 → 6:00 へ戻る。「あの6分は、ここにある。」→ 一点に縮む
// 25.5–30.0秒:ロゴ
export default async function(X,D,want){
const {T,B,VW,VH,E,lin,ss,lerp,clamp,noise,hash}=X;const N=D.n.videos;
if(want('H')){
 const r=X.rng(21),SL=33*Math.PI/180,R0=16.2,K=36;
 const lay=s=>{const o=[];for(let k=0;k<K;k++){const R=R0+k*s*1.10*Math.cos(SL),y=.9+k*s*1.10*Math.sin(SL),n=Math.floor(2*Math.PI*R/(s*4/3*1.05));o.push([R,y,n]);}return o;};
 let lo=.2,hi=2;for(let i=0;i<40;i++){const m=(lo+hi)/2;if(lay(m).reduce((a,b)=>a+b[2],0)>=N)lo=m;else hi=m;}const s=lo,rows=lay(s);let ex=rows.reduce((a,b)=>a+b[2],0)-N;
 const P=new Float32Array(N*4),Q=new Float32Array(N*4);let i=0;rows.forEach(([R,y,n],k)=>{const m=n-(k===K-1?ex:0),ph=r()*6.28;for(let j=0;j<m&&i<N;j++,i++){P.set([R,y,ph+j/n*2*Math.PI,k/K],i*4);Q.set([r(),r(),r(),Math.floor(r()*256)],i*4);}});console.log('arena',i,'s',s.toFixed(3),'ex',ex);
 const g=new T.InstancedBufferGeometry();g.setAttribute('position',new T.BufferAttribute(new Float32Array([-.5,-.5,0,.5,-.5,0,.5,.5,0,-.5,.5,0]),3));g.setAttribute('uv',new T.BufferAttribute(new Float32Array([0,0,1,0,1,1,0,1]),2));g.setIndex([0,1,2,0,2,3]);
 g.setAttribute('a',new T.InstancedBufferAttribute(P,4));g.setAttribute('b',new T.InstancedBufferAttribute(Q,4));g.instanceCount=i;
 const mt=new T.ShaderMaterial({side:T.DoubleSide,uniforms:{map:{value:await X.img('img/atlas.jpg',{an:4})},s:{value:s},sl:{value:SL},k:{value:0},im:{value:0},t:{value:0},gain:{value:1},hit:{value:0},arc:{value:0},warm:{value:0}},
  vertexShader:`attribute vec4 a,b;uniform float s,sl,k,im,t,arc;varying vec2 v;varying float dp,fr,lit,rr;
  mat3 rot(vec3 a,float g){a=normalize(a);float s=sin(g),c=cos(g),o=1.-c;return mat3(o*a.x*a.x+c,o*a.x*a.y-a.z*s,o*a.z*a.x+a.y*s,o*a.x*a.y+a.z*s,o*a.y*a.y+c,o*a.y*a.z-a.x*s,o*a.z*a.x-a.y*s,o*a.y*a.z+a.x*s,o*a.z*a.z+c);}
  void main(){float th=a.z+t*.10*(1.+.25*(b.x-.5)*0.);float aa=fract(a.z/6.28318);
   float d=clamp(k*1.9-(.55*b.x+.35*a.w),0.,1.);float u=1.-pow(1.-d,4.);
   vec3 c=vec3(cos(th)*a.x,a.y,sin(th)*a.x);vec3 inn=-vec3(cos(th),0.,sin(th));vec3 tx=normalize(cross(vec3(0.,1.,0.),inn));float til=sl+.42;vec3 up=normalize(vec3(0.,1.,0.)*sin(til)-inn*cos(til));
   vec3 f=vec3((b.x-.5)*70.,26.+b.y*70.,(b.z-.5)*70.)+c*.6;vec3 p=mix(f,c,u);
   vec3 nn=cross(tx,up);mat3 M=mat3(tx,up,nn)*rot(vec3(b.x-.5,b.y-.5,b.z-.4),(1.-u)*9.*(b.z-.2));
   float q=clamp(im*1.35-.35*(a.w*.6+b.y*.4),0.,1.);q=q*q*q;float sw=q*3.4*(.6+.6*b.x);mat2 W=mat2(cos(sw),-sin(sw),sin(sw),cos(sw));p.xz=W*p.xz;p=mix(p,vec3(0.,2.2,0.),q);
   float sc=s*.94*(1.-.86*q);vec3 l=M*(position*vec3(4./3.,1.,1.)*sc);float cc=mod(b.w,16.),rw=floor(b.w/16.);v=(vec2(cc,15.-rw)+.04+uv*.92)/16.;
   fr=abs(dot(normalize(M*vec3(0.,0.,1.)),normalize(cameraPosition-p)));lit=u;rr=b.z;vec4 mv=modelViewMatrix*vec4(p+l,1.);dp=-mv.z;gl_Position=projectionMatrix*mv;}`,
  fragmentShader:`precision highp float;varying vec2 v;varying float dp,fr,lit,rr;uniform sampler2D map;uniform float gain,hit,im,warm;void main(){vec3 c=texture2D(map,v).rgb;float l=dot(c,vec3(.25,.65,.1));c=mix(c,vec3(l),.18)*1.3;c=pow(c,vec3(1.1))*(.45+.75*fr);c*=mix(1.,.7+.6*rr,.6)*gain;c+=vec3(1.,.93,.85)*hit*(.10+.5*l);c*=mix(vec3(1.),vec3(1.12,1.0,.86),warm);c+=vec3(1.4,.35,.2)*im*im*.5;c*=smoothstep(.4,3.,dp)*exp(-max(0.,dp-55.)*.02);gl_FragColor=vec4(c,1.);}`});
 const me=new T.Mesh(g,mt);me.frustumCulled=false;
 // マット(本物と同じ比率:直径9mの円、外側1mの赤い帯、中央1mの円)
 const M=10.6,mat=new T.Mesh(new T.PlaneGeometry(34,34),new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{arc:{value:0},op:{value:1},hit:{value:0},t:{value:0}},vertexShader:'varying vec2 v;void main(){v=(uv-.5)*34.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`precision highp float;varying vec2 v;uniform float arc,op,hit,t;float ln(float d,float w){return smoothstep(w,w*.4,abs(d));}void main(){float r=length(v),M=${M};float an=fract(.25-atan(v.y,v.x)/6.28318);float on=smoothstep(arc+.002,arc-.002,an)*step(.001,arc);if(arc>=1.)on=1.;
   vec3 c=vec3(.010,.011,.014)*smoothstep(17.,13.,r);float z=smoothstep(M*.778-.03,M*.778+.03,r)*smoothstep(M+.03,M-.03,r);float tk=smoothstep(.10,.05,abs(fract(an*60.)-.5)-.36);
   c+=z*(vec3(.12,.004,.008)+on*vec3(1.25,.03,.055)*(.72+.28*step(.06,fract(an*60.)))*(1.+hit*1.6));c+=ln(r-M*.111,.07)*vec3(.9)*(.25+.75*on);c+=ln(r-14.1,.05)*vec3(.35);
   float hd=exp(-pow((an-arc)*60.,2.)*.35)*step(arc,.999)*step(.001,arc);c+=z*hd*vec3(3.,1.6,1.3);
   c+=vec3(.5,.02,.03)*exp(-abs(r-M*.89)*.55)*(.10+.34*on);gl_FragColor=vec4(c*op,1.);}`}));mat.rotation.x=-Math.PI/2;mat.renderOrder=-2;
 // マットの上の時計
 const dg=await X.Digits.make({size:300,ro:1,mat:{c:[1,.05,.07],add:true}});const gp=new T.Group();gp.add(dg.grp);gp.rotation.x=-Math.PI/2;gp.scale.setScalar(.0295);gp.position.set(0,.02,0);
 const sc=new T.Scene();sc.add(mat,me,gp);const cam=new T.PerspectiveCamera(60,VW/VH,.2,400);
 const o=X.ortho(),t1=X.label(await X.text('あの6分は、',{font:X.FONT.min,size:158,ls:.03})),t2=X.label(await X.text('ここにある。',{font:X.FONT.min,size:158,ls:.03})),sh=X.solid([0,0,0]);
 const s1=X.glow([1,.9,.8],{p:4});o.add(s1,t1,t2);t1.renderOrder=t2.renderOrder=5;
 const pt=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,uniforms:{op:{value:0}},vertexShader:'varying vec2 v;void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 v;uniform float op;void main(){float r=length(v);gl_FragColor=vec4(0.,0.,0.,op*smoothstep(1.,.35,r));}'}));pt.renderOrder=2;o.add(pt);
 const IM=25.125;
 X.addShot({name:'H',t0:22.5,t1:25.5,sub:lt=>lt>2.7?2.6:1.3,shut:1.05,draw(t,lt){
  const p=E.inOutCubic(lin(.30,1.62,lt)),im=lin(IM-22.5,2.985,lt),hit=(t>=24?Math.exp(-(t-24)*4.5):0)+(t>=24.75?.75*Math.exp(-(t-24.75)*6):0),h0=Math.exp(-lt*5);
  const u=mt.uniforms;u.k.value=lin(-.12,1.42,lt);u.im.value=im;u.t.value=lt;u.gain.value=lerp(.75,1.15,ss(.6,1.5,lt))*(1-.35*ss(.7,1.4,lt)*(1-ss(1.42,1.5,lt)));u.hit.value=.9*hit+.6*h0;u.warm.value=ss(1.4,1.6,lt);
  const arc=E.inOutCubic(lin(.12,1.5,lt));mat.material.uniforms.arc.value=arc>=.999?1:arc;mat.material.uniforms.hit.value=hit;mat.material.uniforms.op.value=1-ss(.2,.9,im);
  const q=Math.round(360*E.inOutCubic(lin(.12,1.5,X.CUR.tf-22.5)));dg.set(Math.floor(q/60)+':'+String(q%60).padStart(2,'0'),{track:-4});dg.ms.forEach(m=>{m.material.uniforms.op.value=(.95-.72*ss(1.5,1.9,lt)*1)*(1-im)*ss(0,.2,lt);m.renderOrder=1;});
  const az=-1.15+lt*.16+1.35*(1-E.outCubic(lin(0,1.7,lt)))*-1,el=lerp(.10,.86,p)+.05*lin(1.6,2.6,lt)+.5*E.inCubic(im),di=lerp(9,35,p)+3.4*lin(1.5,2.7,lt)-21*E.inCubic(im);
  const ty=lerp(6.2,.4,p),of=lerp(16,0,p);cam.position.set(Math.cos(az)*Math.cos(el)*di,Math.sin(el)*di+lerp(1.2,0,p),Math.sin(az)*Math.cos(el)*di);const shk=X.shake(t);cam.up.set(0,1,0);cam.lookAt(-Math.cos(az)*of+shk.x*.01,ty+shk.y*.01,-Math.sin(az)*of);cam.rotateZ(lerp(.16,0,p)+shk.r*1.5+.6*E.inCubic(im));cam.fov=lerp(70,43,p);
  gp.rotation.z=-az-Math.PI/2;                                                             // 時計はいつもこちら向き
  gp.rotation.set(-Math.PI/2,0,0);gp.rotation.order='YXZ';gp.rotation.y=Math.PI/2-az;
  X.draw(sc,cam);
  const a1=E.outExpo(lin(.75,1.25,lt)),a2=E.outExpo(lin(1.5,1.95,lt)),z=1+.035*lin(1.5,2.6,lt)+.035*(t>=24.75?Math.exp(-(t-24.75)*9):0)-E.inCubic(im)*.9,op=1-ss(.45,.95,im);
  X.put(t1,-96*z,98*z,z*(1+.10*(1-a1)));X.put(t2,96*z,-98*z,z*(1+.22*(1-a2)));t1.material.uniforms.op.value=a1*op;t2.material.uniforms.op.value=(lt>=1.5?1:0)*Math.min(1,a2*1.6)*op;
  pt.scale.set(1500,800,1);pt.material.uniforms.op.value=.62*ss(.6,1.2,lt)*op;s1.scale.set(2600*E.inCubic(im),2600*E.inCubic(im),1);s1.material.uniforms.op.value=2.2*im*im*im;
  X.applyShake(o.cam,t,.6);X.draw(o,o.cam);},
  post:(t,lt)=>{const im=lin(IM-22.5,3.0,lt),hit=t>=24?Math.exp(-(t-24)*6):0;return{bloom:.32+.5*im*im,hal:.05,vig:.42,grain:.05,ca:.002+.006*hit+.016*im*im,exposure:(1+.8*Math.exp(-lt*8)+.55*hit)*(t>=25.5-.045?0:1),lb:.13*(1-E.outCubic(lin(0,.5,lt))),zb:.20*E.inCubic(im)+.03*hit,dist:-.10*im*im,con:1.08};}});
}
if(want('I')){
 const lg=await X.img('img/logo.png',{an:8});const sc=new T.Scene(),cam=new T.PerspectiveCamera(50,VW/VH,.2,600);
 const zero=Array.from({length:N},()=>[0,0]);const me=await X.S.swarm(zero,zero,1,1,33);sc.add(me);const mu=me.material.uniforms;
 const o=X.ortho();const LW=1240,LH=LW*1152/2928;
 const rg=X.glow([.85,.035,.03],{p:2.2}),rg2=X.glow([1,.42,.10],{p:3.2}),st=X.glow([1,.55,.30],{p:1.2,streak:60});
 const lm=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,uniforms:{map:{value:lg},sweep:{value:-1},gain:{value:1},op:{value:1},wh:{value:0},pl:{value:0}},vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`precision highp float;varying vec2 v;uniform sampler2D map;uniform float sweep,gain,op,wh,pl;void main(){vec4 c=texture2D(map,v);vec3 k=c.rgb*1.22*gain;float s=v.x+v.y*.22;k+=vec3(1.5,1.25,1.0)*exp(-pow((s-sweep)/.045,2.))*.9;k=mix(k,vec3(2.4,2.2,2.0),wh);vec2 q=(v-vec2(.7105,.75))*vec2(2928.,1152.)/1152.;float b=smoothstep(.22,.16,max(abs(q.x)*.80,abs(q.y)));k+=vec3(1.3,.55,.25)*b*pl;if(c.a<.004)discard;gl_FragColor=vec4(k,c.a*op);}`}));lm.frustumCulled=false;
 const ls=X.photo(lg,{fill:[0,0,0],fillK:1,lod:4});const vg=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,uniforms:{op:{value:0}},vertexShader:'varying vec2 v;void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 v;uniform float op;void main(){gl_FragColor=vec4(0.,0.,0.,op*smoothstep(1.,.25,length(v)));}'}));
 const ring=(w)=>new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,blending:T.AdditiveBlending,uniforms:{w:{value:w},op:{value:0},c:{value:new T.Color(1,.5,.32)}},vertexShader:'varying vec2 v;void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 v;uniform float w,op;uniform vec3 c;void main(){float d=length(v);float a=smoothstep(w,0.,abs(d-.9))*step(d,1.)+.05*smoothstep(.0,.9,d)*step(d,.9);gl_FragColor=vec4(c*a*op,1.);}'}));
 const r1=ring(.08),r2=ring(.05),r3=ring(.10);
 // 火の粉
 const NE=520,g=new T.BufferGeometry(),A=new Float32Array(NE*4),P=new Float32Array(NE*3);for(let i=0;i<NE;i++){const an=hash(i+7)*6.2832,sp=.25+Math.pow(hash(i+801),1.6)*1.5;A.set([an,sp,hash(i+1601),hash(i+2401)],i*4);}g.setAttribute('position',new T.BufferAttribute(P,3));g.setAttribute('a',new T.BufferAttribute(A,4));
 const em=new T.Points(g,new T.ShaderMaterial({transparent:true,depthTest:false,blending:T.AdditiveBlending,uniforms:{t:{value:0},px:{value:X.PX}},vertexShader:`attribute vec4 a;uniform float t,px;varying float k;void main(){float e=1.-exp(-t*3.2*(.6+a.z));vec2 d=vec2(cos(a.x),sin(a.x)*.62);vec2 p=d*(120.+a.y*900.*e);p.y+=t*(18.+50.*a.w)+sin(t*2.+a.w*20.)*14.;p.x+=sin(t*1.4+a.z*30.)*22.;float life=1.6+3.4*a.w;k=max(0.,1.-t/life)*(.55+.45*sin(t*(14.+20.*a.z)+a.w*40.));gl_Position=projectionMatrix*modelViewMatrix*vec4(p,0.,1.);gl_PointSize=px*(2.2+5.5*a.z*a.z);}`,fragmentShader:'varying float k;void main(){float r=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(vec3(2.4,.72,.20)*k*pow(max(0.,1.-r),1.4),1.);}'}));em.frustumCulled=false;
 const nm=X.label(await X.text('レスリング配信アーカイブ',{font:X.FONT.min,size:60,ls:.16}));const url='japanwrestlingchannel.com';const ut=await X.text(url,{font:X.FONT.num,weight:600,size:132,ls:.035,res:1.5});const um=X.label(ut);const bar=X.solid([1.3,.05,.05]);const cur=X.solid([1.4,.10,.08]);
 const cr=X.label(await X.text('PHOTO © Kotone Narikuni / Japan Wrestling Channel    数字は2026年12月22日時点',{font:X.FONT.sans,weight:500,size:26,ls:.03,res:1.5}));
 [vg,rg,rg2,st,r1,r2,r3,em,ls,lm,nm,bar,um,cur,cr].forEach((m,i)=>{m.renderOrder=i;o.add(m);});
 X.addShot({name:'I',t0:25.5,t1:30.0,sub:lt=>lt<.35?3:1.1,shut:1,draw(t,lt){
  const p=E.outExpo(lin(0,.55,lt)),s=X.shake(t),pu=1+.028*lt/4.5;
  mu.ex.value=.05+E.outExpo(lin(0,1.6,lt))*1.15+lt*.02;mu.k1.value=0;mu.k2.value=0;mu.t.value=lt*.55;mu.gain.value=lerp(1.7,.115,E.outCubic(lin(0,1.0,lt)));mu.red.value=lerp(0,.12,ss(.1,1.1,lt));mu.wh.value=0;
  cam.position.set(Math.sin(lt*.05)*6,0,58);cam.lookAt(s.x*.012,s.y*.012,0);cam.rotation.z+=s.r+lt*.012;X.draw(sc,cam);
  const y0=148;const k=(1+1.15*(1-E.outExpo(lin(0,.30,lt))))*pu;lm.scale.set(LW*k,LH*k,1);lm.position.set(0,y0,0);ls.scale.set(LW*k*1.01,LH*k*1.01,1);ls.position.set(10,y0-16,0);ls.material.uniforms.op.value=.7;
  const lu=lm.material.uniforms;lu.wh.value=Math.exp(-lt*11);lu.gain.value=1+.5*Math.exp(-lt*4)+(lt>1.5?.18*Math.exp(-(lt-1.5)*6):0);lu.sweep.value=lt<1.35?-1:lt<2.6?lerp(-.15,1.35,E.inOutCubic(lin(1.4,2.3,lt))):lerp(-.15,1.35,E.inOutCubic(lin(3.0,3.9,lt)));const pp=lt-3.0;lu.pl.value=pp>0?Math.exp(-pp*4):0;
  vg.scale.set(2100,1250,1);vg.position.set(0,-10,0);vg.material.uniforms.op.value=.72*ss(.25,1.0,lt);rg.scale.set(2500,1700,1);rg.position.set(0,y0-20,0);rg.material.uniforms.op.value=.13+1.0*Math.exp(-lt*3.4)+.02*Math.sin(lt*4);rg2.scale.set(1500,900,1);rg2.position.set(60,y0,0);rg2.material.uniforms.op.value=.05+1.1*Math.exp(-lt*6);
  st.scale.set(3200,3200,1);st.position.set(0,y0-10,0);st.material.uniforms.op.value=1.5*Math.exp(-lt*4.5);
  const rr=(m,a,d,v)=>{const x=lin(a,a+d,lt),e=E.outCubic(x);m.scale.set(300+v*e,300+v*e,1);m.position.set(0,y0,0);m.material.uniforms.op.value=lt<a?0:1.1*(1-x)*(1-x);};rr(r1,0,.8,3000);rr(r2,.09,1.0,2300);
  {const x=lin(3.0,3.9,lt),e=E.outCubic(x),px=(.7105-.5)*LW*k,py=y0+.25*LH*k;r3.scale.set(90+620*e,90+620*e,1);r3.position.set(px,py,0);r3.material.uniforms.op.value=lt<3?0:.75*(1-x)*(1-x);}
  em.position.set(0,y0,0);em.material.uniforms.t.value=lt;
  const a1=E.outExpo(lin(.75,1.35,lt));X.put(nm,0,-160-16*(1-a1),pu);nm.material.uniforms.op.value=a1;
  const n=url.length,ty=lin(1.125,1.125+n*.0375,lt),W0=um.pw*pu;X.put(um,0,-292,pu);um.material.uniforms.wipe.value.set(0,ty>=1?1.05:Math.floor(ty*n+1e-6)/n*.985+.004,0,0);um.material.uniforms.soft.value=.001;um.material.uniforms.op.value=lt>=1.125?1:0;
  const cx=-W0/2+W0*Math.min(1,Math.floor(ty*n+1e-6)/n)+10;cur.scale.set(7,96*pu,1);cur.position.set(cx+4,-290,0);cur.material.opacity=lt<1.0?0:ty<1?1:((lt-2.06)%.75<.375&&lt<3.4?1:0);
  const b1=E.outExpo(lin(.70,1.4,lt));bar.scale.set((W0-30)*b1,4,1);bar.position.set(0,-216,0);bar.material.opacity=.9;
  const c1=ss(1.9,2.5,lt);X.put(cr,0,-478,1);cr.material.uniforms.op.value=.72*c1;X.applyShake(o.cam,t,1);X.draw(o,o.cam);},
  post:(t,lt)=>({bloom:.30+.5*Math.exp(-lt*4),hal:.06,vig:.45,grain:.045,ca:.0012+.022*Math.exp(-lt*6)+(lt>1.5?0:0),exposure:1+1.6*Math.exp(-lt*9),flash:.85*Math.exp(-lt*20),flashCol:[1,.93,.86],zb:.16*Math.exp(-lt*8),dist:-.10*Math.exp(-lt*7),con:1.06})});
}
}
