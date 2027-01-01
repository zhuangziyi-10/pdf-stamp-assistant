'use strict'
function pdfPanel(initial=[]){
 let files=initial,current=0,fmt='pages',out='',draft=null
 let opt={text:'',font:'微软雅黑',opacity:22,angle:30,size:30,width:155,color:'#6a7580',range:'',position:'0.5,0.5',numberAt:'bottom1',total:true,begin:1}
 const renderOpt=()=>JSON.stringify(opt)
 const mk=(k,label,type='text',extra='')=>'<label>'+label+'<input data-option="'+k+'" type="'+type+'" '+extra+' '+(type==='checkbox'?(opt[k]?'checked':''):'value="'+esc(opt[k]??'')+'"')+'></label>'
 const sel=(k,label,list)=>'<label>'+label+selector(k,list,opt[k])+'</label>'
 const keyed=list=>Object.fromEntries(list.map(x=>[x,x]))
 function settings(){
  const templates=prefs.watermarks||{}
  return '<div class=pdfFields><div class=tools>'+selector('myMarks',{'':'水印模板',...keyed(Object.keys(templates))},'')+'<button id=storeMark>保存模板</button></div>'+
   mk('text','水印文字','text','placeholder="留空可仅添加页码" maxlength=160')+
   '<div class=tools><button id=pickMark>选择图片水印</button>'+(opt.image?'<button id=clearMark>移除</button>':'')+'</div>'+
   (opt.image?'<small>'+esc(nameOf(opt.image))+'</small>'+mk('width','宽度（磅）','number','min=10 max=2000'):sel('font','字体',keyed(['微软雅黑','宋体','黑体']))+mk('size','字号','number','min=6 max=240')+mk('color','颜色','color'))+
   mk('opacity','不透明度 %','number','min=1 max=100')+mk('angle','旋转角度','number','min=-180 max=180')+
   sel('position','位置',{'0.5,0.5':'居中','0.05,0.05':'左上','0.95,0.05':'右上','0.05,0.95':'左下','0.95,0.95':'右下'})+
   mk('tile','全页平铺','checkbox')+'<hr>'+mk('range','处理页','text','placeholder="全部或 1,3,5-8"')+
   mk('cover','跳过封面','checkbox')+mk('number','添加页码','checkbox')+
   mk('begin','起始编号','number','min=0')+sel('numberAt','页码位置',{bottom1:'底部居中',bottom0:'左下',bottom2:'右下',top0:'左上',top1:'顶部居中',top2:'右上'})+
   mk('total','第 X 页 / 共 Y 页','checkbox')+'</div>'
 }
 function browse(){
  draft=null
  toolView('PDF 工具','<div class=segment>'+Object.entries(pdfOptions).map(([k,v])=>'<button data-mode="'+k+'" aria-pressed="'+(fmt===k)+'">'+v+'</button>').join('')+'</div>'+
   '<div class=emptyPane><b>'+({pages:'提取、删除、旋转或重新排列页面',pictures:'预览并选择页面中的独立图片',decorate:'添加文字、图片水印和自定义页码'})[fmt]+'</b><p>另存为新副本，保留原文件</p><button id=selectPDF class=go>选择 PDF</button></div>')
  all('[data-mode]').forEach(e=>e.onclick=()=>{fmt=e.dataset.mode;browse()})
  modal.querySelector('.suite').receive=paths=>{
   if(!paths.every(p=>/\.pdf$/i.test(p)))return note('请拖入 PDF 文件')
   files=paths;current=0;edit()
  }
  on('selectPDF',async()=>{
   const chosen=await call('choose')
   if(chosen?.length){files=chosen;current=0;edit()}
  })
 }
 async function edit(){
  const job=draft={file:files[current],fmt,index:0,angles:{},opt}
  const pages=fmt==='pages',images=fmt==='pictures'
  const controls='<div class=pdfFields><b>保留的页面与顺序</b>'+hint2('输入 3,1,4-6 可提取并重新排序。未列出的页面将从副本移除。')+'<input id=rangeOrder class=full placeholder="全部页面"><div class=tools><button id=arrange>应用顺序</button><button id=restorePages>全部还原</button></div><div class=tools><button id=leftPage>前移</button><button id=rightPage>后移</button><button id=deletePage>移除该页</button></div><div class=tools><button id=ccw>向左旋转</button><button id=cw>向右旋转</button></div></div>'
  toolView(pdfOptions[fmt],'<div class=spread><div class=row><button id=allTools>返回工具</button>'+selector('pdfSource',Object.fromEntries(files.map((f,i)=>[i,nameOf(f)])),String(current))+'</div><button id=pdfDest>'+esc(out||'保存到原件旁的“已转换”')+'</button></div>'+
   (images?'<div class=tools><label><input type=checkbox id=allPics checked>全部图片</label></div><div class=previewGrid id=picList></div>':
   '<div class=pdfStage>'+(pages?controls:settings())+'<div><div class=pdfCanvas id=pdfCanvas></div><div class=tools><button id=backSheet>上一页</button><b id=pageLabel></b><button id=nextSheet>下一页</button><button id=refresh>刷新预览</button></div></div></div>')+
   '<div class="spread sheetFoot"><small>'+(fmt==='decorate'?'当前规则应用于所选的 '+files.length+' 份文件':'仅导出当前所选文件')+'</small><button id=savePdfTool class=go disabled>确认导出</button></div>')
  let reviewed=''
  function invalid(){reviewed='';$('savePdfTool').disabled=true}
  function key(){return JSON.stringify([opt,job.order,job.angles])}
  async function previewJob(){
   if(busy)return
   invalid()
   $('err').textContent=''
   const snapshot=key()
   if(!images)$('pdfCanvas').textContent='正在生成预览…'
   const res=await officeJob('officeConvert',{...job,preview:true})
   if(draft!==job||!modal.open||snapshot!==key())return
   if(images){
    $('picList').innerHTML=res.items.map(x=>'<label><img src="data:image/png;base64,'+x.src+'"><span><input type=checkbox class=extractPic checked value="'+x.id+'"> 第 '+parseInt(x.id)+' 页 · '+esc(x.size)+'</span></label>').join('')
    if(!res.items.length)return note('没有找到可独立提取的图片，可在格式转换中逐页导出。')
    $('allPics').onchange=e=>all('.extractPic').forEach(v=>v.checked=e.target.checked)
   }else{
    job.n=res.n
    if(!job.order)job.order=Array.from({length:res.n},(_,i)=>i)
    job.index=res.index
    $('pdfCanvas').innerHTML='<img alt="处理效果" src="data:image/png;base64,'+res.src+'">'
    $('pageLabel').textContent=(job.index+1)+' / '+job.order.length+'　原第 '+(job.order[job.index]+1)+' 页'
    $('backSheet').disabled=!job.index;$('nextSheet').disabled=job.index===job.order.length-1
    if(pages){
     $('rangeOrder').value=job.order.map(i=>i+1).join(',')
     $('leftPage').disabled=!job.index;$('rightPage').disabled=job.index===job.order.length-1
     $('deletePage').disabled=job.order.length===1
    }
   }
   reviewed=key();$('savePdfTool').disabled=false
  }
  $('pdfSource').onchange=e=>{if(!busy){current=+e.target.value;edit()}}
  on('allTools',()=>{if(!busy)browse()})
  on('pdfDest',async()=>{out=await call('folder')||out;$('pdfDest').textContent=out||'保存到原件旁的“已转换”'})
  if(!images){
   on('refresh',previewJob)
   for(const [id,d] of [['nextSheet',1],['backSheet',-1]])on(id,()=>{if(!busy){job.index+=d;previewJob()}})
  }
  if(pages){
   $('rangeOrder').oninput=invalid
   on('arrange',()=>{
    if(busy||!job.order)return
    const next=[]
    for(let s of $('rangeOrder').value.replaceAll('，',',').split(',')){
     let m=s.trim().match(/^(\d+)(?:-(\d+))?$/)
     if(!m)return note('请输入 1,3,5-8 等页码')
     let start=+m[1],end=+(m[2]||m[1])
     if(Math.min(start,end)<1||Math.max(start,end)>job.n)return note('超出页数范围')
     for(let i=start;;i+=end<start?-1:1){next.push(i-1);if(i===end)break}
    }
    if(new Set(next).size!==next.length)return note('页码重复')
    job.order=next;job.index=0;previewJob()
   })
   on('restorePages',()=>{if(!busy)edit()})
   for(const [id,d] of [['ccw',-90],['cw',90],['leftPage',-1],['rightPage',1],['deletePage',0]])on(id,()=>{
    if(busy||!job.order)return
    const i=job.index,v=job.order[i]
    if(Math.abs(d)===90)job.angles[v]=((job.angles[v]||0)+d+360)%360
    else if(!d){if(job.order.length===1)return;job.order.splice(i,1)}
    else{job.order.splice(i,1);job.order.splice(i+d,0,v);job.index+=d}
    previewJob()
   })
  }else if(!images){
   for(let input of all('.pdfFields [data-option],.pdfFields select:not(#myMarks)'))input.oninput=()=>{
    opt[input.dataset.option||input.id]=input.type==='checkbox'?input.checked:input.value;invalid()
   }
   $('myMarks').onchange=e=>{if(e.target.value&&!busy){opt={...opt,...prefs.watermarks[e.target.value]};edit()}}
   on('storeMark',()=>{
    if(busy)return
    const control=$('storeMark')
    control.outerHTML='<input id=markName placeholder="模板名称"><button id=commitMark>确认保存</button>'
    on('commitMark',async()=>{
     let name=$('markName').value.trim()
     if(!name||name in (prefs.watermarks||{}))return note('请填写未使用的名称')
     prefs.watermarks={...prefs.watermarks,[name]:{...opt}}
     await pref();edit()
    })
   })
   on('pickMark',async()=>{if(!busy){const f=await call('markFile');if(f){opt.image=f;edit()}}})
   if($('clearMark'))on('clearMark',()=>{opt.image='';edit()})
  }
  on('savePdfTool',()=>{
   if(busy||reviewed!==key())return
   const chosen=all('.extractPic:checked').map(x=>x.value)
   if(images&&!chosen.length)return note('请至少选择一张图片')
   processFiles((fmt==='decorate'?files:[job.file]).map(file=>({...job,file,chosen,out})),browse)
  })
  await previewJob()
 }
 if(files.length)edit();else browse()
}
