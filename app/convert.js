'use strict'
const names2={docx:'Word 文档',xlsx:'Excel 表格',pdf:'PDF 文档',txt:'纯文本 TXT',md:'Markdown',jpg:'逐页 JPG',png:'逐页 PNG',tiff:'逐页 TIFF',csv:'CSV 数据'}
const pdfOptions={pages:'管理页面',pictures:'提取图片',decorate:'水印与页码'}
const extension=p=>p.split('.').pop().toLowerCase()
const sourceImage=p=>/^(jpg|jpeg|png|bmp|tiff?|webp|gif)$/.test(extension(p))
const targets=(p,scan)=>scan?['docx','xlsx','txt','md']:sourceImage(p)?['pdf','docx','xlsx','txt','md']:({pdf:['docx','xlsx','txt','md','jpg','png','tiff'],doc:['docx','pdf'],docx:['pdf'],xlsx:['pdf','csv'],xls:['xlsx','pdf','csv'],csv:['xlsx'],ofd:['pdf']})[extension(p)]||[]
const selector=(id,values,chosen)=>'<select id="'+id+'">'+Object.entries(values).map(([k,v])=>'<option value="'+esc(k)+'" '+(k===chosen?'selected':'')+'>'+esc(v)+'</option>').join('')+'</select>'
const toolView=(title,body)=>view(title,'<div class=suite>'+body+'</div>')
const hint2=msg=>'<p class=sub>'+msg+'</p>'
const pictureHint='选择 PDF 或照片，将中文文字和表格转换为可编辑文档。识别后请逐项核对编号与金额。'
const externalJob=x=>['doc','docx','xls','xlsx'].includes(extension(x.file))&&!(extension(x.file)==='xlsx'&&x.fmt==='csv')
function officePermission(current,back,proceed){
 const status={ask:'首次调用前询问',allow:'已允许',deny:'已禁用'}[current]
 toolView('联网与权限',
  '<div class=spread><strong>调用本机 WPS 或 Microsoft Office</strong><b class=notice>'+status+'</b></div>'+
  '<p>Word、Excel 导出 PDF 和旧版文档转换需要外部办公软件打开所选文件。</p>'+
  '<p><b>WPS 可能联网。</b> 本机测试时观察到 WPS 连接公网，无法据此判断是否传输了文件。助手无法控制外部软件的云同步或联网行为。处理敏感文件时，建议禁用或断网操作。</p>'+
  hint2('禁用后，PDF 转 Word / Excel、扫描识别、XLSX 转 CSV、表格图片和盖章仍可使用。选择保存在本机，可在“格式转换 → 联网与权限”中更改。')+
  '<div class=tools><button id=policyBack>返回</button><button id=policyDeny>禁用外部调用</button><button class=go id=policyAllow>'+(proceed?'允许并继续':'允许外部调用')+'</button></div>')
 on('policyBack',back)
 const save=async value=>{
  if(await call('officePolicy',value)!==value)throw Error('权限设置未保存')
  if(value==='allow'&&proceed)return proceed()
  back()
  note(value==='deny'?'已禁用 WPS 和 Office 调用，其他功能可继续使用':'已允许外部调用')
 }
 on('policyDeny',()=>save('deny'))
 on('policyAllow',()=>save('allow'))
}
function converter(initial=[],scan=false){
 let list=[],mode='auto',tables='auto',out='',merged=false,ms=false
 const title=scan?'扫描识别':'格式转换'
 const accept=p=>!scan||sourceImage(p)||extension(p)==='pdf'
 function add(paths){
  const rejected=[]
  for(const file of paths){
   if(!accept(file)||!targets(file,scan).length){rejected.push(nameOf(file));continue}
   if(!list.some(x=>x.file.toLowerCase()===file.toLowerCase()))list.push({file,fmt:targets(file,scan)[0]})
  }
  show()
  if(rejected.length)note('当前模式不支持 '+rejected.join('、'))
 }
 function show(){
  const types=new Set(list.flatMap(x=>targets(x.file,scan)))
  const choices=values=>Object.fromEntries([...values].map(k=>[k,names2[k]]))
  const info=scan?pictureHint:'可混合添加 Word、Excel、PDF、OFD、CSV 和图片。已签署文件转换后须保留原件。'
  const rows=list.map(({file,fmt},i)=>'<tr><td>'+(i+1)+'</td><td class=converterFile title="'+esc(file)+'">'+esc(nameOf(file))+'</td><td>'+esc(extension(file).toUpperCase())+'</td><td>'+selector('fmt'+i,choices(targets(file,scan)),fmt)+'</td><td><button class="tiny raise" '+(!i?'disabled':'')+'>上移</button> <button class="tiny omit">移除</button></td></tr>').join('')
  const permission=scan?'':'<button id=officePrivacy>联网与权限</button>'
  toolView(title,!rows?'<div class=emptyPane><b>'+(scan?'离线文字与表格识别':'选择文件，逐项指定输出格式')+'</b><p>'+info+'</p><div class=row><button id=addSources class=go>添加文件</button>'+permission+'</div></div>':
   '<div class=spread><div class=row><button id=addSources>添加文件</button><b>'+list.length+' 份文件</b></div><label>批量设置 '+selector('targetAll',{'':'对支持的文件应用…',...choices(types)},'')+'</label></div>'+
   '<div class=bookScroll><table><thead><tr><th>#</th><th>文件</th><th>来源</th><th>转换为</th><th>操作</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
   '<div class=sheetOptions><label>转 Word '+selector('wordMode',{auto:'智能推荐',layout:'排版优先',edit:'编辑优先'},mode)+'</label><label>跨页表格 '+selector('tableMode',{auto:'智能判断',page:'逐页分表',one:'合并到一张表'},tables)+'</label>'+
   (!scan?'<label><input type=checkbox id=mergeImgs '+(merged?'checked':'')+'>图片合成一份 PDF</label><label><input type=checkbox id=preferMs '+(ms?'checked':'')+'>用微软 Office 导出办公文件</label>':'')+'</div>'+
   (scan?hint2(pictureHint):'<div class=spread>'+hint2('默认调用本机 WPS 导出办公文件，外部软件可能联网。CSV 只保留数据。')+permission+'</div>')+
   '<div class="spread sheetFoot"><div class=row><button id=destConvert>输出位置</button><span class=path>'+esc(out||'各原件旁 / 已转换')+'</span></div><button id=startConvert class=go>开始'+title+'</button></div>')
  on('addSources',async()=>add(await call('pickOffice')))
  modal.querySelector('.suite').receive=add
  if(!scan)on('officePrivacy',async()=>officePermission(await call('officePolicy'),show))
  if(!list.length)return
  all('.raise').forEach((b,i)=>b.onclick=()=>{[list[i-1],list[i]]=[list[i],list[i-1]];show()})
  all('.omit').forEach((b,i)=>b.onclick=()=>{list.splice(i,1);show()})
  list.forEach((x,i)=>$('fmt'+i).onchange=e=>x.fmt=e.target.value)
  $('targetAll').onchange=e=>{for(const x of list)if(targets(x.file,scan).includes(e.target.value))x.fmt=e.target.value;show()}
  $('wordMode').onchange=e=>mode=e.target.value
  $('tableMode').onchange=e=>tables=e.target.value
  if(!scan){
   $('mergeImgs').onchange=e=>merged=e.target.checked
   $('preferMs').onchange=e=>ms=e.target.checked
  }
  on('destConvert',async()=>{out=await call('folder')||out;show()})
  on('startConvert',async()=>{
   const group=merged?list.filter(x=>x.fmt==='pdf'&&sourceImage(x.file)).map(x=>x.file):[]
   const jobs=list.filter(x=>group.indexOf(x.file)<=0).map(x=>({...x,out,mode,tables,ms,forceOCR:scan,group:group[0]===x.file?group:null}))
   if(jobs.some(externalJob)){
    const policy=await call('officePolicy')
    if(policy==='ask')return officePermission(policy,show,()=>processFiles(jobs,show))
    if(policy==='deny'&&jobs.every(externalJob))return officePermission(policy,show)
   }
   processFiles(jobs,show)
  })
 }
 add(initial)
}
async function processFiles(jobs,again){
 let halt=false,results=jobs.map(job=>({job}))
 async function run(){
  halt=false
  toolView('正在本地处理','<div class=spread><strong id=runningFile></strong><button id=haltFiles>当前文件完成后停止</button></div><progress id=fileProgress max="'+jobs.length+'" value=0></progress>'+hint2('处理期间请保持原文件和输出位置可用。'))
  on('haltFiles',()=>{halt=true;$('haltFiles').disabled=true})
  for(let [i,r] of results.entries()){
   if(halt)break
   if(!r.done){
    $('runningFile').textContent=(i+1)+' / '+jobs.length+'　'+nameOf(r.job.file)
    try{Object.assign(r,await officeJob('officeConvert',r.job))}
    catch(e){r.error=e.message}
    r.done=true
   }
   $('fileProgress').value=i+1
  }
  summary()
 }
 function summary(){
  const files=results.flatMap(r=>r.paths||[]),pdfs=files.filter(p=>extension(p)==='pdf'),books=files.filter(p=>extension(p)==='xlsx')
  const rows=results.map((r,i)=>'<tr><td class=converterFile>'+esc(r.job.group?.map(nameOf).join('、')||nameOf(r.job.file))+'</td><td>'+esc(names2[r.job.fmt]||pdfOptions[r.job.fmt])+'</td><td class=converterFile>'+(r.paths?'<b class=good>完成 · '+r.paths.length+' 个文件</b><div>'+esc(r.paths[0])+'</div><span class=notice>'+esc(r.warnings.join(' · '))+'</span>':esc(r.error||'未处理'))+'</td><td>'+(r.paths?'<button class=tiny data-locate='+i+'>打开位置</button>':'')+'</td></tr>').join('')
  toolView('处理结果 · '+files.length+' 个输出文件','<div class=bookScroll><table><thead><tr><th>来源</th><th>操作</th><th>结果与提示</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div><div class=tools><button id=againOffice>返回设置</button><button id=officeReport>导出清单</button>'+
   (results.some(r=>!r.done)?'<button id=resumeFiles>继续未处理项</button>':'')+
   (results.some(r=>r.error)?'<button id=retryFiles>重试失败项</button>':'')+
   (books.length?'<button class=light id=openSheetTools>提取表格图片</button>':'')+
   (pdfs.length?'<button class=go id=toStamp>进入盖章 · '+pdfs.length+' 份 PDF</button>':'')+'</div>')
  on('againOffice',again)
  if($('resumeFiles'))on('resumeFiles',run)
  if($('retryFiles'))on('retryFiles',()=>{results=results.map(r=>r.error?{job:r.job}:r);run()})
  on('officeReport',()=>call('csv',[['源文件','操作','结果','输出位置','说明'],...results.flatMap(r=>(r.paths||['']).map(p=>[r.job.file,r.job.fmt,r.paths?'成功':r.done?'失败':'未处理',p,r.error||r.warnings?.join(' / ')||'']))]))
  all('[data-locate]').forEach(b=>b.onclick=()=>call('locate',results[b.dataset.locate].paths[0]))
  if(books.length)on('openSheetTools',()=>currentTool==='stampTools'?sheetTools(books):switchTool('excelTools',books))
  if(pdfs.length)on('toStamp',async()=>{if(currentTool==='stampTools')modal.close();else switchTool('stampTools');await load(pdfs)})
 }
 await run()
}
window.officeDrop=paths=>{
 if(paths.some(p=>/^(doc|docx|xls|xlsx|csv|ofd)$/.test(extension(p)))){
  switchTool('convertTools')
  const receive=modal.querySelector('.suite')?.receive
  if(receive)receive(paths)
  else note('请先返回转换设置再添加文件')
  return true
 }
 return false
}
