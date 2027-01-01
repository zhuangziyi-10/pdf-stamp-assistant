'use strict'
async function officeJob(op,args){
 if(busy)throw Error('正在处理')
 busy=true
 const btn=$('close')
 const pane=modal.querySelector('.suite')
 if(pane&&!$('haltFiles'))pane.inert=true
 if(btn)btn.disabled=true
 try{
  await call(op,args)
  for(;;){
   await new Promise(ok=>setTimeout(ok,70))
   const res=await call('jobStatus')
   if(res.done)return res.value
  }
 }finally{busy=false;if(btn)btn.disabled=false;if(pane)pane.inert=false}
}
const colText=n=>n?colText(Math.floor((n-1)/26))+String.fromCharCode(65+(n-1)%26):''
function sheetTools(initial=[]){
 const state={insert:false,all:false,sheets:[],out:'',folder:'',prefix:'',suffix:'',sep:'_',ext:'',floating:false}
 const pageBox=(title,body)=>view(title,'<div class=suite>'+body+'</div>')
 const pick=async field=>{const path=await call('folder');if(path){state[field]=path;setup()}}
 const fileInfo=x=>'<div class=sheetFile title="'+esc(x.file)+'"><small>'+esc(nameOf(x.file))+'</small><b>'+esc(x.title)+'</b></div>'
 const options=(x,chosen,limit=0)=>Array.from({length:Math.max(limit,...Object.keys(x.columns),1)},(_,i)=>'<option value="'+(i+1)+'" '+(i+1===+chosen?'selected':'')+'>'+colText(i+1)+' '+esc((x.columns[i+1]||'').slice(0,24))+'</option>').join('')
 function fieldList(x){
  return x.fields.map((f,k)=>'<div class=ruleField><select aria-label="命名列" data-field='+k+'>'+options(x,f)+'</select><button class=tiny data-del='+k+' title="移除命名列">−</button></div>').join('')+'<button class=tiny data-add>＋ 添加列</button>'
 }
 async function loadBooks(paths){
  if(!paths?.length)return
  const info=await officeJob('sheetInfo',paths)
  state.errors=info.filter(x=>x.error).map(x=>nameOf(x.file)+' · '+x.error)
  state.sheets=info.filter(x=>!x.error).map((x,uid)=>({...x,uid,fields:[],enabled:true,pic:'',start:Math.max(...Object.keys(x.columns),0)+1}))
  setup()
 }
 function setup(){
  const add=state.insert,rows=state.sheets
  const body=rows.map(x=>'<tr><td><input aria-label="选择工作表" class=sheetCheck type=checkbox '+(x.enabled?'checked':'')+'></td><td>'+fileInfo(x)+(x.detected?'':'<small class=notice>请核对编号列</small>')+'</td>'+
    '<td><input type=number min=0 max=1048575 value="'+x.header+'"></td><td><select class=key>'+options(x,x.key)+'</select></td>'+
    (add?'<td><select class=start>'+options(x,x.start,x.start+12)+'</select></td>':'<td><select class=pic><option value="">所有图片列</option>'+options(x,x.pic)+'</select></td><td><div class=ruleField>编号 '+colText(x.key)+'</div>'+fieldList(x)+'</td>')+'</tr>').join('')
  pageBox('Excel 图片助手','<div class=segment><button id=extractMode aria-pressed="'+!add+'">按编号提取</button><button id=insertMode aria-pressed="'+add+'">按编号插入</button></div>'+
   '<div class=notice>'+esc((state.errors||[]).join(' · '))+'</div>'+
   (!rows.length?'<div class=emptyPane><b>'+(add?'按图片文件名匹配商品编号':'把工作簿里的图片按商品编号导出')+'</b><p>支持同时选择多份 XLSX 工作簿<br>可逐表核对编号和图片位置，预览确认后才写入文件</p><button class=go id=pickBooks>选择 Excel 文件</button></div>':
   '<div class=spread><div class=row><button id=pickBooks>重选文件</button><strong>'+rows.length+' 张工作表</strong></div><label><input id=allRows type=checkbox '+(state.all?'checked':'')+'>包含隐藏及筛选掉的行</label></div>'+
   '<div class=bookScroll><table><thead><tr><th></th><th>文件 / 工作表</th><th>表头行</th><th>编号列</th>'+(add?'<th>起始列</th>':'<th>图片范围</th><th>文件名顺序</th>')+'</tr></thead><tbody>'+body+'</tbody></table></div>'+
   '<div class=sheetOptions>'+(add?
   '<button id=sourceFolder>选择图片文件夹</button><span class=path>'+esc(state.folder||'未选择')+'</span><label>插入方式<select id=imgMode><option>WPS 单元格嵌入</option><option '+(state.floating?'selected':'')+'>兼容浮动图</option></select></label><small>高清压缩，保持行高列宽，遇到已有内容向右顺延。</small>':
   ['prefix','sep','suffix'].map((key,i)=>'<label>'+['前缀','分隔符','后缀'][i]+'<input type=text id="'+key+'" value="'+esc(state[key])+'"></label>').join('')+
   '<label>格式<select id=imgExt><option value="">保留原图</option><option value=jpg>JPG</option><option value=png>PNG</option></select></label>')+'</div>'+
   '<div class="spread sheetFoot"><div class=row><button id=outputDir>输出位置</button><span class=path>'+esc(state.out||'原件旁 / '+(add?'已插图':'已提取图片'))+'</span></div><button class=go id=previewSheets>预览匹配结果 →</button></div>'))
  on('pickBooks',async()=>loadBooks(await call('pickBooks')))
  modal.querySelector('.suite').receive=paths=>paths.every(p=>/\.xlsx$/i.test(p))?loadBooks(paths):note('请拖入 XLSX 工作簿')
  for(const [idx,id] of ['extractMode','insertMode'].entries())on(id,()=>{if(!busy){state.insert=!!idx;setup()}})
  if(!rows.length)return
  on('outputDir',()=>pick('out'))
  $('allRows').onchange=e=>state.all=e.target.checked
  if(add){
   on('sourceFolder',()=>pick('folder'))
   $('imgMode').onchange=e=>state.floating=!!e.target.selectedIndex
  }else{
   for(const k of ['prefix','sep','suffix'])$(k).oninput=e=>state[k]=e.target.value
   $('imgExt').value=state.ext;$('imgExt').onchange=e=>state.ext=e.target.value
  }
  all('.suite tbody tr').forEach((row,i)=>{
   const x=rows[i],q=s=>row.querySelector(s)
   q('.sheetCheck').onchange=e=>x.enabled=e.target.checked
   q('input[type=number]').onchange=e=>x.header=Math.max(0,Math.floor(+e.target.value))
   q('.key').onchange=e=>{x.key=+e.target.value;setup()}
   if(add){q('.start').onchange=e=>x.start=+e.target.value;return}
   q('.pic').onchange=e=>x.pic=e.target.value
   q('[data-add]').onclick=()=>{x.fields.push(+Object.keys(x.columns).find(n=>+n!==x.key&&!x.fields.includes(+n))||1);setup()}
   row.querySelectorAll('[data-field]').forEach(el=>el.onchange=e=>x.fields[+el.dataset.field]=+e.target.value)
   row.querySelectorAll('[data-del]').forEach(el=>el.onclick=()=>{x.fields.splice(+el.dataset.del,1);setup()})
  })
  on('previewSheets',async()=>{
   if(add&&!state.folder)return note('请先选择图片文件夹')
   const sheets=rows.filter(x=>x.enabled).map(x=>({...x,fields:[x.key,...x.fields]}))
   if(!sheets.length)return note('请选择工作表')
   $('previewSheets').textContent='正在匹配…'
   try{review(await officeJob('sheetPreview',{...state,sheets}))}
   finally{if($('previewSheets'))$('previewSheets').textContent='预览匹配结果 →'}
  })
 }
 function review({items,warnings,codes}){
  const add=state.insert
  let data=items.map(x=>({...x,take:!!x.thumb,confirmed:false,corrected:false}))
  const count=()=>{$('numImages').textContent='已选 '+data.filter(x=>x.take).length+' / '+items.length+' 张';$('saveSheets').disabled=!data.some(x=>x.take)}
  const list=data.map(x=>'<tr><td><input type=checkbox class=take '+(x.take?'checked':'disabled')+'></td><td>'+(x.thumb?'<img class=miniPhoto src="'+x.thumb+'">':'—')+'</td><td>'+fileInfo(x)+'</td>'+
   '<td>'+(add?esc(x.dest):'<input class=correctRow type=number min=1 value="'+x.row+'">')+'</td><td class=code>'+esc(x.code)+'</td>'+
   '<td>'+(add?esc(x.name):'<input class=reviewName value="'+esc(x.name)+'">')+'</td><td class=reviewStatus>'+(x.issue?'<span class=notice>'+esc(x.issue)+'</span>'+(x.take?'<label><input type=checkbox class=verified>已核对</label>':''):'<span class=good>正常</span>')+'</td></tr>').join('')
  pageBox(add?'确认插入位置':'确认图片与编号','<div class=notice>'+esc(warnings.join(' · '))+'</div><div class=spread><b id=numImages></b><small>'+(add?'只写入新副本，不修改原表':'改行号可重新匹配编号。空编号未补填时将存入异常图片目录。')+'</small></div>'+
   '<div class=bookScroll><table><thead><tr><th><input type=checkbox id=takeAll checked></th><th>图片</th><th>来源</th><th>'+(add?'写入格':'行号')+'</th><th>编号</th><th>'+(add?'图片文件':'导出文件名')+'</th><th>状态</th></tr></thead><tbody>'+list+'</tbody></table></div>'+
   '<div class="spread sheetFoot"><button id=goSetup>返回设置</button><button class=go id=saveSheets>确认'+(add?'插入':'导出')+'</button></div>')
  count()
  all('.suite tbody tr').forEach((tr,i)=>{
   const x=data[i],q=s=>tr.querySelector(s)
   q('.take').onchange=e=>{x.take=e.target.checked;count()}
   if(q('.verified'))q('.verified').onchange=e=>x.confirmed=e.target.checked
   if(add)return
   q('.reviewName').oninput=e=>{x.name=e.target.value;x.corrected=true}
   q('.correctRow').onchange=e=>{
    const [code,joined]=codes[x.uid][+e.target.value]||[]
    if(!code){e.target.value=x.row;return note('该行无可用编号，请检查行号或直接编辑文件名')}
    x.row=+e.target.value;x.code=code;q('.code').textContent=code
    x.name=state.prefix+joined+state.suffix+'.'+x.name.split('.').pop();x.corrected=true;q('.reviewName').value=x.name
   }
  })
  $('takeAll').onchange=e=>{all('.take').forEach((el,i)=>{if(!el.disabled)el.checked=data[i].take=e.target.checked});count()}
  on('goSetup',()=>{if(!busy)setup()})
  on('saveSheets',async()=>{
   const chosen=data.filter(x=>x.take)
   if(chosen.some(x=>x.issue&&!x.confirmed))return note('请逐项核对异常记录，或取消勾选')
   if(!add){
    const keys=chosen.map(x=>[x.file,x.title,x.name.trim().toLowerCase()].join('\u001f'))
    if(new Set(keys).size!==keys.length&&!$('confirmSame')){
     $('err').innerHTML='同一张表内有重名图片。可修改导出文件名，或 <button class=tiny id=confirmSame>保留全部并按顺序编号</button>'
     on('confirmSame',()=>{$('confirmSame').dataset.agree='yes';$('saveSheets').click()})
     return
    }
    if($('confirmSame')&&$('confirmSame').dataset.agree!=='yes'&&new Set(keys).size!==keys.length)return
   }
   if(!add&&chosen.some(x=>!x.name.trim()))return note('请填写导出文件名')
   const results=await officeJob('sheetExport',{out:state.out,floating:state.floating,items:chosen.map(({id,name,corrected})=>({id,name,corrected}))})
   const done=results.filter(x=>x.path)
   pageBox('处理结果','<h3>完成 '+done.reduce((a,x)=>a+x.count,0)+' 张图片</h3><div class=bookScroll>'+results.map(x=>x.error?'<p class=notice>'+esc(x.error)+'</p>':'<p class=path>'+esc(x.path)+'</p>').join('')+'</div><div class=tools><button id=another>继续处理</button>'+(done.length?'<button class=go id=showFolder>打开导出位置</button>':'')+'</div>')
   on('another',setup);if(done.length)on('showFolder',()=>call('locate',done[0].path))
  })
 }
 setup()
 if(initial.length)loadBooks(initial)
}
let currentTool='stampTools'
const toolPages=new Map()
function highlightTool(id){
 currentTool=id
 for(const b of all('.officeNav button')){
  if(b.id===id)b.setAttribute('aria-current','page')
  else b.removeAttribute('aria-current')
 }
 $('inkdesk').classList.toggle('toolActive',id!=='stampTools')
}
function switchTool(id,initial){
 if(currentTool===id||busy||loading||preparing||drag||modal.matches(':modal'))return
 if(currentTool!=='stampTools'&&modal.open){
  const content=document.createDocumentFragment()
  const top=modal.scrollTop
  content.append(...modal.childNodes)
  toolPages.set(currentTool,{content,top})
 }
 highlightTool(id)
 if(id==='stampTools'){
  modal.close()
  return
 }
 const cached=toolPages.get(id)
 toolPages.delete(id)
 if(cached&&!initial){
  modal.replaceChildren(cached.content)
  if(!modal.open)modal.show()
  modal.scrollTop=cached.top
 }else if(id==='excelTools')sheetTools(initial)
 else if(id==='pdfTools')pdfPanel()
 else converter([],id==='scanTools')
}
for(const b of all('.officeNav button'))on(b.id,()=>switchTool(b.id))
modal.addEventListener('close',()=>{if(!modal.open)highlightTool('stampTools')})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&currentTool!=='stampTools'&&!busy){
  e.preventDefault();switchTool('stampTools')
 }
})
