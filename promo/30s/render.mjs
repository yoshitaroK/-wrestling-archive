// 使い方: node render.mjs still <秒,秒,..> [--w 960 --h 540 --sub 2 --only A1] → out/still_*.png
//         node render.mjs seg <開始コマ> <終わりコマ> <出力.mkv> [--w --h --sub --only]
import {createRequire} from 'module';const pw=createRequire('/opt/node-tools/node_modules/')('playwright');
import http from 'http';import fs from 'fs';import path from 'path';import {spawn} from 'child_process';
const A=process.argv.slice(2),opt={w:1920,h:1080,sub:8,fps:30,shut:.55,only:'',dir:'out',crf:9};const pos=[];for(let i=0;i<A.length;i++)if(A[i].startsWith('--')){opt[A[i].slice(2)]=A[++i];}else pos.push(A[i]);
const root=process.cwd()+'/web';let sink=null;const mime={js:'text/javascript',html:'text/html',css:'text/css',json:'application/json',png:'image/png',jpg:'image/jpeg',woff2:'font/woff2',woff:'font/woff'};
const srv=http.createServer((q,s)=>{const u=new URL(q.url,'http://x');if(u.pathname==='/frame'){const c=[];q.on('data',d=>c.push(d));q.on('end',async()=>{await sink(Buffer.concat(c),+u.searchParams.get('t'));s.end('ok');});return;}
 const f=path.join(root,decodeURIComponent(u.pathname));if(!fs.existsSync(f)||fs.statSync(f).isDirectory()){s.writeHead(404);return s.end();}s.writeHead(200,{'content-type':mime[f.split('.').pop()]||'application/octet-stream'});if(q.method==='HEAD')return s.end();fs.createReadStream(f).pipe(s);});
await new Promise(r=>srv.listen(0,r));const port=srv.address().port;
const b=await pw.chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--enable-webgl','--js-flags=--max-old-space-size=6000']});const p=await b.newPage({viewport:{width:+opt.w,height:+opt.h}});
p.on('console',m=>{const t=m.text();if(!/GPU stall|GL_CLOSE_PATH|preload/.test(t))console.log('>',t.slice(0,1500));});p.on('pageerror',e=>console.log('ERR',e.message));
const t0=Date.now();await p.goto(`http://localhost:${port}/film.html?w=${opt.w}&h=${opt.h}&sub=${opt.sub}&fps=${opt.fps}&shut=${opt.shut}&only=${opt.only}`);
await p.waitForFunction('window.READY',null,{timeout:180000});if(await p.evaluate('window.READY')<0){await b.close();process.exit(1);}
console.log('ready',((Date.now()-t0)/1000).toFixed(1)+'s');fs.mkdirSync(opt.dir,{recursive:true});
const ff=(a)=>spawn('ffmpeg',['-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgba','-s',`${opt.w}x${opt.h}`,...a],{stdio:['pipe','inherit','inherit']});
if(pos[0]==='still'){let last;sink=(buf,t)=>new Promise(r=>{const e=ff(['-i','-','-vf','vflip','-frames:v','1',`${opt.dir}/still_${t.toFixed(3)}.png`]);e.on('close',r);e.stdin.end(buf);});
 for(const t of pos[1].split(',').map(Number)){const r=await p.evaluate(([t,s])=>window.frame(t,s),[t,+opt.sub]);console.log(t,'render',r[0].toFixed(0)+'ms');}}
else{const f0=+pos[1],f1=+pos[2];const e=ff(['-r',opt.fps,'-i','-','-vf','vflip','-c:v','libx264','-preset','veryfast','-crf',opt.crf,'-pix_fmt','yuv444p',pos[3]]);const done=new Promise(r=>e.on('close',r));sink=buf=>new Promise(r=>e.stdin.write(buf,r));
 let acc=0;for(let f=f0;f<f1;f++){const r=await p.evaluate(([t,s])=>window.frame(t,s),[(f+.5)/opt.fps,+opt.sub]);acc+=r[0];if((f-f0)%30===29)console.log(`f${f} avg ${(acc/(f-f0+1)).toFixed(0)}ms`);}
 e.stdin.end();await done;console.log('done',pos[3],((Date.now()-t0)/1000).toFixed(0)+'s');}
await b.close();srv.close();
