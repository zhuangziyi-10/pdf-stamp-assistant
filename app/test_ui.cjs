const {chromium}=require('playwright'),assert=require('assert'),path=require('path');
(async()=>{
const b=await chromium.launch({channel:'msedge'});try{
const p=await b.newPage({viewport:{width:1240,height:820}});p.setDefaultTimeout(3000)
p.on('pageerror',console.error)
await p.addInitScript(()=>{
 window.qt={}
 let vault=[]
 window.QWebChannel=function(_,cb){cb({objects:{backend:{call(q,done){
 let [k,v]=JSON.parse(q),can=document.createElement('canvas');can.width=240;can.height=240;let c=can.getContext('2d');c.fillStyle='white';c.fillRect(0,0,240,240);c.strokeStyle='red';c.lineWidth=5;c.arc(120,120,107,0,2*Math.PI);c.stroke()
 if(k==='setvault')vault=v
 let value={prefs:{},choose:['one.pdf','two.pdf','bad.pdf'],inspect:{name:v,path:v,pages:Array(v==='bad.pdf'?1:3).fill([210,297])},image:{name:'sample.tif',src:can.toDataURL()},render:can.toDataURL(),unlock:vault,export:'copy.pdf',path:'results/file.pdf'}[k]
 done(JSON.stringify({v:value}))
 }}}})}
})
await p.goto('file:///'+path.resolve(__dirname,'index.html').replaceAll('\\','/'))
const click=async id=>p.locator('#'+id).click()
await click('open');await click('add');await p.selectOption('#method','red');await click('apply')
let r=await p.locator('.onpaper').boundingBox();await p.mouse.move(r.x+10,r.y+10);await p.mouse.down();await p.mouse.move(r.x+55,r.y+60);await p.mouse.up()
assert(+await p.inputValue('#vx')>90)
await p.fill('#vw','45');await p.press('#vw','Tab');assert.equal(await p.inputValue('#vh'),'45')
await click('fav');await click('store');await click('lib');await p.locator('.pick').click()
assert.equal(await p.locator('.onpaper').count(),2)
await click('remove');await p.selectOption('#scope','seam');await click('next');await p.selectOption('#scope','last');await click('tpl');await p.fill('#tn','test');await click('saveT');await p.locator('.loadT').click()
await p.selectOption('#scope','some');await p.fill('#range','1,3');await p.press('#range','Tab')
await click('batch');assert.equal(await p.locator('.selected:disabled').count(),1)
await click('run');await p.waitForSelector('#csv');console.log(await p.innerText('dialog'));assert((await p.innerText('dialog')).includes('已完成 2 / 3'))
await click('close');await click('batch');await click('run');await click('stop')
await p.waitForSelector('#continue');await click('continue');await p.waitForSelector('#csv')
assert((await p.innerText('dialog')).includes('已完成 2 / 3'))
await click('csv');await click('close');await click('batch')
await p.locator('.adjustOne').nth(1).click()
await p.fill('#vw','35');await p.press('#vw','Tab');await click('batch')
assert.deepStrictEqual(await p.evaluate('queue.slice(0,2).map(q=>q.marks[0].w)'),[45,35])
await click('close');await click('lock')
console.log('UI PASS')
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
