// 6.0–9.0秒:歴代王者の回廊(1934→2026)。壁の名前は、サイトの「歴代優勝者」に載っている全員
export default async function(X,D,want){
if(!want('C'))return;
const {T,B,VW,VH,E,lin,ss,lerp,clamp,noise,hash}=X;
const SL=7,HX=4.4,FY=-2.3,WH=7.4,Y0=1934,Y1=2025;
const all=Object.values(D.champs).flat().map(a=>a[2]).join('');await X.needFont(900,X.FONT.min,all);await X.needFont(700,X.FONT.num,'0123456789');await X.needFont(700,X.FONT.sans,'級バンタムフェザライトウエルミドヘビk');
const sc=new T.Scene(),cam=new T.PerspectiveCamera(66,VW/VH,.08,900);
const U={cz:{value:0},pw:{value:1},pulse:{value:new T.Vector3(-99,-99,-99)},amb:{value:.05},head:{value:.9},fogc:{value:new T.Color(0,0,0)},gk:{value:1}};
const wallMat=(map,refl)=>new T.ShaderMaterial({side:T.DoubleSide,transparent:false,uniforms:{map:{value:map},refl:{value:refl?1:0},...U},
 vertexShader:'varying vec2 v;varying vec3 w;void main(){v=uv;vec4 p=modelMatrix*vec4(position,1.);w=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}',
 fragmentShader:`precision highp float;varying vec2 v;varying vec3 w;uniform sampler2D map;uniform float refl,cz,pw,amb,head,gk;uniform vec3 pulse,fogc;
 float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
 void main(){float d=max(0.,cz-w.z);float a=texture2D(map,v).r;
 float gz=mod(-w.z-3.5+17.5,35.)-17.5;float g=mix(.30,exp(-abs(gz)/3.2),gk);                       // 5年ごとの光の門
 vec3 q=(d-pulse)/vec3(5.,5.,5.);float pl=exp(-q.x*q.x)+exp(-q.y*q.y)+exp(-q.z*q.z);      // 拍ごとに奥へ走る光
 float hl=head*exp(-d/11.);float L=(g*1.5+pl*1.6+hl)*pw+amb*pw;
 float st=n(w.zy*vec2(1.3,1.3))*.55+n(w.zy*vec2(9.,9.))*.3+n(w.zy*vec2(46.,46.))*.35;
 vec3 stone=vec3(.030,.031,.036)*st*(.25+L*1.25);
 float yr=step(.845,v.y);vec3 ink=mix(vec3(1.,.985,.95),vec3(1.,.055,.06)*1.5,yr);
 // 彫りの陰影(少しだけずらした影)
 float a2=texture2D(map,v+vec2(.0022,-.0022)).r;vec3 c=stone*(1.-.75*a2)+ink*a*(.05+L*1.05)*pw;
 c*=exp(-d*.016);if(refl>.5){float k=n(vec2(w.z*.9,w.x*2.))*.35+.65;c*=.20*k*exp(-(-w.y-2.3)*.42);}
 gl_FragColor=vec4(c+fogc*(1.-exp(-d*.012)),1.);}`});
const pg=new T.PlaneGeometry(1,1);const secs=[];
for(let y=Y0;y<=Y1;y++){const L=D.champs[y]||[],half=Math.ceil(L.length/2);
 for(const side of [0,1]){const list=side?L.slice(half):L.slice(0,half);const ph=y<Y0+12?1536:y<1960?1024:768,pw=Math.round(ph*SL/WH),cv=document.createElement('canvas');cv.width=pw;cv.height=ph;const x=cv.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,pw,ph);x.fillStyle='#fff';
  if(L.length){x.textAlign='left';x.textBaseline='middle';x.font=`700 ${ph*.17}px Teko`;x.fillText(String(y),pw*.05,ph*.085);}
  const n=list.length;if(n){const rows=n>9?2:1,cols=Math.ceil(n/rows),top=ph*.19,H2=(ph*.96-top)/rows,cw=pw*.94/Math.max(cols,3);const maxL=Math.max(...list.map(a=>[...a[2].replace(/[ 　]/g,'')].length));const fs=Math.min(cw*.80,H2*.84/Math.max(5.4,Math.min(maxL,7)));
   x.textAlign='center';list.forEach((a,i)=>{const r=Math.floor(i/cols),c=i%cols;const cx=pw-(pw*.03+cw*(c+.5)),y0=top+H2*r;x.font=`700 ${fs*.26}px "Noto Sans JP"`;x.globalAlpha=.75;x.fillText(a[1].slice(0,7),cx,y0+fs*.12);x.globalAlpha=1;
    const nm=[...a[2].replace(/[ 　]/g,'')],f2=nm.length>7?fs*7/nm.length:fs;x.font=`900 ${f2}px "Noto Serif JP"`;nm.forEach((ch,j)=>{x.save();x.translate(cx,y0+fs*.86+f2*1.04*j);if(ch==='ー')x.rotate(Math.PI/2);x.fillText(ch,0,0);x.restore();});});}
  const tex=X.ctex(cv,{an:8});
  for(const refl of [0,1]){const m=new T.Mesh(pg,wallMat(tex,refl));m.frustumCulled=false;const z=-(y-Y0+.5)*SL;m.position.set(side?HX:-HX,refl?2*FY-(FY+WH/2):FY+WH/2,z);m.scale.set(SL,refl?-WH:WH,1);m.rotation.y=side?-Math.PI/2:Math.PI/2;m.userData={z,y};m.renderOrder=refl;secs.push(m);sc.add(m);}
 }}
