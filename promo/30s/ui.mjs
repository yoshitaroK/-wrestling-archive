// サイトの本物の画面を撮る(フォントは手元の同じ書体に差し替え。YouTube のサムネイルは読めないので、動画の列は写さない)
import {createRequire} from 'module';import fs from 'fs';const pw=createRequire('/opt/node-tools/node_modules/')('playwright');
const R='/home/user/-wrestling-archive',F=process.cwd()+'/web/fonts/';
const b=await pw.chromium.launch();
export async function open(url,w,h,dpr,theme){const c=await b.newContext({viewport:{width:w,height:h},deviceScaleFactor:dpr,locale:'ja-JP'});const p=await c.newPage();
await p.route('**/*',r=>{const x=new URL(r.request().url());
 if(x.host==='fonts.googleapis.com'){let css='';for(const [d,ws] of [['teko',[400,500,600,700]],['noto-sans-jp',[400,500,700,900]]])for(const k of ws)css+=fs.readFileSync(F+d+'/'+k+'.css','utf8').replaceAll('./files/','http://site.test/__f/'+d+'/files/');return r.fulfill({contentType:'text/css',body:css});}
 if(x.host!=='site.test')return r.abort();
 let f=x.pathname.startsWith('/__f/')?F+x.pathname.slice(5):R+decodeURIComponent(x.pathname);if(f.endsWith('/'))f+='index.html';
 fs.existsSync(f)?r.fulfill({path:f,headers:{'access-control-allow-origin':'*'}}):r.fulfill({status:404,body:''});});
await p.goto('http://site.test'+url);await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(700);return p;}
const O='web/img/';
let p=await open('/events/tenno-cup/2020/',430,932,4);
await p.addStyleTag({content:'.vgo:visited{color:inherit}'});
const box=await p.evaluate(()=>{const e=document.querySelector('.wc-cols')||document.querySelector('.wc-col');const r=e.getBoundingClientRect();return {x:r.x+scrollX,y:r.y+scrollY,w:r.width,h:r.height}});console.log('winners',box);
await p.screenshot({path:O+'ui_winners.png',clip:{x:0,y:box.y-130,width:430,height:box.h+150},fullPage:true});
await p.context().close();
p=await open('/players/',430,932,3);await p.screenshot({path:O+'ui_players.png'});await p.context().close();
p=await open('/champions/tenno-cup/',1280,900,2);await p.screenshot({path:O+'ui_champs.png'});await p.context().close();
p=await open('/',1280,800,2);await p.screenshot({path:O+'ui_top.png'});await p.context().close();
p=await open('/#q='+encodeURIComponent('天皇杯 2025'),1280,900,2);await p.waitForTimeout(1500);await p.screenshot({path:O+'ui_search.png'});await p.context().close();
await b.close();
