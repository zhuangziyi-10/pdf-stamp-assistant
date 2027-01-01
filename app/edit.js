on('add',async()=>cutout(await call('image')))
on('cut',()=>cutout({...m()},true))
on('png',async()=>{let p=await call('saveimg',m().src);if(p)note('已保存 '+p)})
async function dropInputs(paths){
 if(busy||loading||preparing)return
 if(modal.open){
  if(currentTool!=='stampTools'){
   const receive=modal.querySelector('.suite')?.receive
   if(receive)await receive(paths)
   else note('请先返回文件选择页面再拖入文件')
  }
  return
 }
 if(window.officeDrop?.(paths))return
 let files=paths.filter(v=>/\.pdf$/i.test(v))
 if(files.length&&!await load(files))return
 let img=paths.find(v=>/\.(tiff?|jpe?g|png|bmp|webp|gif|svg)$/i.test(v))
 if(img)await cutout(await call('dropped',img))
}
async function lock(){
 if(busy||preparing)return
 await call('lock');library=[];cert='';pending=false;hideMenu()
 if(currentTool==='stampTools'){
  if(modal.open)modal.close()
  modal.innerHTML=''
 }
 function clear(a){return a.filter(v=>!v.private)}
 marks=clear(marks);sel=marks.length-1;undo=[];redo=[]
 if(common)common=clear(common)
 for(let d of docs)if(d.custom)d.custom=d===active?marks:clear(d.custom)
 queue=[];sync();note('印章库已锁定，已卸载证书及库中调取的印章')
}
on('lock',lock)
for(const k of ['pointerdown','keydown','wheel','pointermove'])document.addEventListener(k,()=>lastActivity=Date.now())
setInterval(()=>{if(!busy&&!loading&&!preparing&&(library.length||cert||pending)&&Date.now()-lastActivity>300000){pending=false;lock()}},10000)
modal.addEventListener('close',()=>{if(!modal.open)modal.replaceChildren()})
async function vault(action){
 library=await call('unlock');pending=true;lastActivity=Date.now()
 if(action==='save')return editItem(-1)
 const recent=library.map((v,i)=>({i,last:v.lastUse||0})).filter(v=>v.last).sort((a,b)=>b.last-a.last).slice(0,5)
 const strip=recent.length?'<div class="recent row"><b>最近使用</b>'+recent.map(({i})=>'<button class=recentSeal data-i="'+i+'"><img class=check><span>'+esc(library[i].name)+'</span></button>').join('')+'</div>':''
 view('本地印章库','<div class="spread"><small>加密保存 · 5 分钟无操作自动锁定 · 双击印章放入当前页</small><button id=lockNow>立即锁定</button></div>'+strip+'<div class=gallery>'+library.map((v,i)=>'<div class=tile><img class="check use" src="'+v.src+'"><strong>'+esc(v.name)+'</strong><div class=path>'+esc(v.group)+' · '+v.w+' × '+v.h+' mm</div><div class=tools><button class="pick light">使用</button><button class=editItem>编辑</button><button class=rep>替换</button><button class=delete>移除</button></div></div>').join('')+'</div><p class=sub>在编辑区导入印章后点击“收藏”。替换将使用编辑区选中的印章。请牢记密码，无法通过重置密码恢复印章。</p>')
 on('lockNow',lock)
 let picking=false
 async function pick(i){
  if(picking)return
  const entry=library[i],current=library
  if(!entry)return
  picking=true
  entry.lastUse=Date.now()
  try{
   await call('setvault',current)
   if(library!==current||!modal.open||!$('lockNow'))return
   modal.close();add({...entry,private:true})
  }finally{picking=false}
 }
 all('.recentSeal').forEach(el=>{let i=+el.dataset.i;el.firstChild.src=library[i].src;el.onclick=()=>pick(i)})
 all('.tile').forEach((el,i)=>{
 let v=library[i],use=()=>pick(i)
 el.querySelector('.use').ondblclick=use;el.querySelector('.pick').onclick=use
 el.querySelector('.editItem').onclick=()=>editItem(i)
 el.querySelector('.rep').onclick=()=>{if(!m())return note('请先在编辑区选择印章');editItem(i,true)}
 el.querySelector('.delete').onclick=()=>{view('从本地印章库移除？','<p>'+esc(v.name)+'</p><button id=yes>确认移除</button>');on('yes',async()=>{library.splice(i,1);await call('setvault',library);vault()})}
 })
}
function editItem(i,replace=false){
 let item=library[i]||m(),o=replace?m():item
 view('保存到印章库','<img class=check width=105 src="'+o.src+'"><div class=tools>名称<input id=nv value="'+esc(item.name)+'">分类<input id=cat value="'+esc(item.group||'常用')+'"><button id=store class=go>保存</button></div>')
 on('store',async()=>{library[i<0?library.length:i]={src:o.src,ink:o.ink,w:o.w,h:o.h,lastUse:item.lastUse||0,name:$('nv').value,group:$('cat').value};await call('setvault',library);modal.close();note('已加密保存')})
}
on('lib',()=>vault());on('fav',()=>vault('save'))
on('cert',()=>{
 view('证书管理','<div class=prop>'+esc(cert||'当前未载入证书')+'</div><p>自签名证书用于试签，收件人可能不信任此身份。请妥善保管证书文件，密码与印章库独立。</p><div class=tools><button class=go id=import>导入 PFX / P12</button><button id=create>创建自签名证书</button><button id=unload>锁定并卸载</button></div>')
 for(let k of ['import','create'])on(k,async()=>{let c=await call('cert',k==='create'?'new':'load');if(c){cert=c;digital=true;modal.close();sync();lastActivity=Date.now()}})
 on('unload',lock)
})
on('plain',()=>{digital=false;sync()});on('digital',()=>{digital=true;sync();if(!cert)$('cert').click()})
function templates(){
 let arr=prefs.templates??=[]
 view('盖章模板','<div class=tools><input id=tn placeholder="例如 合同末页"><label><input id=also type=checkbox> 同时加骑缝章</label><button id=saveT class=go>保存当前印章规则</button></div><small>仅保存定位、尺寸和页码规则。先选择印章，再应用模板。</small><table>'+arr.map(t=>'<tr><td>'+esc(t.name)+'</td><td>'+esc($('scope').querySelector('option[value="'+t.rule.scope+'"]').textContent)+' · '+t.rule.w+' mm</td><td><button class=loadT>应用</button> <button class=delT>删除</button></td></tr>').join('')+'</table>')
 on('saveT',async()=>{
 if(!m()||!$('tn').value.trim())return note('请选择印章并输入模板名称')
 let {src,original,name,private:priv,group,ink,imageKey,initialW,initialH,pinned,lastUse,...rule}=m()
 arr.push({name:$('tn').value,also:$('also').checked,rule});await pref();templates()
 })
 all('.loadT').forEach((e,i)=>e.onclick=()=>{
 if(!m())return note('请先导入印章');if(m().pinned)return note('请先解锁印章');remember();let t=arr[i];Object.assign(m(),t.rule);modal.close();jump()
 if(t.also&&m().scope!=='seam')add({...m(),scope:'seam'})
 })
 all('.delT').forEach((e,i)=>e.onclick=async()=>{arr.splice(i,1);await pref();templates()})
}
on('tpl',templates)

