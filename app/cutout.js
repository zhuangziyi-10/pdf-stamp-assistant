'use strict'
// Evaluate the entire image and a separate outer strip. A few stray transparent pixels
// or a transparent frame around a white scan are not proof of a clean background.
function inkStats(im){
 const {data:d,width:w,height:h}=im
 const border=Math.max(1,Math.round(Math.min(w,h)*.035))
 let clear=0,edge=0,emptyEdge=0,red=0,other=0,paper=0,visible=0,strong=0
 let x0=w,y0=h,x1=0,y1=0
 for(let y=0,i=0;y<h;y++)for(let x=0;x<w;x++,i+=4){
  const a=d[i+3],outside=x<border||x>=w-border||y<border||y>=h-border
  if(outside){edge++;if(a<=8)emptyEdge++}
  // A near-white veil can cover the whole image even at very low opacity.
  if(a>0&&Math.min(d[i],d[i+1],d[i+2])>=145&&
     Math.max(d[i],d[i+1],d[i+2])-Math.min(d[i],d[i+1],d[i+2])<18)paper++
  if(a<=8){clear++;continue}
  visible++
  x0=Math.min(x0,x);x1=Math.max(x1,x);y0=Math.min(y0,y);y1=Math.max(y1,y)
  let r=d[i],g=d[i+1],b=d[i+2],u=r-Math.max(g,b),mx=Math.max(r,g,b),mn=Math.min(r,g,b)
  if(u>=12){red++;if(u>55)strong++}
  else if(mx-mn>44&&mx-r>25)other++
 }
 const n=w*h
 return {clear:clear/n,edge:emptyEdge/edge,red:red/n,strong:strong/n,other:other/n,paper:paper/n,visible,
  bounds:visible?[x0,y0,x1-x0+1,y1-y0+1]:[0,0,w,h]}
}
function inkChoice(s){
 if(!s.visible||((s.clear>.12&&s.edge>.45||s.clear>.50)&&s.paper<.0005))return 'orig'
 if(s.red>.001&&s.other<Math.max(.0005,s.red*.04))return 'red'
 return 'paper'
}
// Estimate the paper's red bias on low-chroma pixels. A shadow changes the
// brightness of all three channels, so brightness alone mustn't turn into ink.
function paperBias(d){
 const hist=new Uint32Array(49)
 let count=0
 const stride=4*Math.max(1,Math.floor(d.length/400000))
 for(let i=0;i<d.length;i+=stride){
  if(!d[i+3])continue
  const r=d[i],g=d[i+1],b=d[i+2],hi=Math.max(r,g,b),lo=Math.min(r,g,b)
  if(lo<130||hi-lo>24)continue
  hist[24+r-Math.max(g,b)]++;count++
 }
 if(count<10)return 0
 let sum=0
 for(let i=0;i<hist.length;i++)if((sum+=hist[i])>=count*.60)return clamp(i-24,0,16)
 return 0
}
function cleanRed(im,k){
 const d=im.data,bias=paperBias(d),gate=bias+Math.max(1,k*.64)
 for(let i=0;i<d.length;i+=4){
  if(!d[i+3])continue
  const r=d[i],g=d[i+1],b=d[i+2],diff=r-Math.max(g,b)
  if(diff<=gate){d[i]=d[i+1]=d[i+2]=d[i+3]=0;continue}
  // Solve for a semi-transparent edge colour instead of retaining white
  // mixed into a scanned edge. Dense ink stays unchanged.
  const coverage=Math.min(1,Math.max((diff-bias)/88,1-Math.min(r,g,b)/255))
  const t=Math.min(1,(diff-gate)/10)
  const a=Math.round(d[i+3]*coverage*t*t*(3-2*t))
  if(a<=8){d[i]=d[i+1]=d[i+2]=d[i+3]=0;continue}
  if(coverage<1){
   d[i]=255-(255-r)/coverage
   d[i+1]=255-(255-g)/coverage
   d[i+2]=255-(255-b)/coverage
  }
  d[i+3]=a
 }
 return im
}
function removeBackground(im,method,k){
 if(method==='paper'){
  const result=processSignatureRgba(im,{...DEFAULT_CUTOUT_OPTIONS,threshold:k,softness:9,trim:false})
  const d=result.data
  for(let i=0;i<d.length;i+=4){
   const lo=Math.min(d[i],d[i+1],d[i+2]),hi=Math.max(d[i],d[i+1],d[i+2])
   if(d[i+3]<=8||lo>=240-1.5*k&&hi-lo<16)d[i]=d[i+1]=d[i+2]=d[i+3]=0
  }
  return new ImageData(result.data,im.width,im.height)
 }
 return method==='red'?cleanRed(im,k):im
}
function inkReport(im,method,manual,prior){
 const s=inkStats(im)
 const warn=s.clear<.05||s.paper>.003||s.edge<.08
 let label=method==='applied'?(prior?.label||'已用效果'):method==='orig'?
  (s.clear>.05&&!warn?'原图透明':'保留原图'):method==='red'?'红章净底':'已执行去底'
 if(manual&&!label.includes('修整'))label+=' · 已修整'
 const pct=Math.round(s.clear*1000)/10
 let text=!s.visible?'没有可见印迹，请降低强度或恢复原图':label+(warn?' · 疑似残留底色':'')+' · 透明 '+pct+'%'
 return {label,text,warn:warn||!s.visible,visible:s.visible,bounds:s.bounds}
}
async function cutout(info,replace=false){
 if(!info||busy||modal.open)return
 const old=replace?m():null
 const img=new Image(),saved=new Image()
 img.src=info.original||info.src
 await img.decode()
 if(replace){saved.src=info.src;await saved.decode()}
 if(modal.open||replace&&m()!==old)return
 view('印章抠图与试盖　<small>V1.2</small>',
 '<section class="inkdesk">'+
 '<div class="spread inkTools"><div class=row><select id=method aria-label="处理方式">'+
 (replace?'<option value=applied>上次应用效果</option>':'')+
 '<option value=orig>保留原图</option><option value=paper>去白底 / 灰底</option><option value=red>红章净底</option></select>'+
 '<label for=strength>去底强度</label><input id=strength type=range min=1 max=85 value=15 aria-describedby=strengthHint><input id=level type=number min=1 max=85 value=15 aria-label="输入去底强度" title="输入 1 到 85，回车应用">'+
 '<button id=auto>自动识别</button><button id=reset>恢复原图</button></div>'+
 '<div class=row><label for=bg>检查底色</label><select id=bg><option value=grid>透明格</option><option value=white>白色</option><option value=black>黑色</option><option value=blue>蓝色</option></select>'+
 '<select id=magnify aria-label="放大检查"><option value=1>适应窗口</option><option value=2>放大 2 倍</option><option value=4>放大 4 倍</option></select></div></div>'+
 '<div class=inkGrid>'+
 '<div><h3>原图 <small>在这里拖动框选</small></h3><div class="inkPane inputPane"><div id=srcWrap><canvas id=source></canvas><div id=box hidden></div></div></div></div>'+
 '<div><h3>透明效果 <small id=strengthHint>松开滑条后更新，可手动修整</small></h3><div class="inkPane check" id=inspect><canvas id=preview></canvas></div></div>'+
 '<div><h3 class=trialTitle><span id=trialTitle>文字试盖</span><button id=usePage type=button hidden>原 PDF 试盖</button><label id=compareLabel hidden><input id=compare type=checkbox>仅看原页</label></h3><div class="inkPane trial"><div class=trialPaper><strong>文件确认单</strong><p>经核对，以下内容与原件一致。</p><p>请在指定位置签字并加盖印章。</p><p>经办人　____________________</p><p>确认日期　　　年　　月　　日</p><canvas id=trial></canvas></div></div></div>'+
 '</div><div class="spread inkBar"><div class=row><button id=crop>框选裁剪</button><button id=erase>擦除</button><button id=recover>恢复</button>'+
 '<label for=brush>笔刷</label><input id=brush type=number min=1 max=120 value=16><button id=undoInk>撤销笔画</button></div>'+
 '<label><input id=trim type=checkbox> 裁切透明边缘</label></div>'+
 '<div class="spread inkEnd"><div><strong id=report role=status></strong><div class=sub id=tip></div></div><div class=row><button id=cancelInk>取消</button><button class=go id=apply>确认应用</button></div></div></section>')
 $('close').textContent='取消并返回'
 const A=$('source'),B=$('preview'),T=$('trial')
 const a=A.getContext('2d',{willReadFrequently:true}),b=B.getContext('2d',{willReadFrequently:true})
 const t=T.getContext('2d'),full=[0,0,img.width,img.height]
 const previous=info.original&&info.ink?.bounds||full
 A.width=img.width;A.height=img.height;a.drawImage(img,0,0)
 let box,mode,pt,stroke,strokes=[],report,trialFrame=0
 const slider=$('strength'),level=$('level')
 const sheet=$('sheet')
 let onPage=false
 const canCompare=doc&&sheet.naturalWidth&&sheet.dataset.key===doc.path+'#'+pg&&
  (!replace||info.scope!=='seam'&&pages(info,doc.pages.length).includes(pg))
 $('usePage').hidden=!canCompare
 on('usePage',()=>{
  onPage=!onPage
  $('trialTitle').textContent=onPage?'原 PDF 试盖':'文字试盖'
  $('usePage').textContent=onPage?'文字试盖':'原 PDF 试盖'
  $('compareLabel').hidden=!onPage
  $('compare').checked=false
  T.parentNode.classList.toggle('realPdf',onPage)
  trial()
 })
 $('compare').onchange=trial
 let held=null,renderedStrength='',strengthTimer=0
 $('trim').checked=!replace
 function showBox(v){
  const [x,y,w,h]=v,el=$('box')
  el.hidden=w===A.width&&h===A.height
  Object.assign(el.style,{left:100*x/A.width+'%',top:100*y/A.height+'%',width:100*w/A.width+'%',height:100*h/A.height+'%'})
 }
 function layout(){
  const pane=$('inspect')
  if(!pane||!modal.open)return
  const w=pane.clientWidth-20,h=pane.clientHeight-20
  const fit=(c,p,z=1)=>{
   const ratio=Math.min(w/c.width,h/c.height)*z
   p.style.width=Math.max(1,c.width*ratio)+'px';p.style.height=Math.max(1,c.height*ratio)+'px'
  }
  fit(A,$('srcWrap'));fit(B,B,+$('magnify').value)
  pane.scrollLeft=(pane.scrollWidth-pane.clientWidth)/2;pane.scrollTop=(pane.scrollHeight-pane.clientHeight)/2
 }
 function trial(){
  trialFrame=0
  const side=640
  if(T.width!==side)T.width=T.height=side
  const sample=$('trim').checked?report.bounds:[0,0,B.width,B.height]
  t.save()
  t.globalAlpha=1
  t.clearRect(0,0,side,side)
  if(onPage){
   // Match the placement that will be committed, including right/bottom anchors.
   const [W,H]=doc.pages[pg]
   const w=replace?info.w:40
   const h=replace&&sample[2]*saved.height===sample[3]*saved.width?info.h:fix(w*sample[3]/sample[2])
   const pos=replace?rect({...info,h},doc,pg):{x:fix(W/2-20),y:fix(H/2-20),r:0}
   const rad=pos.r*Math.PI/180,c=Math.abs(Math.cos(rad)),s=Math.abs(Math.sin(rad))
   const scale=side/(1.26*Math.max(w*c+h*s,w*s+h*c))
   t.fillStyle='#e4eaf0';t.fillRect(0,0,side,side)
   t.translate(side/2,side/2);t.scale(scale,scale)
   const left=-pos.x-w/2,top=-pos.y-h/2
   t.drawImage(sheet,left,top,W,H)
   t.beginPath();t.rect(left,top,W,H);t.clip()
   if(!$('compare').checked){
    t.rotate(rad);t.globalAlpha=(info.a??100)/100
    t.drawImage(B,...sample,-w/2,-h/2,w,h)
   }
  }else{
   const k=Math.min(side/sample[2],side/sample[3]),w=sample[2]*k,h=sample[3]*k
   t.globalAlpha=(info.a??100)/100
   t.drawImage(B,...sample,(side-w)/2,(side-h)/2,w,h)
  }
  t.restore()
 }
 function status(){
  report=inkReport(b.getImageData(0,0,B.width,B.height),$('method').value,strokes.length,info.ink)
  $('report').textContent=report.text
  $('report').className=report.warn?'inkWarn':'good'
  $('tip').textContent=report.warn?'请检查是否有底色。红色印章可选择“红章净底”。':$('method').value==='red'?'仅保留红色。需保留黑色或其他颜色时，请选“去白底 / 灰底”。':'请检查印迹是否完整、正文能否透出。'
  $('apply').disabled=!report.visible
  $('undoInk').disabled=!strokes.length
  trial()
 }
 function dab(s,from,to){
  const [x,y]=to,[x0,y0]=from,r=s.r,n=Math.ceil(Math.hypot(x-x0,y-y0)/r)+1
  b.save();b.beginPath()
  for(let i=1;i<=n;i++){
   let X=x0+(x-x0)*i/n,Y=y0+(y-y0)*i/n
   b.moveTo(X+r,Y);b.arc(X,Y,r,0,Math.PI*2)
  }
  b.clip();b.clearRect(0,0,B.width,B.height)
  if(s.recover)b.drawImage(A,...box,0,0,B.width,B.height)
  b.restore()
 }
 function process(auto=false){
  clearTimeout(strengthTimer)
  const sel=$('method')
  const im=a.getImageData(...box)
  if(auto){
   const stats=inkStats(im)
   sel.value=inkChoice(stats)
   $('strength').value=stats.strong<stats.red*.4?6:15
  }
  slider.disabled=level.disabled=sel.value==='orig'||sel.value==='applied'
  level.value=slider.disabled?'':slider.value
  if(sel.value==='applied'){
   b.save();b.globalCompositeOperation='copy';b.drawImage(saved,0,0);b.restore()
  }else{
   // Always replace the full bitmap in one write. Never display a cleared canvas.
   const next=removeBackground(im,sel.value,+slider.value)
   b.putImageData(next,0,0)
  }
  renderedStrength=slider.value
  for(const s of strokes)s.points.forEach((p,i)=>dab(s,s.points[Math.max(i-1,0)],p))
  status()
 }
 function tool(v){
  mode=v
  for(const k of ['crop','erase','recover'])$(k).className=v===k?'light':''
  B.style.cursor=v==='crop'?'default':'crosshair'
 }
 function set(v,auto){
  box=v;strokes=[];stroke=null
  B.width=v[2];B.height=v[3];showBox(v)
  if(replace)$('method').querySelector('[value=applied]').disabled=!v.every((x,i)=>x===previous[i])
  process(auto);tool('crop');layout()
 }
 set(replace?previous:full,!replace)
 on('auto',()=>process(true))
 on('reset',()=>{$('method').value='orig';set(full,false)})
 for(let k of ['crop','erase','recover'])on(k,()=>tool(k))
 on('undoInk',()=>{strokes.pop();process()})
 $('method').onchange=()=>process()
 // During a pointer gesture keep both canvases on the last complete result.
 // The native range control may fire change before or after pointerup.
 function commitStrength(){
  clearTimeout(strengthTimer)
  if(held===null&&modal.open&&slider.isConnected&&!slider.disabled&&slider.value!==renderedStrength)process()
 }
 function endStrength(e){
  if(held===null||e.pointerId!=null&&held!==e.pointerId)return
  held=null;commitStrength()
 }
 slider.onpointerdown=e=>{
  if(slider.disabled||e.button!==0)return
  clearTimeout(strengthTimer);held=e.pointerId
 }
 const lifetime=new AbortController()
 for(const type of ['pointerup','pointercancel','blur'])
  window.addEventListener(type,endStrength,{capture:type!=='blur',signal:lifetime.signal})
 slider.oninput=()=>{
  level.value=slider.value
  if(held!==null)return
  clearTimeout(strengthTimer);strengthTimer=setTimeout(commitStrength,140)
 }
 slider.onkeyup=slider.onblur=commitStrength
 level.onchange=()=>{
  if(!Number.isFinite(level.valueAsNumber)){level.value=slider.value;return}
  slider.value=String(clamp(Math.round(level.valueAsNumber),1,85))
  level.value=slider.value;commitStrength()
 }
 level.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();level.blur()}}
 $('bg').onchange=()=>{$('inspect').dataset.bg=$('bg').value}
 $('magnify').onchange=layout
 $('trim').onchange=trial
 const observer=new ResizeObserver(layout);observer.observe($('inspect'))
 modal.addEventListener('close',()=>{lifetime.abort();clearTimeout(strengthTimer);cancelAnimationFrame(trialFrame);observer.disconnect()},{once:true})
 function point(e,c){
  const r=c.getBoundingClientRect()
  return [Math.round(clamp((e.clientX-r.left)*c.width/r.width,0,c.width)),Math.round(clamp((e.clientY-r.top)*c.height/r.height,0,c.height))]
 }
 function region(e){
  const [x,y]=point(e,A)
  return [Math.min(x,pt[0]),Math.min(y,pt[1]),Math.abs(x-pt[0]),Math.abs(y-pt[1])]
 }
 A.onpointerdown=e=>{if(e.button===0){pt=point(e,A);A.setPointerCapture(e.pointerId)}}
 A.onpointermove=e=>{if(pt)showBox(region(e))}
 A.onpointerup=e=>{
  if(!pt)return
  const r=region(e);pt=null
  if(r[2]>4&&r[3]>4)set(r,true)
  else showBox(box)
 }
 A.onpointercancel=()=>{pt=null;showBox(box)}
 function brush(e){
  const p=point(e,B)
  dab(stroke,stroke.points.at(-1)||p,p);stroke.points.push(p)
  if(!trialFrame)trialFrame=requestAnimationFrame(trial)
 }
 B.onpointerdown=e=>{
  if(e.button!==0||mode==='crop')return
  commitStrength()
  stroke={points:[],r:clamp(+$('brush').value,1,120)*B.width/B.clientWidth/2,recover:mode==='recover'}
  strokes.push(stroke);B.setPointerCapture(e.pointerId);brush(e)
 }
 B.onpointermove=e=>{if(stroke)brush(e)}
 B.onlostpointercapture=()=>{if(stroke){stroke=null;status()}}
 on('cancelInk',()=>modal.close())
 on('apply',()=>{
  commitStrength()
  if(!report.visible||replace&&m()!==old)return
  const im=b.getImageData(0,0,B.width,B.height)
  const r=$('trim').checked?trimTransparentBounds(im,0):im
  let c=B,bounds=box
  if(r!==im){
   const [left,top]=report.bounds
   bounds=[box[0]+left,box[1]+top,r.width,r.height]
   c=document.createElement('canvas');c.width=r.width;c.height=r.height
   c.getContext('2d').putImageData(new ImageData(r.data,r.width,r.height),0,0)
  }
  const method=$('method').value
  const unchanged=method==='applied'&&!strokes.length&&r===im
  const ink={...inkReport(r,method,strokes.length,info.ink),bounds}
  const obj={src:unchanged?info.src:c.toDataURL(),name:info.name,original:info.original||info.src,ink}
  modal.close()
  if(replace){
   if(unchanged)return
   remember()
   if(c.width*saved.height!==c.height*saved.width)obj.h=fix(m().w*c.height/c.width)
   const defaultW=m().initialW||40
   Object.assign(m(),obj,{imageKey:++imageSerial,initialH:fix(defaultW*c.height/c.width)});sync()
  }else add({...obj,h:fix(40*c.height/c.width)})
 })
}
