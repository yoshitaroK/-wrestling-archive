// 9.0–12.0秒:6,476枚の板(1枚=動画1本)が爆発し、その枚数の数字になり、最後に ▶ になる
// 12.0–15.0秒:選手 1,483人の名前だけで描いた1枚の写真
export default async function(X,D,want){
const {T,B,VW,VH,E,lin,ss,lerp,clamp,noise,hash}=X;const N=D.n.videos;
// 形の中に、ちょうど n 個のマスを並べる
const fill=(drawFn,w,h,n,seed=1)=>{const k=4,cv=document.createElement('canvas');cv.width=w*k;cv.height=h*k;const x=cv.getContext('2d',{willReadFrequently:true});x.fillStyle='#000';x.fillRect(0,0,w*k,h*k);x.fillStyle='#fff';x.scale(k,k);drawFn(x);const px=x.getImageData(0,0,w*k,h*k).data,at=(a,b)=>{const i=((b*k|0)*w*k+(a*k|0))*4;return px[i]>127;};
 const get=s=>{const o=[],cw=s*4/3;const nx=Math.floor(w/cw),ny=Math.floor(h/s),ox=(w-nx*cw)/2,oy=(h-ny*s)/2;for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){const a=ox+(i+.5)*cw,b=oy+(j+.5)*s;if(at(a,b))o.push([a-w/2,h/2-b]);}return o;};
 let lo=.2,hi=Math.max(w,h)/8;for(let i=0;i<40;i++){const m=(lo+hi)/2;if(get(m).length>=n)lo=m;else hi=m;}const c=get(lo),r=X.rng(seed);while(c.length>n)c.splice(Math.floor(r()*c.length),1);return{c,s:lo};};
