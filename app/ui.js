'use strict'
const $=id=>document.getElementById(id), modal=$('modal'), all=q=>[...document.querySelectorAll(q)]
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const fix=n=>Math.round(n*100)/100, clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
const clone=x=>structuredClone(x), nameOf=p=>p.split(/[\\/]/).pop()
let api,docs=[],doc,pg=0,marks=[],sel=-1,zoom=1,active,prefs={},cert='',digital=false,drag,undo=[],redo=[],timer,version=0,frame=0,busy=false,stop=false,queue=[],dest='',lastActivity=Date.now(),library=[],pending=false
const call=(op,a=null)=>new Promise((ok,no)=>api.call(JSON.stringify([op,a]),r=>{let v=JSON.parse(r);v.error?no(Error(v.error)):ok(v.v)}))
function msg(t){$('msg').textContent=t}
function note(t){msg(t);if(modal.open){$('err').textContent=t;return}$('toast').hidden=false;$('toast').textContent=t;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,3300)}
window.onunhandledrejection=e=>note(e.reason.message)
window.onerror=(m,s,l)=>{msg(m+' '+l);window.testResult=m+' '+l}
function on(id,fn){$(id).onclick=fn}
function view(title,body){
 if(body.startsWith('<div class=suite>')&&currentTool!=='stampTools'){
  const help={convertTools:'选择来源文件，确认输出格式，另存为新副本。',excelTools:'按编号提取或回填图片，先预览匹配结果。',pdfTools:'管理页面、提取图片，或添加水印与页码。',scanTools:'在本机识别文字与表格，导出后核对关键字段。'}
  modal.innerHTML='<div class="spread pageHead"><div class=pageHeading><h2>'+title+'</h2><p class=pageHint>'+help[currentTool]+'</p></div><button id="close">返回盖章</button></div><div class=error id=err></div>'+body
  if(!modal.open)modal.show()
  modal.scrollTop=0
  on('close',()=>switchTool('stampTools'))
  return
 }
 modal.innerHTML='<div class="spread"><h2>'+title+'</h2><button id="close">返回编辑</button></div><div class=error id=err></div>'+body
 if(!modal.open)modal.showModal()
 on('close',()=>{if(!busy)modal.close()})
}
modal.oncancel=e=>{if(busy)e.preventDefault()}
const pref=()=>call('prefs',prefs)
const m=()=>marks[sel]
function snapshot(){return {marks:marks.map(a=>({...a})),sel}}
function remember(){undo.push(snapshot());if(undo.length>45)undo.shift();redo=[]}
function historyMove(a,b){if(!a.length)return;b.push(snapshot());let s=a.pop();marks=s.marks;sel=s.sel;sync()}
on('undo',()=>historyMove(undo,redo));on('redo',()=>historyMove(redo,undo))
function sizeList(){
 $('sizes').innerHTML='<option value="">常用尺寸</option>'+[...new Set(['38,38','40,40','42,42',...(prefs.sizes||[])])].map(v=>'<option value="'+esc(v)+'">'+esc(v.replace(',',' × '))+'</option>').join('')
}
function changeDim(k,v){
 let o=m();if(!o||o.pinned||!Number.isFinite(v))return
 if(k==='w'||k==='h'){
  const old=o[k];o[k]=clamp(v,1,1000)
  if($('ratio').checked){let z=k==='w'?'h':'w';o[z]=fix(o[z]*o[k]/old)}
 }else o[k]=fix(v)
}
for(let k of ['w','h','x','y']){
 $('fields').insertAdjacentHTML('beforeend','<label class=field><span id="l'+k+'"></span><span class=num><input type=number step=0.1 id="v'+k+'">mm</span></label>')
 $('v'+k).onchange=e=>{remember();changeDim(k,e.target.valueAsNumber);sync()}
}
for(let k of ['a','r']){
 const range=$(k)
 let target=null,raf=0
 function paintValue(){
  raf=0
  if(!target||target!==m())return
  const el=$('marks').querySelector('.onpaper.active')
  if(k==='a'){
   $('opacity').textContent=target.a+'%'
   if(el)el.firstChild.style.opacity=target.a/100
  }else{
   $('angle').textContent=target.r+'°'
   if(el)el.style.transform='rotate('+target.r+'deg)'
  }
 }
 range.oninput=()=>{
  if(!m()||m().pinned||drag)return
  if(target!==m()){remember();target=m()}
  target[k]=+range.value
  if(!raf)raf=requestAnimationFrame(paintValue)
 }
 range.onchange=range.onpointercancel=range.onblur=()=>{
  if(!target)return
  if(raf){cancelAnimationFrame(raf);paintValue()}
  target=null;updateDirty();renderSealList()
  $('undo').disabled=!undo.length;$('redo').disabled=!redo.length
 }
}
on('saveSize',async()=>{if(!m())return; (prefs.sizes??=[]).push(m().w+','+m().h);await pref();sizeList();note('已保存常用尺寸')})
$('sizes').onchange=e=>{if(m()&&!m().pinned&&e.target.value){remember();[m().w,m().h]=e.target.value.split(',').map(Number);sync();e.target.value=''}}
function pages(o,n){
 switch(o.scope){
 case 'one':return [o.pg]
 case 'last':return [n-1]
 case 'back':return [/^[1-9]\d*$/.test(o.range)?n-Number(o.range):-1]
 case 'all':case 'seam':return Array.from({length:n},(_,i)=>i)
 default:
 let a=new Set()
 for(let token of o.range.replaceAll('，',',').split(',')){
 let v=token.trim().match(/^(\d+)(?:\s*-\s*(\d+))?$/)
 if(!v||+v[1]<1||+(v[2]||v[1])>n||+(v[2]||v[1])<+v[1])return [-1]
 for(let i=+v[1];i<=+(v[2]||v[1]);i++)a.add(i-1)
 }return [...a]
 }
}
function rect(o,d,i){
 let [W,H]=d.pages[i],n=d.pages.length
 let x=o.right?W-o.w-o.x:o.x,y=o.bottom?H-o.h-o.y:o.y
 if(o.scope==='seam')return {...o,x:W-o.w/n,y,page:i,seam:[i,n],r:0}
 return {...o,x,y,page:i}
}
function draw(){
 const layer=$('marks')
 if(!doc){layer.replaceChildren();return}
 const [W,H]=doc.pages[pg],remaining=new Map([...layer.children].map(el=>[+el.dataset.i,el]))
 marks.forEach((o,i)=>{
  if(!pages(o,doc.pages.length).includes(pg))return
  const v=rect(o,doc,pg),n=v.seam?v.seam[1]:1
  let el=remaining.get(i)
  if(!el){
   el=document.createElement('button')
   el.dataset.i=i
   el.innerHTML='<img draggable=false><b></b><b></b><b></b><b></b>'
   el.onpointerdown=beginMove
   el.oncontextmenu=openSealMenu
   layer.insertBefore(el,[...layer.children].find(c=>+c.dataset.i>i)||null)
  }
  remaining.delete(i)
  el.className='onpaper'+(sel===i?' active':'')+(v.seam?' seam':'')+(o.pinned?' pinned':'')
  Object.assign(el.style,{left:v.x/W*100+'%',top:v.y/H*100+'%',width:v.w/n/W*100+'%',height:v.h/H*100+'%',transform:'rotate('+v.r+'deg)',overflow:v.seam?'hidden':'visible'})
  let img=el.firstChild
  if(img.getAttribute('src')!==o.src)img.src=o.src
  img.style.opacity=o.a/100
  img.style.width=n*100+'%'
  img.style.transform=v.seam?'translateX('+(-pg/n*100)+'%)':''
 })
 for(const el of remaining.values())el.remove()
}
function beginMove(e){
 if(e.button===2)return openSealMenu(e)
 if(e.button!==0||drag||busy)return
 e.preventDefault();document.activeElement.blur()
 const el=e.currentTarget
 sel=+el.dataset.i
 if(!m())return
 if(m().pinned){sync();return}
 for(const other of $('marks').children)other.classList.toggle('active',el===other)
 const corner=[...el.querySelectorAll('b')].indexOf(e.target)
 const [W,H]=doc.pages[pg],box=$('paper').getBoundingClientRect()
 drag={el,id:e.pointerId,o:m(),start:rect(m(),doc,pg),W,H,sx:W/box.width,sy:H/box.height,
       x:e.clientX,y:e.clientY,dx:0,dy:0,corner,ratio:$('ratio').checked}
 if(el.hasPointerCapture(e.pointerId)||e.isTrusted)el.setPointerCapture(e.pointerId)
}
function paintMove(){
 const t=drag
 if(!t)return
 t.raf=0
 const {o,start:v,W,H,sx,sy,dx,dy,corner,ratio}=t
 let x=v.x,y=v.y,w=v.w,h=v.h
 if(corner>=0&&!v.seam){
  // Keep the opposite corner fixed, even when the stamp is rotated.
  const a=v.r*Math.PI/180,c=Math.cos(a),s=Math.sin(a)
  const ix=corner%2?1:-1,iy=corner>1?1:-1
  const u=(dx*c+dy*s)*ix,z=(dy*c-dx*s)*iy
  if(ratio){
   const scale=clamp(1+(u*w+z*h)/(w*w+h*h),1/Math.min(w,h),1000/Math.max(w,h))
   w=fix(w*scale);h=fix(h*scale)
  }else{w=fix(clamp(w+u,1,1000));h=fix(clamp(h+z,1,1000))}
  x+=(v.w-w+c*ix*(w-v.w)-s*iy*(h-v.h))/2
  y+=(v.h-h+s*ix*(w-v.w)+c*iy*(h-v.h))/2
 }else{
  const a=v.r*Math.PI/180,c=Math.abs(Math.cos(a)),s=Math.abs(Math.sin(a))
  const rw=w*c+h*s,rh=h*c+w*s
  if(!v.seam)x=axisMove(x+dx+w/2,W,rw,sx,t.free)-w/2
  y=axisMove(y+dy+h/2,H,rh,sy,t.free)-h/2
 }
 if(!v.seam)o.x=fix(o.right?W-x-w:x)
 o.y=fix(o.bottom?H-y-h:y)
 o.w=w;o.h=h
 paintGuides(x,y,w,h,W,H,v)
 const tx=(x-v.x+(w-v.w)/2)/sx,ty=(y-v.y+(h-v.h)/2)/sy
 t.el.style.transform='translate('+tx+'px,'+ty+'px) rotate('+v.r+'deg) scale('+w/v.w+','+h/v.h+')'
}
function trackMove(e){
 if(!drag||e.pointerId!==drag.id)return
 if(!drag.moved){
  if(e.clientX===drag.x&&e.clientY===drag.y)return
  remember();drag.moved=true
 }
 drag.free=e.altKey
 drag.dx=(e.clientX-drag.x)*drag.sx;drag.dy=(e.clientY-drag.y)*drag.sy
 if(!drag.raf)drag.raf=requestAnimationFrame(paintMove)
}
function finishMove(e){
 if(!drag||(e?.pointerId!=null&&e.pointerId!==drag.id))return
 if(e?.type==='pointerup')trackMove(e)
 if(drag.raf){cancelAnimationFrame(drag.raf);paintMove()}
 drag=null;$('rulers').hidden=true;sync()
}
window.onpointermove=trackMove
window.onpointerup=window.onpointercancel=window.onblur=finishMove
window.addEventListener('lostpointercapture',finishMove)
function sync(){
 if(doc&&m()&&!visibleMark(m()))sel=marks.findLastIndex(visibleMark)
 let o=m()||{},s=o.scope==='seam'
 for(let [k,l] of Object.entries({w:'宽度',h:'高度',x:o.right?'距右边':'距左边',y:o.bottom?'距下边':'距上边'})){
 $('l'+k).textContent=l;$('v'+k).value=k==='x'&&s?0:o[k]??''
 $('v'+k).disabled=!m()||k==='x'&&s
 }
 $('right').checked=!!o.right;$('bottom').checked=!!o.bottom;$('right').disabled=s
 $('r').value=s?0:o.r||0;$('r').disabled=s||!m();$('angle').textContent=$('r').value+'°'
 $('a').value=o.a||100;$('opacity').textContent=$('a').value+'%'
 $('scope').value=o.scope||'one';$('range').hidden=!['some','back'].includes(o.scope);$('range').value=o.range||''
 $('sample').hidden=!o.src;if(!o.src)$('sample').removeAttribute('src')
 else if($('sample').getAttribute('src')!==o.src)$('sample').src=o.src
 $('inkStatus').hidden=!o.src
 $('inkStatus').textContent=o.ink?.text||'未记录去底状态 · 点击抠图检查'
 $('inkStatus').className=o.ink?.warn?'inkWarn':''
 $('name').textContent=o.name||'尚未选择';$('name').title=o.name||''
 for(let id of ['cut','copy','fav','remove','png','scope','a','saveSize','sizes'])$(id).disabled=!m()
 $('undo').disabled=!undo.length;$('redo').disabled=!redo.length
 $('count').textContent=marks.length+' 枚印章'
 $('prev').disabled=!doc||!pg;$('next').disabled=!doc||pg>=doc.pages.length-1
 $('page').textContent=doc?(pg+1)+' / '+doc.pages.length:'0 / 0'
 $('total').textContent=doc?'页面 · '+doc.pages.length:'页面'
 $('plain').setAttribute('aria-pressed',!digital);$('digital').setAttribute('aria-pressed',digital)
 $('identity').textContent=digital?cert||'请先选择证书':'保留原件，另存盖章副本'
 if(doc){
 let counts=Array(doc.pages.length).fill(0)
 for(let a of marks)for(let i of pages(a,counts.length))if(i>=0&&i<counts.length)counts[i]++
 all('.thumb').forEach((el,i)=>{el.hidden=$('only').checked&&!counts[i];el.setAttribute('aria-pressed',pg===i);el.lastChild.textContent=(i+1)+(counts[i]?' · '+counts[i]+' 枚':'')})
 }
 draw();updateTools()
}
$('only').onchange=sync
function resize(){
 if(!doc)return
 const [w,h]=doc.pages[pg]
 let d=$('desk'),p=$('paper')
 if(!d.clientWidth||!d.clientHeight)return
 const css=getComputedStyle(d),horizontal=parseFloat(css.paddingLeft)+parseFloat(css.paddingRight),vertical=parseFloat(css.paddingTop)+parseFloat(css.paddingBottom)
 const width=Math.max(1,Math.floor(Math.min(d.clientWidth-horizontal-2,(d.clientHeight-vertical-2)*w/h)*zoom))+'px'
 if(p.style.width!==width)p.style.width=width
 p.style.aspectRatio=w+'/'+h
}
let resizeFrame=0
new ResizeObserver(()=>{cancelAnimationFrame(resizeFrame);resizeFrame=requestAnimationFrame(resize)}).observe($('desk'))
async function page(i,choose=-1){
 if(!doc||!doc.pages[i])return
 pg=i;let v=++frame
 if(choose>=0)sel=choose
 else if(!m()||!visibleMark(m()))sel=marks.findLastIndex(visibleMark)
 $('position').textContent='X —　Y — mm'
 resize();sync()
 if($('sheet').dataset.key!==doc.path+'#'+i)$('sheet').style.visibility='hidden'
 let src=await call('render',[doc.path,i,Math.min(3000,Math.max(1200,$('paper').clientWidth*1.6))])
 if(v!==frame)return
 let next=new Image();next.src=src;await next.decode()
 if(v===frame){next.id='sheet';next.draggable=false;next.dataset.key=doc.path+'#'+i;$('sheet').replaceWith(next)}
}
const observer=new IntersectionObserver(entries=>{for(const {target:t,isIntersecting:visible} of entries)if(visible&&!t.src&&doc){observer.unobserve(t);call('render',[doc.path,+t.dataset.i,180]).then(src=>t.src=src).catch(()=>{})}},{root:document.querySelector('.rail')})
async function showDoc(d,first=0){
 if(!d||d.error)return
 doc=d;pg=0;zoom=1;observer.disconnect()
 $('welcome').hidden=true;$('paper').hidden=false
 $('files').innerHTML=docs.map((a,i)=>'<option value="'+i+'" '+(a.error?'disabled':'')+'>'+esc(a.name)+'</option>').join('')
 $('files').value=docs.indexOf(d);$('files').title=d.path
 $('thumbs').innerHTML=d.pages.map(([w,h],i)=>'<button class=thumb><img class=mini style="aspect-ratio:'+w+'/'+h+'" data-i="'+i+'"><span></span></button>').join('')
 all('.thumb').forEach((e,i)=>{e.onclick=()=>page(i);observer.observe(e.firstChild)})
 msg(d.signed?'文件已有 '+d.signed+' 份签名，仅可追加获准的证书签章':d.path)
 if(d.signed)digital=true
 $('desk').scrollTo(0,0)
 await page(first)
}
async function load(paths){
 if(!paths?.length||busy||loading)return
 loading=true
 try{
 const map=new Map(paths.map(p=>[p.toLowerCase(),p])),list=[]
 for(let p of map.values()){
 msg('检查文件 '+(list.length+1)+' / '+map.size)
 try{list.push(await call('inspect',p))}catch(e){list.push({path:p,name:nameOf(p),error:e.message})}
 }
 let first=list.find(d=>!d.error)
 if(!first)return note(list[0].error)
 if(doc&&needsSave()&&!await discardDialog('打开新文件','当前还有未导出的修改。打开新文件会清空本次放置的印章和批量设置。','放弃并打开')){msg(doc.path);return}
 if(doc){marks=[];digital=false}
 common=null
 docs=list;active=null;queue=[];undo=[];redo=[];sel=marks.length-1
 await showDoc(first)
 if(map.size<paths.length||list.some(a=>a.error))note('重复文件已去除，异常文件将在批量预览时列出')
 return true
 }finally{loading=false}
}
on('start',()=>$('open').click())
on('open',async()=>load(await call('choose')))
on('folder',async()=>{let p=await call('folder');if(p){let list=await call('list',p);if(!list.length)return note('该目录没有 PDF 文件');await load(list)}})
$('files').onchange=e=>switchDoc(docs[+e.target.value])
async function switchDoc(d,individual=false,atPage=null){
 if(!d||d.error||loading)return
 if(active){active.custom=marks;marks=common;active=null;common=null}
 if(individual||d.custom){
  common=marks;active=d
  if(!d.custom)d.custom=marks.map(o=>({...o}))
  marks=d.custom
 }
 undo=[];redo=[];sel=marks.length-1
 const first=atPage??(m()?pages(m(),d.pages.length)[0]:0)
 await showDoc(d,d.pages[first]?first:0)
}
on('loc',()=>doc&&call('locate',doc.path))
on('prev',()=>page(pg-1));on('next',()=>page(pg+1))
for(let [id,k] of [['minus',.8],['plus',1.25],['fit',0]])on(id,()=>{setZoom(k?zoom*k:1)})
function jump(){
 if(!doc||!m())return sync()
 let a=pages(m(),doc.pages.length)
 if(!doc.pages[a[0]]){
  sel=-1;sync();showRail(true)
  note('页码无效。可撤销，或点击左侧印章改放到当前页。')
  return
 }
 if(!a.includes(pg)&&doc.pages[a[0]])page(a[0]);else sync()
}
$('scope').onchange=e=>{if(!m()||m().pinned)return;remember();Object.assign(m(),{scope:e.target.value,pg,range:e.target.value==='back'?'2':'1'});jump()}
$('range').onchange=e=>{if(!m()||m().pinned)return;remember();m().range=e.target.value;jump()}
for(let [id,k,l,j] of [['right','x','w',0],['bottom','y','h',1]])$(id).onchange=e=>{if(!m()||m().pinned)return;remember();if(doc)m()[k]=fix(doc.pages[pg][j]-m()[k]-m()[l]);m()[id]=e.target.checked;sync()}
function add(img){
 remember();let [w,h]=doc?.pages[pg]||[210,297]
 marks.push({w:40,h:40,x:fix(w/2-20),y:fix(h/2-20),r:0,a:100,scope:'one',...img,pg})
 sel=marks.length-1
 Object.assign(m(),{imageKey:++imageSerial,pinned:false,initialW:img.initialW||img.w||40,initialH:img.initialH||img.h||40})
 jump()
}
on('copy',()=>{let v=m();if(v)add({...v,scope:'one',x:v.x+5,y:v.y+5})})
on('remove',()=>{if(m()&&!m().pinned&&visibleMark(m())){remember();marks.splice(sel,1);sel=marks.length-1;sync()}})
window.onkeydown=e=>{
 if(!$('contextMenu').hidden){if(e.key==='Escape')hideMenu();return}
 if(drag||modal.open||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName))return
 if(e.ctrlKey&&['z','y'].includes(e.key))$(e.key==='z'?'undo':'redo').click()
 if(!m()||m().pinned||!visibleMark(m()))return
 if(e.key==='Delete')$('remove').click()
 if(!m()||!e.key.startsWith('Arrow'))return
 e.preventDefault();if(!e.repeat)remember()
 let k=['ArrowUp','ArrowDown'].includes(e.key)?'y':'x'
 m()[k]=fix(m()[k]+(['ArrowLeft','ArrowUp'].includes(e.key)?-1:1)*(e.shiftKey?1:.1)*(m()[k==='x'?'right':'bottom']?-1:1));sync()
}
