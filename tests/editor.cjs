const {chromium}=require('playwright'),assert=require('assert').strict,path=require('path')
;(async()=>{
 const browser=await chromium.launch({channel:'msedge'})
 try{
 const page=await browser.newPage({viewport:{width:1240,height:820}})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(5000)
 await page.addInitScript(()=>{
  window.qt={};window.file='white';window.prefsQA={};window.vaultQA=[];window.modeQA='software'
  window.fixture=kind=>{
   const c=document.createElement('canvas');c.width=c.height=360
   const d=c.getContext('2d')
   if(!['clear','empty'].includes(kind)){
    d.fillStyle=kind==='gray'?'#bbb':'#fff';d.fillRect(0,0,360,360)
   }
   if(kind==='partial')d.clearRect(0,0,1,1)
   if(kind==='framed'){d.clearRect(0,0,360,360);d.fillRect(30,30,300,300)}
   if(kind==='mixed'){d.fillStyle='#222';d.fillRect(30,165,300,20)}
   if(kind!=='empty'){
    d.strokeStyle=kind==='faint'?'#ffe7e7':'#d71b2a';d.lineWidth=14;d.beginPath();d.arc(180,180,140,0,Math.PI*2);d.stroke()
    d.fillStyle=d.strokeStyle;d.font='bold 67px Arial';d.fillText('DEMO',78,160)
   }
   return {src:c.toDataURL(),name:kind+'.tif'}
  }
  window.QWebChannel=function(_,cb){cb({objects:{backend:{call(q,done){
   let [k,v]=JSON.parse(q)
   if(k==='setvault')window.vaultQA=v
   if(k==='prefs'&&v)window.prefsQA=v
   if(k==='display'&&v)window.modeQA=v
   let value={prefs:window.prefsQA,display:window.modeQA,choose:['demo.pdf'],inspect:{name:v,path:v,pages:[[210,297],[297,210]]},image:fixture(window.file),dropped:fixture(window.file),render:fixture('empty').src,unlock:window.vaultQA}[k]
   done(JSON.stringify({v:value}))
  }}}})}
 })
 await page.goto('file:///'+path.resolve(__dirname,'../app/index.html').replaceAll('\\','/'))
 const run=f=>page.evaluate(f),el=id=>page.locator('#'+id),click=id=>el(id).click(),select=(id,k)=>el(id).selectOption(k)
 const canvas=()=>run(()=>{let b=$('preview');return [...b.getContext('2d').getImageData(0,0,b.width,b.height).data].filter((_,i)=>i%4===3).reduce((a,n)=>a+(n>8),0)})
 await click('open')
 for(let [kind,method] of Object.entries({white:'red',partial:'red',framed:'red',clear:'orig',gray:'red',mixed:'red',faint:'red',empty:'orig'})){
  await page.evaluate(v=>window.file=v,kind)
  if(kind==='partial')await run(()=>dropInputs(['test.tif']))
  else await click('add')
  const n=await canvas()
  console.log(kind,await el('method').inputValue(),n,await el('report').innerText())
  assert.equal(await el('method').inputValue(),method)
  if(kind==='empty'){assert(await el('apply').isDisabled());await click('close');continue}
  assert(n>12000&&n<30000)
  assert.equal(await run(()=>$('preview').getContext('2d').getImageData(180,180,1,1).data[3]),0)
  if(kind==='white'){
   await page.screenshot({path:path.resolve(__dirname,'../edge-preview.png')})
   await page.setViewportSize({width:970,height:660})
   await page.screenshot({path:path.resolve(__dirname,'../small.png')})
   assert(await run(()=>$('modal').scrollWidth<=$('modal').clientWidth&&$('modal').scrollHeight<=$('modal').clientHeight))
   await page.setViewportSize({width:1240,height:820})
   for(const bg of ['black','blue','white','grid'])await select('bg',bg)
   for(const z of ['2','4','1'])await select('magnify',z)
   assert.equal(await canvas(),n)
   await el('level').fill('27');await el('level').press('Enter')
   assert.equal(await el('strength').inputValue(),'27')
   await el('strength').press('ArrowRight')
   assert.equal(await el('level').inputValue(),'28')
   await el('level').fill('100');await el('level').press('Enter')
   assert.equal(await el('strength').inputValue(),'85')
   await el('level').fill('0');await el('level').press('Tab')
   assert.equal(await el('strength').inputValue(),'1')
   await click('reset');assert((await el('report').innerText()).includes('残留'))
   assert(await el('strength').isDisabled()&&await el('level').isDisabled())
   await click('auto')
  }
  await click('cancelInk');assert.equal(await run(()=>marks.length),0)
 }
 await run(()=>window.file='white')
 await click('add')
 const act=async(id,x,y,u=x,v=y)=>{
  const r=await el(id).boundingBox()
  await page.mouse.move(r.x+r.width*x,r.y+r.height*y)
  await page.mouse.down()
  await page.mouse.move(r.x+r.width*u,r.y+r.height*v,{steps:6})
  await page.mouse.up()
 }
 await act('source',.03,.04,.98,.97)
 assert(await run(()=>$('preview').width<360))
 const before=await canvas()
 await click('erase');await act('preview',.5,.02,.5,.21)
 assert(await canvas()<before)
 await click('recover');await act('preview',.5,.02,.5,.21)
 assert(await canvas()>=before)
 await click('undoInk');assert(await canvas()<before)
 await click('apply')
 assert.equal(await run(()=>marks.length),1)
 await page.locator('.onpaper.active').hover()
 assert.equal(await run(()=>getComputedStyle(document.querySelector('.onpaper.active')).backgroundColor),'rgba(0, 0, 0, 0)')
 assert((await el('inkStatus').innerText()).includes('修整'))
 const src=await run(()=>m().src)
 await click('ratio');await el('vh').fill('34');await el('vh').press('Tab')
 await click('cut');assert.equal(await el('method').inputValue(),'applied')
 // Compare the decoded result in the actual preview. Re-encoding can vary
 // because the canvas internally uses premultiplied alpha.
 assert(await run(async()=>{
  const image=new Image();image.src=m().src;await image.decode()
  const c=document.createElement('canvas');c.width=image.width;c.height=image.height
  const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(image,0,0)
  const pixels=ctx.getImageData(0,0,c.width,c.height).data
  const view=$('preview').getContext('2d').getImageData(0,0,c.width,c.height).data
  return pixels.every((v,i)=>v===view[i])
 }))
 await click('apply');assert.equal(await run(()=>m().src),src);assert.equal(await run(()=>m().h),34)
 await click('cut');await click('reset');await page.keyboard.press('Escape')
 assert.equal(await run(()=>m().src),src)
 await click('fav');await click('store');await click('lib');await page.locator('.pick').click()
 await click('cut');await click('apply');assert.equal(await run(()=>m().src),src)
 await click('tpl');await el('tn').fill('QA');await click('saveT');await click('close')
 assert(!/ink|data:image|original|src|bounds/.test(await run(()=>JSON.stringify(window.prefsQA))))
 await click('remove');await click('right');await click('bottom')
 const initial=await run(()=>[m().x,m().y,m().w,m().h])
 const box=await page.locator('.onpaper.active b:last-child').boundingBox()
 await page.mouse.move(box.x+4,box.y+4);await page.mouse.down();await page.mouse.move(box.x+19,box.y+12,{steps:18});await page.mouse.up()
 const end=await run(()=>[m().x,m().y,m().w,m().h])
 assert(end[2]>initial[2]&&end[3]>initial[3]&&Math.abs(end[0]+end[2]-initial[0]-initial[2])<.02)
 await click('undo');assert.deepEqual(await run(()=>[m().x,m().y,m().w,m().h]),initial)
 await click('redo');assert.deepEqual(await run(()=>[m().x,m().y,m().w,m().h]),end)
 await click('display');await click('hw');assert.equal(await run(()=>window.modeQA),'native')
 assert.deepEqual(errors,[])
 console.log('EDITOR PASS')
 }finally{await browser.close()}
})().catch(e=>{console.error(e.stack.slice(0,400),e.stack.slice(-200));process.exitCode=1})
