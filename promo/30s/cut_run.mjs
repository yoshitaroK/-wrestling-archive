import {removeBackground} from '@imgly/background-removal-node';import fs from 'fs';
for(const f of process.argv.slice(2)){const t=Date.now();
const b=await removeBackground('file://'+process.cwd()+'/in/'+f+'.jpg',{model:'medium',output:{format:'image/png',quality:1}});
fs.writeFileSync('out/'+f+'.png',Buffer.from(await b.arrayBuffer()));console.log(f,Date.now()-t,'ms');}
