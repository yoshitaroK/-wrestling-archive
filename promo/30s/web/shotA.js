// 0.0–6.0秒:試合は、6分で終わる。/ 記録は、終わらない。
export default async function(X,D,want){
const {T,B,VW,VH,E,lin,ss,lerp,clamp,noise,hash}=X;
const clock=t=>{// 0→4.5秒で 6:00→0:00。はじめは本物の速さ、すぐに加速、最後にまた本物の速さへ
 let s;if(t<.45)s=360-Math.max(0,t-.36)*.5;else{const k=clamp((t-.45)/4.05),e=E.inOutCubic(k);s=359.9*(1-(.30*k*k+.70*e));}
 s=Math.max(0,s);const m=Math.floor(s/60),q=Math.floor(s%60);return m+':'+String(q).padStart(2,'0');};

if(want('A1')){
 const bg=await X.img('img/p76.jpg'),cut=await X.img('img/cut76.png');
 const o=X.ortho(),pb=X.photo(bg,{sat:1.0,con:1.12,gain:1.25,mid:.05}),pc=X.photo(cut,{sat:1.0,con:1.12,gain:1.35,mid:.05});
 const dg=await X.Digits.make({size:640,ro:2,mat:{c:[.86,.97,1.0]}});
 const v1=await X.vtext(['試合は、','6分で終わる。'],{size:92,gap:1.38,drop:[0,1.15]});
 const tA=X.label(v1),hz=X.glow([.25,.55,.62],{p:1.6});
 pb.renderOrder=0;hz.renderOrder=1;pc.renderOrder=4;tA.renderOrder=8;
 o.add(pb,hz,dg.grp,pc,tA);
 // 光の中のほこり
 const N=140,g=new T.BufferGeometry(),P=new Float32Array(N*3),S=new Float32Array(N);for(let i=0;i<N;i++){P[i*3]=(hash(i)-.5)*VW*1.1;P[i*3+1]=(hash(i+500)-.5)*VH*1.1;S[i]=1.5+hash(i+900)*5;}
 g.setAttribute('position',new T.BufferAttribute(P,3));g.setAttribute('s',new T.BufferAttribute(S,1));
 const dm=new T.ShaderMaterial({transparent:true,depthTest:false,blending:T.AdditiveBlending,uniforms:{t:{value:0},px:{value:X.PX}},vertexShader:'attribute float s;uniform float t,px;varying float a;void main(){vec3 p=position;p.x+=sin(t*.5+s*7.)*26.+t*18.*fract(s*3.7);p.y+=t*(14.+20.*fract(s*9.1))+sin(t+s)*10.;a=(.25+.75*fract(s*5.3))*smoothstep(700.,-500.,p.x);gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);gl_PointSize=s*px;}',fragmentShader:'varying float a;void main(){float r=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(vec3(.7,.95,1.)*a*.5*pow(max(0.,1.-r),1.5),1.);}'});
 const dust=new T.Points(g,dm);dust.renderOrder=6;dust.frustumCulled=false;o.add(dust);
 X.addShot({name:'A1',t0:0,t1:1.5,draw(t,lt,u){
  const z=1.02+.07*u+.05*Math.exp(-lt*9);const px=150-24*u,py=-lerp(70,96,u);X.cover(pb,z*1.10,px*.72,py);X.cover(pc,z*1.10,px*.72-7*u,py);
  dg.set(clock(X.CUR.tf),{track:-6});dg.grp.position.set(-366-10*u,34,0);const k=1.0+.025*u;dg.grp.scale.set(k,k*1.30,1);
  dg.ms.forEach(m=>{m.material.uniforms.op.value=.93;m.renderOrder=2;});
  X.put(hz,0,0);hz.scale.set(1900,1300,1);hz.position.set(-420,120,0);hz.material.uniforms.op.value=.10;
  X.put(tA,712,-22+8*u,1);const w=tA.material.uniforms;w.wipe.value.set(0,E.outCubic(lin(.16,.95,lt)),1,0);w.soft.value=.10;w.op.value=lt<.17?0:1;
  dm.uniforms.t.value=t;X.applyShake(o.cam,t,.6);X.draw(o,o.cam);},
  post:(t,lt)=>({bloom:.28,vig:.45,grain:.06,exposure:1+.5*Math.exp(-lt*14),ca:.0015+.008*Math.exp(-lt*10),lb:.13,sat:1.1,con:1.12,hal:.0})});
}
if(want('A2')){
 // 1拍ごとに切り抜きのレスラー。うしろで巨大な時計が走る
 const C=[['35',1.22,30,-150,[.004,.004,.006],[.95,.95,.95]],['148',1.28,20,-140,[.62,.012,.03],[.015,.0,.004]],['34',1.02,40,10,[.004,.004,.006],[.95,.95,.95]],['29',1.16,-20,-30,[.86,.86,.86],[.02,.02,.025]]];
 const o=X.ortho(),bg=X.solid([0,0,0]);bg.scale.set(VW*1.3,VH*1.3,1);const dg=await X.Digits.make({size:1330,ro:1,mat:{}});
 const cs=[];for(const c of C){const tx=await X.img(`img/cut/${c[0]}.png`);const m=X.photo(tx,{sat:.06,keepRed:1.15,con:1.35,gain:1.35,mid:.2});const sh=X.photo(tx,{fill:[0,0,0],fillK:1});cs.push([m,sh,c]);m.visible=sh.visible=false;sh.renderOrder=2;m.renderOrder=3;o.add(sh,m);}
 const v1=await X.vtext(['試合は、','6分で終わる。'],{size:92,gap:1.38,drop:[0,1.15]}),tA=X.label(v1);tA.renderOrder=9;o.add(bg,dg.grp,tA);bg.renderOrder=0;
 X.addShot({name:'A2',t0:1.5,t1:3.0,cuts:[1.875,2.25,2.625],draw(t,lt){const i=clamp(Math.floor(lt/B),0,3),bt=lt-i*B,[,,c]=cs[i];
  cs.forEach(([m,sh],j)=>{m.visible=sh.visible=j===i;});const [m,sh]=cs[i];
  bg.material.color.setRGB(...c[4]);dg.set(clock(X.CUR.tf),{track:-10});dg.grp.scale.set(1.02+.05*bt/B,(1.02+.05*bt/B)*1.2,1);dg.grp.position.set(0,0,0);dg.ms.forEach(q=>{q.material.uniforms.c1.value.setRGB(...c[5]);q.renderOrder=1;});
  const kick=1+.16*Math.exp(-bt*17)+.05*bt/B,h=VH*c[1]*kick,dir=i%2?1:-1;m.scale.set(h*m.asp,h,1);m.position.set(c[2]+dir*46*Math.exp(-bt*15)-dir*10*bt/B,c[3],0);m.rotation.z=dir*.02*Math.exp(-bt*12);
  sh.scale.set(h*m.asp*1.012,h*1.012,1);sh.position.set(m.position.x+(i%2?-26:26),c[3]-22,0);sh.rotation.z=m.rotation.z;sh.material.uniforms.op.value=.55;
  X.put(tA,i===3?690:690,2,1);tA.material.uniforms.c1.value.setRGB(...(i===3?[.8,.01,.03]:[1,1,1]));tA.visible=false;
  X.applyShake(o.cam,t,1);X.draw(o,o.cam);},
  post:(t,lt)=>{const bt=lt%B;return{bloom:.10,vig:.3,grain:.07,exposure:1+.45*Math.exp(-bt*26),ca:.003+.016*Math.exp(-bt*16),lb:.13,con:1.12,dist:-.05*Math.exp(-bt*14)};}});
}
if(want('A3')){
 // 数字の形の窓から、投げ技がつぎつぎに見える
 const F=['p72','p104','p92','p171','p130','p165'];const ts=[];for(const f of F)ts.push(await X.img(`img/${f}.jpg`));
 const o=X.ortho(),bg=X.solid([0,0,0]);bg.scale.set(VW*1.3,VH*1.3,1);const dg=await X.Digits.make({size:1330,ro:1,mat:{win:ts[0]}});o.add(bg,dg.grp);
 const o2=X.ortho(),full=ts.map(t=>X.photo(t,{sat:.95,con:1.22,gain:1.0}));full.forEach(m=>{m.visible=false;o2.add(m);});
 X.addShot({name:'A3',t0:3.0,t1:4.125,cuts:[3.1875,3.375,3.5625,3.75,3.9375],draw(t,lt){const h=B/2,i=clamp(Math.floor(lt/h),0,5),bt=lt-i*h,tx=ts[i];
  if(i%2===0){dg.set(clock(X.CUR.tf),{track:-26});const s=1.06+lt*.10;dg.grp.scale.set(s,s*1.46,1);const inv=i===4;bg.material.color.setRGB(...(inv?[.75,.01,.03]:[0,0,0]));
   dg.ms.forEach(m=>{const u=m.material.uniforms;u.win.value=tx;u.winK.value=1;const a=tx.w/tx.h,va=VW/VH,z=.86-bt*.5;u.wt.value.set(a>va?va/a*z:z,a>va?z:a/va*z,0,.03);u.sat.value=1.0;u.con.value=1.18;u.gain.value=1.25;});
   X.applyShake(o.cam,t,1);X.draw(o,o.cam);}
  else{full.forEach((m,j)=>{m.visible=j===i;});X.cover(full[i],1.12+.10*Math.exp(-bt*18)+bt*.35,0,-10,(i%4===1?1:-1)*.03*Math.exp(-bt*10));X.applyShake(o2.cam,t,1);X.draw(o2,o2.cam);}},
  post:(t,lt)=>{const bt=lt%(B/2);return{bloom:.14,vig:.4,grain:.065,exposure:1+.25*Math.exp(-bt*30),ca:.004+.014*Math.exp(-bt*18),lb:.13,con:1.1,zb:.05*Math.exp(-bt*20)};}});
}
if(want('A4')){
 const tx=await X.img('img/p46.jpg'),o=X.ortho(),m=X.photo(tx,{sat:.05,keepRed:1.2,con:1.3,gain:1.5,mid:.12});const dg=await X.Digits.make({size:330,ro:3,mat:{}});o.add(m,dg.grp);
 X.addShot({name:'A4',t0:4.125,t1:4.5,cuts:[4.21875,4.3125,4.40625],draw(t,lt,u){X.cover(m,1.04+.10*Math.exp(-lt*14)+.03*u,0,-150);const n=Math.min(3,Math.floor(lt/(B/4)));dg.set('0:0'+(3-n));dg.grp.position.set(0,262,0);const bt=lt-n*B/4;dg.grp.scale.setScalar(1+.18*Math.exp(-bt*30));dg.ms.forEach(q=>{q.material.uniforms.c1.value.setRGB(1,.03,.05);q.renderOrder=3;});X.applyShake(o.cam,t);X.draw(o,o.cam);},
  post:(t,lt)=>({bloom:.22,vig:.55,grain:.07,exposure:1+1.1*Math.exp(-lt*22),ca:.004+.012*Math.exp(-lt*12),lb:.13,con:1.12})});
}
if(want('B')){
 const o=X.ortho(),dg=await X.Digits.make({size:430,ro:3,mat:{}});
 // 数字の輪(0〜9が縦につながった帯)
 const S=430,res=1;await X.needFont(700,X.FONT.num,'0123456789');const cv=document.createElement('canvas');cv.width=300;cv.height=2048;const x=cv.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,300,2048);x.fillStyle='#fff';x.textAlign='center';const ch=204.8;x.font=`700 ${S*.5}px Teko`;const mm=x.measureText('0');for(let i=0;i<10;i++)x.fillText(String(i),150,ch*(i+.5)+mm.actualBoundingBoxAscent/2);
 const strip=X.ctex(cv,{an:4});strip.wrapT=T.RepeatWrapping;strip.pw=600;strip.ph=409.6;
 const reel=[0,1,2,3].map(()=>{const m=X.label(strip,{});m.material.uniforms.uvt.value.set(1,.1,0,0);m.renderOrder=3;o.add(m);return m;});
 const colon=X.label(await X.text(':',{font:X.FONT.num,weight:700,size:S}));colon.renderOrder=3;o.add(colon,dg.grp);
 const t1=X.label(await X.text('記録は、',{font:X.FONT.min,size:118,ls:.02})),t2=X.label(await X.text('終わらない。',{font:X.FONT.min,size:118,ls:.02}));t1.renderOrder=t2.renderOrder=5;o.add(t1,t2);
 const gl=X.glow([.9,.03,.05],{p:2.6});gl.renderOrder=1;o.add(gl);
 const lock=[14.6,15,15.33,15.66].map(b=>b*B),target=[1,9,3,4];
 X.addShot({name:'B',t0:4.5,t1:6.0,draw(t,lt){
  const buzz=Math.exp(-Math.max(0,lt-.42)*30),bl=lt<.42;const roll=t>=14*B-1e-6;const cy=96;
  const red=[1,.035,.05],wh=[1,1,1];const k=roll?ss(14*B,14.6*B,t):0;const c=red.map((r,i)=>lerp(r,wh[i],k));
  const jx=bl?noise(t*60,1)*7:0,jy=bl?noise(t*60,2)*5:0;
  dg.grp.visible=!roll;if(!roll){dg.set('0:00');dg.grp.position.set(jx,cy+jy,0);const on=bl||((lt-.42)%.375<.22)?1:.16;dg.ms.forEach(m=>{m.material.uniforms.c1.value.setRGB(...red);m.material.uniforms.op.value=bl?1:on;m.renderOrder=3;});}
  const cw=dg.cell||200,xs=[-1.5,-.5,.5,1.5].map((q,i)=>q*cw+(i<2?-1:1)*dg.adv[':']*.5);
  reel.forEach((m,i)=>{m.visible=roll;if(!roll)return;const s=14*B,f=lock[i];let val,tv=target[i];if(t>=f)val=tv+.34*Math.exp(-(t-f)*22)*Math.cos((t-f)*46);else{const d=f-t;val=tv-d*(26+i*4)*(.35+.65*ss(0,.25,t-s));}
   m.material.uniforms.uvt.value.w=.45-(val)/10;m.scale.set(600,409.6,1);m.position.set(xs[i],cy,0);m.material.uniforms.c1.value.setRGB(...c);m.material.uniforms.op.value=i===0?ss(14*B,14.3*B,t):1;});
  colon.visible=roll;X.put(colon,0,cy,1);colon.material.uniforms.c1.value.setRGB(...red);
  const a1=E.outCubic(lin(12.9*B,13.5*B,t)),a2=E.outCubic(lin(13.35*B,14.1*B,t));
  const total=t1.pw+t2.pw+26;X.put(t1,-total/2+t1.pw/2,-250-14*(1-a1));X.put(t2,total/2-t2.pw/2,-250-14*(1-a2));t1.material.uniforms.op.value=a1;t2.material.uniforms.op.value=a2;
  gl.scale.set(1500,900,1);gl.position.set(0,cy,0);gl.material.uniforms.op.value=bl?.20:.05*(1-k)+.10*k*ss(15*B,16*B,t);
  X.applyShake(o.cam,t,.5);X.draw(o,o.cam);},
  post:(t,lt)=>({bloom:.42,hal:.10,vig:.3,grain:.05,ca:.002+.014*Math.exp(-lt*7),lb:.13,exposure:1+.9*Math.exp(-lt*12),con:1.05,flash:0})});
}
}
