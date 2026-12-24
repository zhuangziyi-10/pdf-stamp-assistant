'use strict'
let common=null,loading=false,imageSerial=0,zoomTimer,refreshPointer=0
const visibleMark=o=>!!o&&(!doc||pages(o,doc.pages.length).includes(pg))
function listFor(d){
 return d===doc?marks:d.custom||(active?common:marks)
}
function jobKey(list){
 return JSON.stringify([digital,digital?cert:'',list.map(o=>[o.imageKey,o.w,o.h,o.x,o.y,o.right,o.bottom,o.r,o.a,o.pg,o.scope,o.range])])
}
function needsSave(){
 if(!doc)return !!marks.length
 let sharedKey
 return docs.some(d=>{
  if(d.error||d.included===false&&!d.custom&&d!==doc)return false
  const list=listFor(d)
  if(!list.length)return false
  const key=d.custom||d===active?jobKey(list):(sharedKey??=jobKey(list))
  return key!==d.saved
 })
}
function closeState(){
 if(busy||loading||preparing)return 'busy'
 return needsSave()||modal.querySelector('.inkdesk')||drag?.moved?'dirty':'clean'
}
function updateDirty(){$('dirty').hidden=!needsSave()}
function discardDialog(title,body,label){
 return new Promise(resolve=>{
  view(title,'<p>'+esc(body)+'</p><div class=toolbarend><button id=discard class=danger>'+esc(label)+'</button></div>')
  const cancel=()=>{
   if(modal.open)return
   modal.removeEventListener('close',cancel)
   resolve(false)
  }
  modal.addEventListener('close',cancel)
  for(const id of ['discard','close'])on(id,()=>{
   modal.removeEventListener('close',cancel)
   modal.close()
   resolve(id==='discard')
  })
 })
}
on('commonMode',async()=>{
 if(!active||!await discardDialog('恢复通用设置','这份文件的单独调整将被通用印章和位置替换。','恢复通用'))return
 const d=active
 delete d.custom;marks=common;common=null;active=null
 await switchDoc(d,false,pg)
})
function showRail(seals){
 $('pagePanel').hidden=seals;$('sealPanel').hidden=!seals
 $('pagesTab').setAttribute('aria-pressed',!seals)
 $('sealsTab').setAttribute('aria-pressed',seals)
 if(seals)renderSealList()
}
on('pagesTab',()=>showRail(false));on('sealsTab',()=>showRail(true))
function renderSealList(){
 const panel=$('sealPanel')
 if(panel.hidden){panel.replaceChildren();return}
 panel.innerHTML=marks.length?'':'<p class=sub>暂无印章</p>'
 marks.forEach((o,i)=>{
  const pp=doc?pages(o,doc.pages.length):[0],valid=!doc||pp.every(j=>doc.pages[j])
  const title=!valid?'页码无效':o.scope==='seam'?'骑缝 · 全部页':o.scope==='all'?'全部页面':'第 '+pp.map(n=>n+1).join('、')+' 页'
  const btn=document.createElement('button')
  btn.className='sealItem';btn.setAttribute('aria-pressed',i===sel)
  btn.title=title+' · '+o.name
  btn.innerHTML='<img class=check><strong>'+esc(o.name)+'</strong><span>'+esc(title)+'</span><small>'+fix(o.w)+' × '+fix(o.h)+' mm</small>'+(o.pinned?'<b>已锁定</b>':'')
  btn.firstChild.src=o.src
  btn.onclick=async()=>{
   if(!doc){sel=i;sync();return}
   if(!valid){
    if(!await discardDialog('印章页码无效','原页码有误或超出了这份文件的范围。可以将此章改放到当前页。'+(o.pinned?'改放后仍保持锁定。':''),'改放到第 '+(pg+1)+' 页'))return
    remember();Object.assign(o,{scope:'one',pg})
   }
   sel=i;const pageNo=valid&&!pp.includes(pg)?pp[0]:pg
   if(pageNo!==pg)await page(pageNo,i);else sync()
   $('marks').querySelector('.active')?.scrollIntoView({block:'nearest',inline:'nearest'})
  }
  panel.append(btn)
 })
}
function updateTools(){
 const o=m(),locked=!!o?.pinned,none=!o,seam=o?.scope==='seam'
 $('pin').disabled=none;$('pin').textContent=locked?'解锁印章':'锁定印章'
 $('pin').classList.toggle('light',locked)
 for(const id of ['cut','remove','scope','a','r','range','right','bottom','sizes','vx','vy','vw','vh','centerX','centerY','resetSize']){
  $(id).disabled=none||locked||seam&&['r','vx','right','centerX'].includes(id)||!doc&&id.startsWith('center')
 }
 $('commonMode').hidden=!active
 $('modeLabel').textContent=!doc?'未打开文件':active?'仅调整此文件':docs.length>1?'通用设置 · '+docs.length+' 份文件':'单份文件'
 $('modeLabel').className=active?'good':''
 $('paperSize').textContent=doc?doc.pages[pg].map(fix).join(' × ')+' mm':''
 $('zoomPct').textContent=Math.round(zoom*100)+'%'
 for(const id of ['zoomPct','guides','snap','fit','plus','minus','loc'])$(id).disabled=!doc
 $('guides').checked=prefs.guides!==false;$('snap').checked=prefs.snap!==false
 renderSealList();updateDirty()
}
for(const id of ['guides','snap'])$(id).onchange=async()=>{prefs[id]=$(id).checked;await pref()}
on('pin',()=>{if(m()){remember();m().pinned=!m().pinned;sync()}})
for(const [id,k,z,index,anchor] of [['centerX','x','w',0,'right'],['centerY','y','h',1,'bottom']]){
 on(id,()=>{
  if(!doc||!m()||m().pinned)return
  remember();m()[k]=fix((doc.pages[pg][index]-m()[z])/2);sync()
 })
}
on('resetSize',()=>{
 const o=m()
 if(!o||o.pinned)return
 remember();o.w=o.initialW||40;o.h=o.initialH||40;sync()
})
const menu=$('contextMenu')
function hideMenu(){menu.hidden=true}
function openSealMenu(e){
 e.preventDefault();e.stopPropagation()
 if(busy||drag||modal.open)return
 sel=+e.currentTarget.dataset.i;sync()
 if(!m())return
 menu.replaceChildren()
 for(const id of ['pin','copy','centerX','centerY','resetSize','cut','remove']){
  const btn=document.createElement('button')
  btn.textContent=$(id).textContent;btn.disabled=$(id).disabled
  if(id==='remove')btn.className='danger'
  btn.onclick=()=>{hideMenu();$(id).click()}
  menu.append(btn)
 }
 menu.hidden=false
 menu.style.left=clamp(e.clientX,4,innerWidth-menu.offsetWidth-6)+'px'
 menu.style.top=clamp(e.clientY,4,innerHeight-menu.offsetHeight-6)+'px'
}
document.addEventListener('pointerdown',e=>{if(!menu.contains(e.target))hideMenu()},true)
document.addEventListener('scroll',hideMenu,true)
window.addEventListener('blur',hideMenu)
function axisMove(value,limit,size,scale,free){
 const lo=size/2,hi=limit-lo
 if(lo>=hi)return limit/2
 const v=clamp(value,lo,hi)
 if(free||!$('snap').checked)return v
 const targets=[lo,limit/2,hi].sort((a,b)=>Math.abs(a-v)-Math.abs(b-v))
 return Math.abs(targets[0]-v)<=Math.min(3,6*scale)?targets[0]:v
}
function paintGuides(x,y,w,h,W,H,v){
 if(!$('guides').checked)return
 const seam=v.seam,actualW=seam?w/seam[1]:w
 const rad=v.r*Math.PI/180,c=Math.abs(Math.cos(rad)),s=Math.abs(Math.sin(rad))
 const dx=(actualW*c+h*s-actualW)/2,dy=(actualW*s+h*c-h)/2
 const margins=[x-dx,W-x-actualW-dx,y-dy,H-y-h-dy].map(n=>Math.abs(n)<.005?0:fix(n))
 $('rulers').hidden=false
 $('vertical').classList.toggle('aligned',Math.abs(x+actualW/2-W/2)<.02)
 $('horizontal').classList.toggle('aligned',Math.abs(y+h/2-H/2)<.02)
 $('distance').textContent=['左','右','上','下'].map((k,i)=>k+' '+margins[i]).join('　')+' mm'
 $('distance').style.top=y<H*.33?'auto':'6px'
 $('distance').style.bottom=y<H*.33?'6px':'auto'
}
function setZoom(value,x,y){
 if(!doc||drag)return
 const desk=$('desk'),r=desk.getBoundingClientRect(),paper=$('paper')
 x??=r.left+desk.clientWidth/2;y??=r.top+desk.clientHeight/2
 const before=paper.getBoundingClientRect(),dx=(x-before.left)/before.width,dy=(y-before.top)/before.height
 zoom=clamp(value,.5,6);resize()
 const after=paper.getBoundingClientRect()
 desk.scrollLeft+=after.left+dx*after.width-x;desk.scrollTop+=after.top+dy*after.height-y
 $('zoomPct').textContent=Math.round(zoom*100)+'%'
 clearTimeout(zoomTimer)
 const d=doc,i=pg
 zoomTimer=setTimeout(()=>{if(doc===d&&i===pg&&!drag)page(pg)},160)
}
$('desk').addEventListener('wheel',e=>{
 if(!e.ctrlKey)return
 e.preventDefault()
 if(e.deltaY)setZoom(zoom*Math.pow(1.15,-Math.sign(e.deltaY)),e.clientX,e.clientY)
},{passive:false})
$('paper').addEventListener('pointermove',e=>{
 if(!doc)return
 cancelAnimationFrame(refreshPointer)
 refreshPointer=requestAnimationFrame(()=>{
  const r=$('paper').getBoundingClientRect(),[W,H]=doc.pages[pg]
  const x=clamp((e.clientX-r.left)*W/r.width,0,W),y=clamp((e.clientY-r.top)*H/r.height,0,H)
  $('position').textContent='X '+x.toFixed(1)+'　Y '+y.toFixed(1)+' mm'
 })
})
$('paper').onpointerleave=()=>{cancelAnimationFrame(refreshPointer);$('position').textContent='X —　Y — mm'}
async function showLogs(){
 const logs=await call('logs')||[]
 view('本地操作记录','<div class="spread"><small>最多保留最近 500 条，含文件名和印章名。记录保存在本机，未加密，不含印章图片。</small><button id=clearLog class=danger>清空记录</button></div>'+
 '<label><input id=logEnabled type=checkbox '+(prefs.record!==false?'checked':'')+'> 记录后续导出结果</label>'+
 '<table class=logTable><thead><tr><th>时间</th><th>文件名</th><th>印章名称</th><th>目标页</th><th>结果</th></tr></thead><tbody>'+
 logs.map(row=>'<tr>'+row.map(field=>'<td>'+esc(field)+'</td>').join('')+'</tr>').join('')+'</tbody></table>'+(!logs.length?'<p class=sub>暂无记录</p>':''))
 $('logEnabled').onchange=async e=>{prefs.record=e.target.checked;await pref()}
 $('clearLog').disabled=!logs.length
 on('clearLog',()=>{
  view('清空本地记录？','<p>清空后无法恢复。已导出的文件和印章库保持不变。</p><div class=tools><button id=cancelClear>取消</button><button class=danger id=confirmClear>确认清空</button></div>')
  on('cancelClear',showLogs)
  on('confirmClear',async()=>{await call('clearLog');showLogs()})
 })
}
on('history',showLogs)