const swarm=async(A1,A2,s1,s2,seed)=>{const r=X.rng(seed);
 const g=new T.InstancedBufferGeometry();g.setAttribute('position',new T.BufferAttribute(new Float32Array([-.5,-.5,0,.5,-.5,0,.5,.5,0,-.5,.5,0]),3));g.setAttribute('uv',new T.BufferAttribute(new Float32Array([0,0,1,0,1,1,0,1]),2));g.setIndex([0,1,2,0,2,3]);
const a0=new Float32Array(N*3),a1=new Float32Array(N*2),a2=new Float32Array(N*2),ar=new Float32Array(N*4);
 for(let i=0;i<N;i++){const z=r()*2-1,an=r()*6.2832,q=Math.sqrt(1-z*z),d=lerp(16,95,Math.pow(r(),.75));a0.set([q*Math.cos(an)*d*1.25,q*Math.sin(an)*d*.8,z*d*.9+6],i*3);a1.set(A1[i],i*2);a2.set(A2[i],i*2);ar.set([r(),r(),r(),Math.floor(r()*256)],i*4);}
 g.setAttribute('a0',new T.InstancedBufferAttribute(a0,3));g.setAttribute('a1',new T.InstancedBufferAttribute(a1,2));g.setAttribute('a2',new T.InstancedBufferAttribute(a2,2));g.setAttribute('ar',new T.InstancedBufferAttribute(ar,4));g.instanceCount=N;
 const atlas=await X.img('img/atlas.jpg',{an:4});
 const m=new T.ShaderMaterial({side:T.DoubleSide,uniforms:{map:{value:atlas},ex:{value:0},k1:{value:0},k2:{value:0},t:{value:0},s1:{value:s1},s2:{value:s2},gain:{value:1},red:{value:0},wh:{value:0},press:{value:0},camZ:{value:60}},
  vertexShader:`attribute vec3 a0;attribute vec2 a1,a2;attribute vec4 ar;uniform float ex,k1,k2,t,s1,s2,press;varying vec2 v;varying float sh,dp;varying vec3 rr;
  mat3 rot(vec3 a,float g){a=normalize(a);float s=sin(g),c=cos(g),o=1.-c;return mat3(o*a.x*a.x+c,o*a.x*a.y-a.z*s,o*a.z*a.x+a.y*s,o*a.x*a.y+a.z*s,o*a.y*a.y+c,o*a.y*a.z-a.x*s,o*a.z*a.x-a.y*s,o*a.y*a.z+a.x*s,o*a.z*a.z+c);}
  float e(float x){x=clamp(x,0.,1.);return x<.5?4.*x*x*x:1.-pow(-2.*x+2.,3.)/2.;}
  void main(){float u1=e(k1*1.55-ar.x*.55),u2=e(k2*1.45-ar.y*.45);
   vec3 p0=a0*ex;float an=t*(.35+.5*ar.z)*(1.-u1);p0.xy=mat2(cos(an),-sin(an),sin(an),cos(an))*p0.xy;p0+=vec3(sin(t*1.7+ar.x*20.),cos(t*1.3+ar.y*20.),sin(t*1.1+ar.z*20.))*1.2;
   vec3 p1=vec3(a1,0.),p2=vec3(a2,0.);vec3 p=mix(p0,p1,u1);p.z+=sin(3.14159*u1)*10.*(ar.y-.3);
   float w=(1.-u2)*3.0*sin(3.14159*u2);vec3 q=mix(p,p2,u2);float sw=sin(3.14159*u2)*(.55+.5*ar.z);q.xy=mat2(cos(sw),-sin(sw),sin(sw),cos(sw))*q.xy*(1.+.35*sin(3.14159*u2));q.z+=sin(3.14159*u2)*(8.+26.*ar.x);q.z-=press*(2.2-length(a2)*.05)*u2;
   float tum=(1.-u1)*(3.+t*3.)*(ar.z-.5)*4.+sin(3.14159*u2)*(ar.x-.5)*9.;mat3 M=rot(vec3(ar.x-.5,ar.y-.5,ar.z-.4),tum);
   float s=mix(mix(1.05,s1*.93,u1),s2*.93,u2)*(1.+sin(3.14159*u2)*.5);vec3 l=M*(position*vec3(4./3.,1.,1.)*s);sh=.45+.55*abs((M*vec3(0.,0.,1.)).z);
   float c=mod(ar.w,16.),rw=floor(ar.w/16.);v=(vec2(c,15.-rw)+.04+uv*.92)/16.;rr=vec3(u1,u2,ar.x);vec4 mv=modelViewMatrix*vec4(q+l,1.);dp=-mv.z;gl_Position=projectionMatrix*mv;}`,
  fragmentShader:`precision highp float;varying vec2 v;varying float sh,dp;varying vec3 rr;uniform sampler2D map;uniform float gain,red,wh;void main(){vec3 c=texture2D(map,v).rgb;float l=dot(c,vec3(.25,.65,.1));c=mix(c,vec3(l),.25)*1.25;c=pow(c,vec3(1.12))*gain*sh;
   vec3 rd=vec3(1.,.018,.035)*(.10+l*2.1);c=mix(c,rd,red);c=mix(c,vec3(1.),wh*(.55+.45*rr.z));c*=smoothstep(.6,5.,dp);c*=mix(exp(-max(0.,dp-46.)*.018),1.,rr.x);gl_FragColor=vec4(c,1.);}`});
 const me=new T.Mesh(g,m);me.frustumCulled=false;
 return me;};X.S.swarm=swarm;X.S.fill=fill;