// 光の門と、床の赤い線
const em=(c,k)=>new T.MeshBasicMaterial({color:new T.Color(c[0]*k,c[1]*k,c[2]*k),side:T.DoubleSide});
const gates=[];const gW=em([1,1,1],5.5),gR=em([1,.04,.06],7);
for(let y=Y0;y<=2030;y+=5){const g=new T.Group(),z=-(y-Y0+.5)*SL;const dec=(y%10===4)?0:1;const M=dec?gW:gW;const bar=(w,h,d,px,py)=>{const m=new T.Mesh(new T.BoxGeometry(w,h,d),M);m.position.set(px,py,0);m.frustumCulled=false;g.add(m);};
 bar(.07,WH,.16,-HX+.05,FY+WH/2);bar(.07,WH,.16,HX-.05,FY+WH/2);bar(HX*2,.07,.16,0,FY+WH-.05);bar(.07,WH*.6,.16,-HX+.05,FY-WH*.3);bar(.07,WH*.6,.16,HX-.05,FY-WH*.3);g.position.z=z;g.userData={z,y};gates.push(g);sc.add(g);}
const line=new T.Mesh(pg,gR);line.rotation.x=-Math.PI/2;line.scale.set(.05,SL*100,1);line.position.set(0,FY+.005,-SL*48);line.frustumCulled=false;sc.add(line);
const fl=new T.Mesh(pg,new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{...U},vertexShader:'varying vec3 w;void main(){vec4 p=modelMatrix*vec4(position,1.);w=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}',fragmentShader:'varying vec3 w;uniform float cz,pw,gk;void main(){float d=max(0.,cz-w.z);float gz=mod(-w.z-3.5+17.5,35.)-17.5;float g=mix(.08,exp(-abs(gz)/1.4),gk);vec3 c=vec3(1.,.98,.95)*g*.05*pw+vec3(1.,.04,.05)*.05*exp(-abs(w.x)/.35)*pw;gl_FragColor=vec4(c*exp(-d*.02),.35);}'}));fl.rotation.x=-Math.PI/2;fl.scale.set(HX*2,SL*100,1);fl.position.set(0,FY,-SL*48);fl.frustumCulled=false;fl.renderOrder=5;sc.add(fl);
// 光のすじ(速さ)
const NS=420,sg=new T.InstancedBufferGeometry();sg.setAttribute('position',new T.BufferAttribute(new Float32Array([-.5,0,0,.5,0,0,.5,0,1,-.5,0,1]),3));sg.setIndex([0,1,2,0,2,3]);const sa=new Float32Array(NS*4);for(let i=0;i<NS;i++){const s=hash(i)>.5?1:-1;const an=hash(i+31)*6.283;sa.set([Math.cos(an)*lerp(2.2,4.2,hash(i+7)),lerp(FY+.2,FY+WH-.3,hash(i+77)),hash(i+177)*SL*100,hash(i+277)],i*4);}sg.setAttribute('a',new T.InstancedBufferAttribute(sa,4));sg.instanceCount=NS;
const sm=new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,side:T.DoubleSide,uniforms:{len:{value:1},op:{value:0},...U},vertexShader:'attribute vec4 a;uniform float len;varying float k,q;void main(){vec3 p=vec3(a.xy,-a.z);p.x+=position.x*.012;p.z+=position.z*len;q=a.w;k=position.z;gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}',fragmentShader:'varying float k,q;uniform float op;void main(){gl_FragColor=vec4(mix(vec3(1.),vec3(1.,.1,.1),step(.72,q))*op*sin(k*3.1416)*.9,1.);}'});
const streak=new T.Mesh(sg,sm);streak.frustumCulled=false;streak.renderOrder=6;sc.add(streak);
const yearAt=X.pchip([6.0,6.16,6.45,6.75,7.125,7.5,8.0,8.45,8.80,8.86,9.0],[1932.2,1933.62,1934.35,1942.6,1945.75,1954,1971,1995,2024.5,2026.02,2026.9]);
// 上に重ねる年の数字
const o=X.ortho(),dg=await X.Digits.make({size:470,ro:5,mat:{}});const colon=X.label(await X.text(':',{font:X.FONT.num,weight:700,size:430}));o.add(dg.grp,colon);colon.renderOrder=5;
const cap=X.label(await X.text('天皇杯 歴代王者  のべ1,649人',{font:X.FONT.sans,weight:900,size:46,ls:.10})),cap2=X.label(await X.text('EVERY CHAMPION SINCE 1934',{font:X.FONT.num,weight:600,size:40,ls:.22}));cap.renderOrder=cap2.renderOrder=6;o.add(cap,cap2);
const end=X.glow([1,.98,.95],{p:3.4});end.renderOrder=1;o.add(end);const dark=X.solid([0,0,0]);
const beats=[6,6.375,7.125,7.5,7.875,8.25,8.625].map(x=>x);
X.addShot({name:'C',t0:6.0,t1:9.0,sub:1.6,shut:t=>t<6.5?.75:t<7.3?1.0:1.75,draw(t,lt,u){
 const y=yearAt(t),z=-(y-Y0)*SL+4.2;const black=t>=6.75&&t<7.125;const p=black?0:1;
 U.cz.value=z;U.pw.value=black?.0:lerp(1,1.35,ss(7.2,8.6,t))*(1+.5*Math.exp(-Math.max(0,t-7.125)*4)*(t>=7.125?1:0)+1.1*Math.exp(-lt*9));U.amb.value=.055;
 const pd=beats.map(b=>t<b||b>7.6?-99:(t-b)*lerp(150,420,u)+4).filter(d=>d>-50&&d<260).slice(-3);while(pd.length<3)pd.push(-99);U.pulse.value.set(...pd);
 const v=(yearAt(t+.01)-yearAt(t-.01))/.02*SL;cam.position.set(noise(t*3.1,4)*.10*(1+u),.35+noise(t*2.7,5)*.08,z);cam.fov=lerp(64,104,ss(7.1,8.95,t));const sh=X.shake(t);cam.rotation.set(sh.y*.0006,-sh.x*.0006,lerp(-.02,.05,u)+.10*Math.sin(ss(7.4,9,t)*2.4)+sh.r);
 for(const m of secs){const d=z-m.userData.z;m.visible=d>-SL&&d<SL*30;}for(const g of gates){const d=z-g.userData.z;g.visible=!black&&d>-2&&d<SL*34;}
 const gk=1-ss(6.90,7.22,t);U.gk.value=gk;gW.color.setScalar(p*lerp(.42,lerp(5.5,3.0,u),gk));gR.color.setRGB(7*(black?.03:1),.25*(black?.03:1),.4*(black?.03:1));
 sm.uniforms.len.value=clamp(v*.030,.4,14);sm.uniforms.op.value=black?0:ss(60,260,v)*.55;
 X.draw(sc,cam);
 const yf=yearAt(X.CUR.tf),yi=clamp(Math.floor(yf+.0),1934,2026);const s=String(yi);
 const k=E.inOutCubic(lin(6.02,6.30,t));const cw=dg.cell,gap=lerp(dg.adv[':']*.5,0,k),pop=1+.16*Math.exp(-lt*10)+.05*ss(7.2,9,t)+.05*Math.exp(-((t-7.125)<0?9:(t-7.125))*12);
 const kb=ss(8.52,8.74,t),ink=[1-.995*kb,1-.995*kb,1-.99*kb];dg.set(s);dg.ms.forEach((m,i)=>{m.position.x=([-1.5,-.5,.5,1.5][i]*cw+(i<2?-gap:gap));m.renderOrder=5;m.material.uniforms.c1.value.setRGB(...(black?[.20,.20,.22]:ink));m.material.uniforms.op.value=1;});dg.grp.scale.setScalar(pop*lerp(.915,1,k));dg.grp.position.set(0,lerp(96,34,k),0);
 colon.visible=k<1;X.put(colon,0,lerp(96,-300,k*k),1);colon.material.uniforms.c1.value.setRGB(1,.035,.05);colon.material.uniforms.op.value=1-k;
 const ca=E.outCubic(lin(6.25,6.55,t))*(1-ss(7.78,7.98,t))*(black?.25:1);X.put(cap,0,-318);X.put(cap2,0,-388);cap.material.uniforms.op.value=ca;cap2.material.uniforms.op.value=ca*.8;cap2.material.uniforms.c1.value.setRGB(.75,.75,.78);
 const e=lin(8.2,8.84,t);end.visible=e>0;end.scale.setScalar(lerp(500,9000,E.inCubic(e)));end.position.set(0,34,0);end.material.uniforms.op.value=.5*e+1.9*e*e*e*e;
 X.applyShake(o.cam,t,.7);X.draw(o,o.cam);},
 post:(t,lt,u)=>({bloom:.26*(1-.85*ss(8.55,8.8,t)),hal:.05*(1-ss(8.5,8.8,t)),vig:.5,grain:.055,ca:.002+.010*Math.exp(-lt*8)+.007*ss(7.6,9,t),lb:.13*(1-E.outExpo(lin(6.0,6.22,t))),exposure:1+1.0*Math.exp(-lt*12),zb:.10*ss(7.6,8.4,t)*(1-ss(8.6,8.78,t)),dist:.10*ss(7.4,9,t),con:1.08})});
}
