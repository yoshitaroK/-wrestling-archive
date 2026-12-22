import {createRequire} from 'module';const pw=createRequire('/opt/node-tools/node_modules/')('playwright');
const [u,o,w,h]=process.argv.slice(2);const b=await pw.chromium.launch();const p=await b.newPage({viewport:{width:+w,height:+h}});await p.goto(u);await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(800);await p.screenshot({path:o});await b.close();
