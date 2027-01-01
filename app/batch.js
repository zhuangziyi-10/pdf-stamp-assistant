function plan(d,list){
 let out=[],warning='',error=d.error||''
 if(!error){
 for(let o of list){
 let pp=pages(o,d.pages.length)
 if(pp.some(i=>!d.pages[i])){error='目标页不存在或页码格式错误';break}
 for(let i of pp){
 let r=rect(o,d,i),[W,H]=d.pages[i],a=r.r*Math.PI/180,w=r.seam?r.w/r.seam[1]:r.w,h=r.h
 let dx=(Math.abs(w*Math.cos(a))+Math.abs(h*Math.sin(a))-w)/2,dy=(Math.abs(h*Math.cos(a))+Math.abs(w*Math.sin(a))-h)/2
 if(r.x<dx-.02||r.y<dy-.02||r.x+w+dx>W+.02||r.y+h+dy>H+.02)error='第 '+(i+1)+' 页印章越界'
 if(out.some(q=>q.page===i&&Math.abs(q.x-r.x)<1&&Math.abs(q.y-r.y)<1))warning='注意：同位置叠章'
 let {original,ink,pinned,initialW,initialH,imageKey,lastUse,private:priv,group,...clean}=r;out.push(clean)
 }
 }
 if(!out.length&&!error)error='请先放置印章'
 if(d.signed&&!digital)error='已有数字签名，请切换到数字签章'
 if(d.signed&&(!digital||out.length!==1||out[0]?.seam))error='已有数字签名，仅可追加一枚证书签章'
 }
 return {d,marks:out,signature:jobKey(list),sheetNums:[...new Set(out.map(a=>a.page))].sort((a,b)=>a-b),warning,error,checked:!error&&d.included!==false,reason:error,status:error?'跳过':'待处理',pages:[...new Set(out.map(a=>a.page+1))].sort((a,b)=>a-b).join('、')}
}
let multi=false,override='',after='none',rememberDest=false
async function preview(isBatch){
 if(busy||preparing||loading)return
 if(!doc)return note('请打开 PDF')
 if(!(isBatch?docs:[doc]).some(d=>listFor(d).length))return note('请先导入印章')
 if(digital&&!cert)return $('cert').click()
 preparing=true
 try{
  multi=isBatch;override='';openedOutput=false;historyFailed=false;openFailure=''
  queue=(multi?docs:[doc]).map(d=>plan(d,listFor(d)))
  if(!multi&&!queue[0].error)queue[0].checked=true
  dest=prefs.out||'';after=prefs.after||'none';rememberDest=!!dest
  await paths()
 }finally{preparing=false}
}
async function paths(){
 await Promise.all(queue.map(async q=>q.out=override||await call('path',[q.d.path,dest])))
 preView()
}
function preView(){
 const heading=multi?'批量预览':'导出 PDF'
 const row=(q,i)=>{
  const img=q.error?'—':'<button class=proofButton data-i="'+i+'">载入中</button><div class=sub>第 '+(q.sheetNums[0]+1)+' 页'+(q.sheetNums.length>1?' 等 '+q.sheetNums.length+' 页':'')+'</div>'
  return '<tr><td><input type=checkbox class=selected aria-label="选取 '+esc(q.d.name)+'" '+(q.error?'disabled':q.checked?'checked':'')+'></td><td class=proofCell>'+img+'</td><td><strong>'+esc(q.d.name)+'</strong>'+(q.d.custom?' <span class=good>单独设置</span>':'')+'<div class=path>'+esc(q.out)+'</div></td><td class=pageNumbers>'+esc(q.pages||'—')+'</td><td class="'+(q.error||q.warning?'warn':'good')+'">'+esc(q.error||q.warning||(q.d.signed?'追加签名':'可处理'))+'</td><td><button class="adjustOne tiny" '+(q.d.error?'disabled':'')+'>查看与调整</button></td></tr>'
 }
 view(heading,'<div class="spread proofBar"><strong>'+esc(digital?'数字签章 · '+cert:'图片盖章')+'</strong><small>点击缩略图放大查看各盖章页</small></div>'+
 '<div class=tools><button id=dir>选择输出目录</button><button id=def>原件旁的已盖章目录</button>'+(multi?'':'<button id=rename>另存为…</button>')+'<label><input type=checkbox id=remember '+(rememberDest?'checked':'')+'> 记住自定义目录</label></div>'+
 '<div class=path>'+esc(dest||'默认保存在各原件所在目录的“已盖章”文件夹')+' · 重名按顺序编号</div>'+
 '<table class=preTable><thead><tr><th>选取</th><th>盖章效果</th><th>文件及输出位置</th><th>盖章页</th><th>预检</th><th></th></tr></thead><tbody>'+queue.map(row).join('')+'</tbody></table>'+
 '<div class="spread confirmStrip"><div><div id=selection></div><small>'+(multi?'批量只自动打开首份成功结果':'原件保留，另存副本')+'</small></div><label><input id=takeLog type=checkbox '+(prefs.record!==false?'checked':'')+'> 记录文件名与印章名</label><div class=row>导出后<select id=after><option value=none>不打开</option><option value=pdf>打开 PDF</option><option value=folder>打开所在文件夹</option></select><button id=run class=go>确认'+(digital?'签署':'导出')+'</button></div></div>')
 function count(){let n=queue.filter(q=>q.checked).length;$('selection').textContent='选中 '+n+' 份 · 异常 '+queue.filter(q=>q.error).length+' 份';$('run').disabled=!n}
 count();bindProofs()
 $('after').value=after
 $('after').onchange=e=>after=e.target.value
 $('remember').onchange=e=>rememberDest=e.target.checked
 $('takeLog').onchange=e=>prefs.record=e.target.checked
 all('.selected').forEach((el,i)=>el.onchange=()=>{
  queue[i].checked=el.checked
  if(multi)queue[i].d.included=el.checked
  count();updateDirty()
 })
 all('.adjustOne').forEach((el,i)=>el.onclick=()=>adjustDoc(queue[i].d))
 on('dir',async()=>{let v=await call('folder');if(v){dest=v;override='';await paths()}})
 on('def',async()=>{dest=override='';rememberDest=false;prefs.out='';await pref();paths()})
 if(!multi)on('rename',async()=>{let f=await call('dest',queue[0].out);if(f){override=f;await paths()}})
 on('run',async()=>{
  if(preparing||busy)return
  prefs.out=rememberDest?dest:'';prefs.after=after
  preparing=true
  try{
   $('run').disabled=true
   await pref()
   if(modal.open&&$('run'))await run()
  }finally{preparing=false;if($('run'))count()}
 })
}
async function run(){
 if(busy)return
 stopProof();busy=true;stop=false
 view('正在处理','<p id=current></p><progress id=progress value=0 max="'+queue.length+'"></progress><div class=tools><button id=stop>完成当前文件后停止</button></div>')
 $('close').disabled=true
 on('stop',()=>{stop=true;$('stop').disabled=true;$('stop').textContent='正在停止…'})
 try{
 for(let [i,q] of queue.entries()){
 if(stop)break
 if(q.checked&&q.status==='待处理'){
 $('current').textContent=(i+1)+' / '+queue.length+'　'+q.d.name
 await new Promise(ok=>setTimeout(ok,75))
 try{
  const {path,pages,hash,signed,name}=q.d
  q.result=await call('export',{path,pages,hash,signed,name,marks:q.marks,cert:digital,out:q.out})
  q.d.saved=q.signature;q.status='完成';q.reason=''
 }
 catch(e){q.status='跳过';q.reason=e.message}
 }
 if(!q.logged&&(q.result||q.error||q.checked&&q.status==='跳过')){
  await recordJob(q);q.logged=true
 }
 $('progress').value=i+1
 }
 const first=queue.find(q=>q.result)
 if(first)await visitOutput(first)
 }finally{busy=false;results();updateDirty()}
}
function results(){
 let completed=queue.filter(q=>q.result).length
 view('处理结果 · 已完成 '+completed+' / '+queue.length,'<table>'+queue.map((q,i)=>'<tr><td>'+esc(q.d.name)+'<div class=path>'+esc(q.result||q.reason)+'</div></td><td>'+(!q.checked&&!q.error?'未选中':q.status)+'</td><td>'+(q.result?'<button class=find data-i="'+i+'">打开导出位置</button> <button class=read data-i="'+i+'">打开文件</button>':q.status==='跳过'?'<button class=retry data-i="'+i+'">重新预览</button>':'')+'</td></tr>').join('')+'</table><div class=toolbarend><button id=csv>导出 CSV 清单</button><button id=continue class=go>继续未处理项</button></div>')
 $('err').textContent=[historyFailed?'部分操作记录未能保存，请核对结果清单。':'',openFailure].filter(Boolean).join(' ')
 $('continue').hidden=!queue.some(q=>q.checked&&q.status==='待处理')
 on('continue',run)
 all('.find').forEach(e=>e.onclick=()=>call('locate',queue[e.dataset.i].result))
 all('.read').forEach(e=>e.onclick=()=>call('read',queue[e.dataset.i].result))
 all('.retry').forEach(e=>e.onclick=async()=>{
 let q=queue[e.dataset.i],d=q.d,newDoc=await call('inspect',d.path)
 delete d.error;Object.assign(d,newDoc)
 modal.close();await switchDoc(d,true);if(!m()&&marks.length)showRail(true);note('请调整后点击导出 PDF，仅重试当前文件')
 })
 on('csv',async()=>{let p=await call('csv',[['文件名','实际盖章页','结果','输出位置','原因'],...queue.map(q=>[q.d.name,q.result?q.pages:'',!q.checked&&!q.error?'未选中':q.status,q.result||'',q.reason])]);if(p)await call('locate',p)})
}
on('batch',()=>preview(true));on('export',()=>preview(false))
async function testFlow(paths){
 try{
 await dropInputs(paths);$('apply').click();m().scope='all';sync()
 if(typeof officeJob==='function'){
  const result=await officeJob('officeConvert',{file:paths[0],fmt:'txt'})
  if(!result.paths?.length)throw Error('转换进程未写出文本')
 }
 await preview(false)
 if(queue[0].error)throw Error(queue[0].error)
 await run();window.testResult=queue[0].result||queue[0].reason;modal.close()
 }catch(e){window.testResult=String(e)}
}
new QWebChannel(qt.webChannelTransport,async ch=>{
 api=ch.objects.backend
 const mode=await call('display'),compat=mode==='software'
 $('display').textContent=compat?'兼容显示':'标准显示'
 on('display',()=>{
  view('显示设置','<p>当前使用'+(compat?'兼容显示（软件渲染）':'标准显示（系统默认）')+'。如果出现闪屏或花屏，建议使用兼容显示。</p><p>仅影响本软件。请先导出需要保留的工作，再关闭并重新打开程序。</p><div class=tools><button id=sw>下次使用兼容显示</button><button id=hw>下次使用标准显示</button></div>')
  for(const [id,value] of [['sw','software'],['hw','native']])on(id,async()=>{
   await call('display',value);modal.close();note('已保存，下次启动使用'+(id==='sw'?'兼容显示':'标准显示'))
  })
 })
 prefs=await call('prefs');sizeList();sync();msg('支持拖入 PDF 和 TIF、PNG、JPG 等图片');window.ready=true
})
