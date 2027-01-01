// Local CDP control of the actual shipped executable, not a replacement UI.
import fs from 'node:fs';
import path from 'node:path';
const [port,fixture,mode]=process.argv.slice(2), files=JSON.parse(fs.readFileSync(fixture,'utf8')).map(p=>path.resolve(path.dirname(fixture),path.basename(p)));
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const emit=x=>console.log(JSON.stringify(x));
let target;
for(let i=0;i<300;i++){
 try{target=(await(await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(x=>x.type==='page');if(target)break}catch{}
 await sleep(100);
}
if(!target)throw Error('No local application debugging target');
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j});
let id=0;const pending=new Map();
ws.onmessage=e=>{const v=JSON.parse(e.data);if(v.id){const p=pending.get(v.id);pending.delete(v.id);v.error?p.reject(Error(JSON.stringify(v.error))):p.resolve(v.result)}};
const send=(method,params={})=>new Promise((resolve,reject)=>{const key=++id;pending.set(key,{resolve,reject});ws.send(JSON.stringify({id:key,method,params}))});
async function js(expression){const v=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(v.exceptionDetails)throw Error(JSON.stringify(v.exceptionDetails));return v.result.value}
async function until(expression,seconds=120){const end=Date.now()+seconds*1000;while(!await js(expression)){if(Date.now()>end)throw Error('Timed out: '+expression);await sleep(100)}}
async function step(stage,action,settle=8000){emit({stage});const start=Date.now();if(action)await action();emit({latency:stage,ms:Date.now()-start});await sleep(settle);emit({heap:stage,...await send('Runtime.getHeapUsage')})}
await until('window.ready===true',40);emit({ready:true});
await step('idle',null,12000);
await step('open',()=>js('load('+JSON.stringify([files[0]])+')'));
if(mode==='image'){
 await step('image_open',async()=>{
  await js('dropInputs('+JSON.stringify([files[0].replace('demo-0.pdf','large-stamp.tiff')])+')');
  await until('!!$("cancelInk")&&!!$("report")?.textContent');
 });
 await step('image_closed',()=>js('$("cancelInk").click()'),12000);
 emit({imageAfterClose:await js('({retainedEditor:!!modal.querySelector(".inkdesk"),canvasCount:modal.querySelectorAll("canvas").length,closeState:closeState()})')});
 // Defensive teardown only AFTER the measured stage. Both measured releases
 // already remove the closed editor through the existing global close handler.
 emit({stage:'cleanup'});await js('modal.replaceChildren()');
}else{
await step('browse',async()=>{for(let n=1;n<12;n++)await js(`page(${n})`)});
await step('batch',async()=>{
 await js('switchTool("convertTools");converter('+JSON.stringify(files)+')');
 await js('all(".suite select[id^=fmt]").forEach(e=>{e.value="docx";e.dispatchEvent(new Event("change"))});$("startConvert").click()');
 await until('!!$("officeReport")',180);
 const result=await js('JSON.stringify(all(".suite tbody tr").map(x=>({text:x.innerText,good:!!x.querySelector(".good")})))');
 if(JSON.parse(result).some(x=>!x.good))throw Error(result);
},10000);
await step('return',()=>js('switchTool("stampTools")'),12000);
}
emit({complete:true});ws.close();
