// 15.0–16.5秒:静寂。サイトの本物の画面で「▶ 決勝」を押す
export default async function(X,D,want){
if(!want('F'))return;
const {T,B,VW,VH,E,lin,ss,lerp,clamp,noise}=X;
const ui=await X.img('img/ui_winners.png',{an:16});const PW=430,PH=ui.h/4,S0=20;           // 1単位=20px
const sc=new T.Scene(),cam=new T.PerspectiveCamera(38,VW/VH,.05,300);
const rowY=i=>161.6+54.2*i;const RI=4;                                               // 74kg の行
const mt=new T.ShaderMaterial({transparent:true,uniforms:{map:{value:ui},foc:{value:12},k:{value:.4},hl:{value:0},hw:{value:27/PH},hk:{value:1},btn:{value:new T.Vector4(254/PW,1-rowY(RI)/PH,30/PW,21/PH)},press:{value:0},dim:{value:1},on:{value:1}},
 vertexShader:'varying vec2 v;varying float d;void main(){v=uv;vec4 p=modelViewMatrix*vec4(position,1.);d=-p.z;gl_Position=projectionMatrix*p;}',
 fragmentShader:`precision highp float;varying vec2 v;varying float d;uniform sampler2D map;uniform float foc,k,hl,hw,hk,press,dim,on;uniform vec4 btn;
 void main(){float l=clamp(abs(d-foc)*k-.35,0.,5.2);vec3 c=vec3(0.);for(int i=0;i<5;i++){float a=float(i)*1.2566;vec2 o=vec2(cos(a),sin(a))*l*l*.00028;c+=textureLod(map,v+o,l*.62).rgb;}c/=5.;
 float r=smoothstep(hw,hw*.82,abs(v.y-hl));c*=mix(dim,1.0+.9*hk,r);c+=vec3(.05,.006,.01)*r*hk;
 vec2 q=(v-btn.xy)/btn.zw;q.x*=btn.z*${PW}./(btn.w*${PH.toFixed(1)});float asp=btn.z*${PW}./(btn.w*${PH.toFixed(1)});vec2 w=abs(q)-vec2(asp-1.,0.);float sd=length(max(w,0.))+min(max(w.x,w.y),0.)-1.;float ins=smoothstep(.06,-.06,sd);
 float ink=smoothstep(.35,.8,dot(c,vec3(.33)));c=mix(c,vec3(1.6,.04,.07)*(1.-ink)+vec3(2.2)*ink,ins*press);c+=vec3(1.,.05,.08)*exp(-max(sd,0.)*2.2)*press*.9*(1.-ins);
 vec2 e=min(v,1.-v)*vec2(${PW}.,${PH.toFixed(1)});float a=smoothstep(0.,10.,min(e.x,e.y));gl_FragColor=vec4(c*on,a);}`});
const pl=new T.Mesh(new T.PlaneGeometry(PW/S0,PH/S0,1,1),mt);pl.frustumCulled=false;sc.add(pl);
const bx=(254-PW/2)/S0,by=(PH/2-rowY(RI))/S0;
const ring=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,blending:T.AdditiveBlending,uniforms:{r:{value:.5},w:{value:.05},op:{value:0},f:{value:0}},vertexShader:'varying vec2 v;void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 v;uniform float r,w,op,f;void main(){float d=length(v);float a=smoothstep(w,w*.3,abs(d-r))+f*smoothstep(r,r*.7,d);gl_FragColor=vec4(vec3(1.)*a*op,1.);}'}));ring.position.set(bx,by,.05);ring.renderOrder=5;sc.add(ring);
const o=X.ortho(),t1=X.label(await X.vtext(['結果を','押せば、'],{size:132,gap:1.42,drop:[0,.9]}));const lg=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({transparent:true,depthTest:false,uniforms:{op:{value:0}},vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec2 v;uniform float op;void main(){gl_FragColor=vec4(0.,0.,0.,op*smoothstep(1.,.45,v.x));}'}));lg.scale.set(980,VH,1);lg.position.set(-VW/2+490,0,0);lg.renderOrder=-1;o.add(lg,t1);const gl=X.glow([.8,.05,.07],{p:2.8});const og=X.ortho();og.add(gl);
const camP=X.pchip([15.0,15.45,16.0,16.32,16.5],[0,.42,.93,1,1.012]);
const TAP=43.5*B;
X.addShot({name:'F',t0:15.0,t1:16.5,sub:1.2,shut:.9,draw(t,lt,u){
 const k=camP(t);const tx=lerp(-1.5,bx+.2,k),ty=lerp(PH/2/S0-1.5,by,k);const dist=lerp(17,8.4,E.inOutCubic(clamp(k)));
 const ax=lerp(-.62,-.30,k),ay=lerp(.10,-.16,k);cam.position.set(tx+Math.sin(ax)*dist-1.2,ty+Math.sin(ay)*dist,Math.cos(ax)*dist);cam.up.set(lerp(-.16,-.05,k),1,0);cam.lookAt(tx-lerp(2.2,1.55,k),ty,0);
 const f=new T.Vector3(tx,ty,0).applyMatrix4(cam.matrixWorldInverse.copy(cam.matrixWorld).invert());cam.updateMatrixWorld();f.set(tx,ty,0).applyMatrix4(cam.matrixWorldInverse);mt.uniforms.foc.value=-f.z;mt.uniforms.k.value=lerp(.42,.62,k);
 const ri=clamp(lerp(-1.2,RI,E.inOutCubic(lin(15.0,16.0,t))),-1.2,RI);const st=Math.round(ri);mt.uniforms.hl.value=1-rowY(lerp(st,ri,.25))/PH;mt.uniforms.hk.value=.45+.55*ss(15.9,16.1,t);
 const pr=t>=TAP?1:0,pk=pr?Math.exp(-(t-TAP)*14):0;mt.uniforms.press.value=pr?1:0;mt.uniforms.dim.value=lerp(.42,.10,pr*.7+.3*ss(16,16.3,t));
 const rs=t<TAP?lerp(5.2,2.1,E.outCubic(lin(16.02,TAP,t))):2.1+E.outExpo(lin(TAP,16.5,t))*9;ring.scale.setScalar(rs);ring.material.uniforms.r.value=t<TAP?.62:.86;ring.material.uniforms.w.value=t<TAP?.05:.10*(1-lin(TAP,16.5,t))+.01;ring.material.uniforms.f.value=t<TAP?.14:0;ring.material.uniforms.op.value=t<TAP?ss(16.0,16.12,t)*.95:1.3*(1-lin(TAP,16.5,t));
 gl.scale.set(1700,1200,1);gl.position.set(380,0,0);gl.material.uniforms.op.value=.05+.30*pr*(.4+.6*pk);X.draw(og,og.cam);X.draw(sc,cam);
 lg.material.uniforms.op.value=.92*ss(15.12,15.42,t);X.put(t1,-640,-6,1);const w=t1.material.uniforms;w.wipe.value.set(0,E.outCubic(lin(15.34,15.86,t)),1,0);w.soft.value=.12;w.op.value=t<15.35?0:1;X.draw(o,o.cam);},
 post:(t,lt)=>({bloom:.24,hal:.05,vig:.5,grain:.045,ca:.0015+(t>=TAP?.012*Math.exp(-(t-TAP)*16):0),exposure:lerp(.0,1,ss(0,.12,lt))*(1+(t>=TAP?.6*Math.exp(-(t-TAP)*20):0)),con:1.06})});
}