if(want('D')){
 await X.needFont(700,X.FONT.num,'0123456789,');const str=N.toLocaleString('en-US');
 const num=fill(x=>{x.font='700 47px Teko';x.textAlign='center';x.textBaseline='alphabetic';const m=x.measureText(str);x.save();x.translate(50,16+m.actualBoundingBoxAscent*.5*1.06);x.scale(1,1.12);x.fillText(str,0,0);x.restore();},100,34,N,3);
 const play=fill(x=>{const r=3.2;x.beginPath();const p=[[8,4],[8,46],[46,25]];x.moveTo((p[2][0]+p[0][0])/2,(p[2][1]+p[0][1])/2);for(let i=0;i<3;i++){const a=p[i],b=p[(i+1)%3];x.arcTo(a[0],a[1],b[0],b[1],r);}x.closePath();x.fill();},50,50,N,5);
 console.log('tiles',num.c.length,play.c.length,'size',num.s.toFixed(3),play.s.toFixed(3));
 const r=X.rng(11);const by=(a)=>a.map(p=>[p,Math.atan2(p[1],p[0])+r()*.25+Math.hypot(...p)*.004]).sort((a,b)=>a[1]-b[1]).map(q=>q[0]);const A1=by(num.c),A2=by(play.c);
 const me=await swarm(A1,A2,num.s,play.s,12),m=me.material;const sc=new T.Scene();sc.add(me);const cam=new T.PerspectiveCamera(50,VW/VH,.2,600);
 const o=X.ortho();const c1=X.label(await X.text('本の映像。',{font:X.FONT.min,weight:900,size:120,ls:.02})),c2=X.label(await X.text('1 TILE = 1 VIDEO',{font:X.FONT.num,weight:600,size:42,ls:.24}));o.add(c1,c2);
 const pg=X.glow([1,.05,.07],{p:2.4});const og=X.ortho();og.add(pg);
 X.addShot({name:'D',t0:9.0,t1:12.0,sub:lt=>lt<.5||lt>2.75?2.6:1.3,shut:1.1,draw(t,lt){
  const u=m.uniforms;u.ex.value=E.outExpo(lin(0,.95,lt))*1.0+.0+lt*.03;u.k1.value=lin(.42,1.22,lt);u.k2.value=lin(1.98,2.56,lt);u.t.value=lt;
  const hit=Math.exp(-Math.max(0,lt-1.125)*7)*(lt>=1.125?1:0),hp=lt>=2.625?Math.exp(-(lt-2.625)*6):0;
  u.gain.value=lerp(1.4,1.75,ss(.8,1.2,lt))*(1+.7*hit)*(1-.1*ss(2.0,2.4,lt));u.wh.value=.07*ss(.9,1.2,lt)*(1-ss(1.9,2.3,lt))+.30*hit;u.red.value=ss(2.52,2.64,lt);u.press.value=lt>=2.625?Math.sin(lin(2.625,2.86,lt)*Math.PI)*1.6:0;
  const z=lerp(78,66,E.outCubic(lin(0,1.9,lt)))-lerp(0,10,ss(1.9,2.6,lt))-lerp(0,46,E.inCubic(lin(2.72,3.0,lt)));const a=lerp(-.30,.05,E.outCubic(lin(0,1.9,lt)))+.14*Math.sin(ss(1.9,2.7,lt)*Math.PI);
  cam.position.set(Math.sin(a)*z,lerp(9,0,E.outCubic(lin(0,1.4,lt))),Math.cos(a)*z);const sh=X.shake(t);cam.lookAt(sh.x*.012,sh.y*.012+lerp(-2.4,0,ss(1.9,2.5,lt)),0);cam.rotation.z+=lerp(.10,0,E.outCubic(lin(0,1.5,lt)))+sh.r;cam.fov=50;
  pg.scale.set(2300,1700,1);pg.material.uniforms.op.value=.05+.16*ss(2.45,2.63,lt)+.4*hp;X.draw(og,og.cam);X.draw(sc,cam);
  const a1=E.outExpo(lin(1.02,1.5,lt))*(1-ss(1.93,2.06,lt));X.put(c1,0,-330-26*(1-a1),1);X.put(c2,0,-428,1);c1.material.uniforms.op.value=a1;c2.material.uniforms.op.value=a1*.75;c2.material.uniforms.c1.value.setRGB(1,.16,.18);X.applyShake(o.cam,t,.6);X.draw(o,o.cam);},
  post:(t,lt)=>({bloom:.34,hal:.05,vig:.42,grain:.05,ca:.003+.012*Math.exp(-lt*6)+(lt>1.125?.006*Math.exp(-(lt-1.125)*8):0),exposure:1+2.0*Math.exp(-lt*9),flash:.95*Math.exp(-lt*16),zb:.10*Math.exp(-lt*6)+.16*E.inCubic(lin(2.72,3.0,lt)),con:1.08})});
}
if(want('E')){
 const NM=D.players.slice();const r=X.rng(5);for(let i=NM.length-1;i>0;i--){const j=Math.floor(r()*(i+1));[NM[i],NM[j]]=[NM[j],NM[i]];}
 const CW=8192,CH=4608;await X.needFont(900,X.FONT.sans,NM.join(''));const tot=NM.reduce((a,n)=>a+[...n].length+.42,0);
 const cv=document.createElement('canvas');cv.width=CW;cv.height=CH;const x=cv.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,CW,CH);x.fillStyle='#fff';x.textBaseline='middle';
 // 全員がちょうど収まる大きさを探す
 const lay=(fs,draw)=>{let row=0,cx=0,lh=fs*1.06,rows=[[]];for(const n of NM){const w=[...n].length*fs+fs*.42;if(cx+w>CW+fs*.42){rows.push([]);cx=0;row++;}rows[row].push([n,w]);cx+=w;}if(draw){rows.forEach((rw,j)=>{const s=rw.reduce((a,b)=>a+b[1],0)-fs*.42,ex=rw.length>1&&j<rows.length-1?(CW-s)/(rw.length-1):0;let q=0;const y=(j+.5)*CH/rows.length;for(const [n,w] of rw){x.fillText(n,q,y);q+=w+ex;}});}return rows.length*lh;};
 let lo=30,hi=140;for(let i=0;i<30;i++){const m=(lo+hi)/2;if(lay(m)<=CH)lo=m;else hi=m;}x.font=`900 ${lo}px "Noto Sans JP"`;lay(lo,true);console.log('names',NM.length,'fs',lo.toFixed(1));
 const nt=X.ctex(cv,{an:8});const ph=await X.img('img/cut/6.png');
 const box=D.box['6'];
 const mt=new T.ShaderMaterial({uniforms:{nt:{value:nt},ph:{value:ph},view:{value:new T.Vector4(.5,.5,1,0)},asp:{value:VW/VH},pr:{value:new T.Vector4(.5,.42,1,1)},on:{value:1},t:{value:0},sweep:{value:-1},solid:{value:0},gain:{value:1}},depthTest:false,depthWrite:false,vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`precision highp float;varying vec2 v;uniform sampler2D nt,ph;uniform vec4 view,pr;uniform float asp,on,t,sweep,solid,gain;
  float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
  void main(){float c0=cos(view.w),s0=sin(view.w);vec2 d=(v-.5)*vec2(asp,1.);d=mat2(c0,-s0,s0,c0)*d;vec2 u=view.xy+d/vec2(asp,1.)*view.z;
   if(u.x<0.||u.x>1.||u.y<0.||u.y>1.){gl_FragColor=vec4(0.,0.,0.,1.);return;}
   float m=texture2D(nt,u).r;vec2 q=(u-pr.xy)/pr.zw+.5;vec4 c=vec4(0.);if(q.x>0.&&q.x<1.&&q.y>0.&&q.y<1.)c=texture2D(ph,q);
   float l=dot(c.rgb,vec3(.3,.6,.1));vec3 body=pow(max(c.rgb,0.),vec3(.82))*2.3+vec3(.05);
   float near=smoothstep(.55,.16,view.z);                                   // 近いときは白い名前として読める
   vec3 bg=vec3(.052,.054,.062)+near*vec3(.16);vec3 col=mix(bg,mix(body,vec3(1.0,.98,.95)*(.35+l*1.4),near*.55),c.a);
   float sw=exp(-pow((u.x-sweep)/.055,2.));col*=1.+sw*2.6;vec3 o=col*m*gain;o+=c.rgb*c.a*(.10+.25*solid);
   gl_FragColor=vec4(o*on,1.);}`});
 // 写真の置き方(1600×1201 の中の切り抜き位置を、画面の比率に合わせる)
 const [x0,y0,x1,y1,pw,phh]=box;const sc0=1.0;const wN=(x1-x0)/pw*1.02*sc0,hN=wN*(VW/VH)*(y1-y0)/(x1-x0);mt.uniforms.pr.value.set(.5+((x0+x1)/2/pw-.5)*1.02,1-.075-hN/2,wN,hN);
 const o=X.ortho(),pl=new T.Mesh(new T.PlaneGeometry(1,1),mt);pl.scale.set(VW*1.06,VH*1.06,1);pl.frustumCulled=false;o.add(pl);
 const dg=await X.Digits.make({size:400,ro:5,mat:{}}),l1=X.label(await X.text('人の選手。',{font:X.FONT.min,weight:900,size:118,ls:.02})),l2=X.label(await X.text('NAMES MAKE THIS PICTURE',{font:X.FONT.num,weight:600,size:36,ls:.2})),shd=X.glow([0,0,0]);
 const o2=X.ortho();const dk=X.solid([0,0,0]);o2.add(dk,dg.grp,l1,l2);dk.renderOrder=1;l1.renderOrder=l2.renderOrder=5;
 X.addShot({name:'E',t0:12.0,t1:15.0,sub:1,shut:1,draw(t,lt){
  const k=E.inOutCubic(lin(.34,1.5,lt)),z=Math.exp(lerp(Math.log(.075),Math.log(1.0),k))*(1-.03*lin(1.5,3,lt))*(1+.02*Math.exp(-lt*6));
  const cx=lerp(.545,.5,E.inOutCubic(lin(.3,1.35,lt)))+lt*.004*(1-k),cy=lerp(.56,.5,E.inOutCubic(lin(.3,1.35,lt)));const u=mt.uniforms;u.view.value.set(cx,cy,z,lerp(-.10,0,k));
  const hit=lt>=1.5?Math.exp(-(lt-1.5)*6):0;u.gain.value=1.0+.9*hit+.5*Math.exp(-lt*10);u.solid.value=.25*ss(.8,1.5,lt)+.8*hit;u.sweep.value=lt>1.5?lerp(-.2,1.3,lin(1.55,2.5,lt)):-1;
  const off=lin(2.72,2.98,lt);u.on.value=1-off*off;X.applyShake(o.cam,t,1);X.draw(o,o.cam);
  const s=D.n.players.toLocaleString('en-US');const a=E.outExpo(lin(1.5,1.9,lt)),b=E.outExpo(lin(1.6,2.05,lt)),fo=1-ss(2.72,2.9,lt);dg.set(s);dg.grp.scale.setScalar(.92);dg.grp.position.set(-536-60*(1-a),-326,0);dg.ms.forEach(m=>{m.material.uniforms.op.value=a*fo;m.renderOrder=5;});
  X.put(l1,602+60*(1-b),-306,1);l1.material.uniforms.op.value=b*fo;X.put(l2,602,-405,1);l2.material.uniforms.op.value=b*fo*.75;l2.material.uniforms.c1.value.setRGB(1,.16,.18);dk.visible=false;X.applyShake(o2.cam,t,.7);X.draw(o2,o2.cam);},
  post:(t,lt)=>({bloom:.24,hal:.04,vig:.38,grain:.05,ca:.002+.008*Math.exp(-lt*8)+(lt>1.5?.006*Math.exp(-(lt-1.5)*7):0),exposure:1+1.4*Math.exp(-lt*12),con:1.1})});
}
}
