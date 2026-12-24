'use strict'
let preparing=false,proofObserver,proofVersion=0,openedOutput=false,historyFailed=false
function stopProof(){
 proofObserver?.disconnect();proofVersion++
}
modal.addEventListener('close',()=>{if(!modal.open)stopProof()})
function bindProofs(){
 stopProof()
 const version=proofVersion
 const pending=[]
 let reading=false
 async function pump(){
  if(reading)return
  reading=true
  while(version===proofVersion&&pending.length&&modal.open){
   const elem=pending.shift()
   if(!elem.isConnected)continue
   const q=queue[+elem.dataset.i]
   try{
    const result=await proofPage(q,q.sheetNums[0],224)
    if(version!==proofVersion||!elem.isConnected)continue
    const image=new Image()
    image.src=result.src;image.alt='第 '+(q.sheetNums[0]+1)+' 页盖章预览'
    elem.replaceChildren(image)
    elem.title='点击放大并逐页检查'
   }catch(e){
    elem.textContent='预览失败 · 重试'
    elem.title=e.message
   }
  }
  reading=false
 }
 proofObserver=new IntersectionObserver(entries=>{
  for(const item of entries)if(item.isIntersecting){
   proofObserver.unobserve(item.target);pending.push(item.target)
  }
  pump()
 },{root:modal,rootMargin:'100px'})
 all('.proofButton').forEach(el=>{
  el.onclick=()=>largeProof(+el.dataset.i,0)
  proofObserver.observe(el)
 })
}
function proofPage(q,index,edge){
 const d=q.d
 return call('proof',{path:d.path,hash:d.hash,signed:d.signed,page:index,edge,marks:q.marks.filter(v=>v.page===index)})
}
async function largeProof(index,at){
 stopProof()
 const seq=proofVersion,q=queue[index],num=q.sheetNums[at]
 view('盖章效果 · '+esc(q.d.name),'<div class="spread proofHead"><button id=backList>返回清单</button><div class=row><button id=backPage>上一盖章页</button><strong>第 '+(num+1)+' 页　'+(at+1)+' / '+q.sheetNums.length+'</strong><button id=morePage>下一盖章页</button></div><button id=proofEdit class=go>查看与调整</button></div><div class=proofStage id=proofStage>正在生成预览…</div><p class=sub id=proofNote>点击图片可切换放大查看。这里显示待盖印迹，导出前请核对位置。</p>')
 $('close').textContent='返回清单'
 on('backList',preView);on('close',preView)
 $('backPage').disabled=!at;$('morePage').disabled=at+1===q.sheetNums.length
 on('backPage',()=>largeProof(index,at-1));on('morePage',()=>largeProof(index,at+1))
 on('proofEdit',()=>adjustDoc(q.d,num))
 try{
  const v=await proofPage(q,num,1500)
  if(seq!==proofVersion||!$('proofStage'))return
  const img=new Image();img.alt='第 '+(num+1)+' 页';img.src=v.src
  img.onclick=()=>img.classList.toggle('expanded')
  $('proofStage').replaceChildren(img)
  if(v.constrained)$('proofNote').textContent='签章位置受到原有签名框限制。签署后请在 PDF 阅读器中复核。'
 }catch(e){if(seq===proofVersion&&$('proofStage'))$('proofStage').textContent='无法预览。'+e.message}
}
async function adjustDoc(d,pageIndex=null){
 stopProof();modal.close()
 if(multi){
  await switchDoc(d,true,pageIndex)
  note('仅调整 '+d.name+'，完成后请再点批量预览')
 }else{
  if(pageIndex!=null)await page(pageIndex)
  note('继续编辑当前设置，完成后再点导出 PDF')
 }
 if(!m()&&marks.length)showRail(true)
}
async function visitOutput(q){
 if(openedOutput||!prefs.after||prefs.after==='none'||!q.result)return
 openedOutput=true
 try{await call(prefs.after==='pdf'?'read':'locate',q.result)}
 catch(e){openFailure='文件已导出，自动打开失败。'+e.message}
}
let openFailure=''
async function recordJob(q){
 if(prefs.record===false)return
 const names=[...new Set(q.marks.map(o=>o.name))].join('、')
 try{
  await call('record',[q.d.name,names,q.pages,q.result?(digital?'签章成功':'盖章成功'):'跳过'])
 }catch{historyFailed=true}
}
