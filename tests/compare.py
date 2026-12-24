"""Run from V1.1 once per version (old/new) and renderer (native/software)."""
import os,sys,json,time,hashlib,traceback
from pathlib import Path
from PIL import Image
root=Path.cwd()
version,backend=sys.argv[1:3]
tag=version+'-'+backend
out=root/'测试记录'/tag
out.mkdir(parents=True,exist_ok=True)
os.environ['LOCALAPPDATA']=str(out)
os.environ['QT_LOGGING_RULES']='qt.webenginecontext.debug=true;qt.webengine.compositor.debug=true;qt.scenegraph.general=true'
for k in ['QT_QUICK_BACKEND','QTWEBENGINE_CHROMIUM_FLAGS']:os.environ.pop(k,None)
if backend=='software' and version=='old':
    os.environ.update(QT_QUICK_BACKEND='software',QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu')
sys.argv=[sys.argv[0],'--'+backend+'-render']
appdir=(root if version=='new' else root.parent)/'app'
sys.path.insert(0,str(appdir))
f=appdir/'main.py'
sample=root/'测试记录'/'透明样章.tif'
tif=out/'large.tif'
Image.open(sample).resize((2100,2100),Image.Resampling.LANCZOS).save(tif,compression='tiff_lzw')
fixture=root/'测试记录'/'测试原件.pdf'
ns={'__file__':str(f),'__name__':'__main__'}
def qtlog(level,context,message):
    with (out/'backend.log').open('a',encoding='utf8') as fp:
        print(context.category,message,file=fp)
ns['qtlog']=qtlog
code=f.read_text('utf8').split("if '--smoke'")[0].replace("app=QApplication(sys.argv)","from PySide6.QtCore import qInstallMessageHandler,QLoggingCategory\nqInstallMessageHandler(qtlog)\nQLoggingCategory.setFilterRules(os.environ['QT_LOGGING_RULES'].replace(';','\\n'))\napp=QApplication(sys.argv)")
(out/'backend.log').write_text('',encoding='utf8')
exec(compile(code,str(f),'exec'),ns)
from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage
win,app=ns['win'],ns['app']
win.resize(1150,765)
js=r"""
(async()=>{
 const pause=n=>new Promise(res=>setTimeout(res,n))
 const tick=()=>new Promise(requestAnimationFrame)
 for(let k=0;!window.ready&&k<100;k++)await pause(60)
 await load([PATHS[0]])
 const info=await call('dropped',PATHS[1])
 for(let i=0;i<4;i++)add({...info,x:23+i*42,y:i%2?156:72,w:33,h:33})
 await Promise.all(all('#marks img').map(el=>el.decode()))
 await pause(360)
 let counts={childLists:0,sidebars:0,srcWrites:0}
 const obs=new MutationObserver(entries=>{
  for(const e of entries){
   if(e.type==='childList'&&e.target===$('marks'))counts.childLists++
   if(e.target.closest?.('.rail,.attr'))counts.sidebars++
   if(e.attributeName==='src')counts.srcWrites++
  }
 })
 const result={}
 for(const action of ['drag','resize']){
  const target=document.querySelector('#marks .active'+(action==='drag'?'':' b:last-child'))
  const rect=target.getBoundingClientRect()
  const send=(el,type,x,y)=>el.dispatchEvent(new PointerEvent(type,{pointerId:21,button:0,buttons:type==='pointerup'?0:1,bubbles:true,clientX:rect.left+rect.width/2+x,clientY:rect.top+rect.height/2+y}))
  send(target,'pointerdown',0,0)
  await pause(120)
  for(const q of ['.attr','.rail','#marks'])obs.observe(document.querySelector(q),{childList:true,subtree:true,attributes:true})
  counts={childLists:0,sidebars:0,srcWrites:0}
  const ref=document.querySelector('#marks .active'),start=performance.now()
  let x,y
  for(let n=0;n<48;n++){
   for(let j=0;j<3;j++){
    const t=(3*n+j+1)/144
    x=action==='drag'?-33*t+18*Math.sin(4*Math.PI*t):15*t+12*Math.sin(4*Math.PI*t)
    y=action==='drag'?38*t+19*Math.sin(4*Math.PI*t):x
    send(window,'pointermove',x,y)
   }
   await tick()
  }
  await tick()
  obs.disconnect()
  result[action]={...counts,ms:Math.round(performance.now()-start),stable:ref===document.querySelector('#marks .active')}
  send(window,'pointerup',x,y)
  await pause(160)
  result[action].geom=[m().x,m().y,m().w,m().h]
 }
 const q=plan(doc,marks)
 if(q.error)throw Error(q.error)
 result.file=await call('export',{...doc,marks:q.marks,cert:false,out:PATHS[2]})
 window.comparison=result
})().catch(e=>window.comparison={error:String(e),stack:e.stack})
""".replace('PATHS',json.dumps([str(fixture),str(tif),str(out/'move.pdf')]))
samples=[];start=time.monotonic();baseline=[]
def done(res):
    if not res:return
    tm.stop()
    result=json.loads(res)
    result.update(samples=len(samples),distinct=[len(set(x)) for x in zip(*samples)],window=win.isVisible())
    win.grab().save(str(out/'final.png'))
    if 'file' in result:
        import pymupdf as pdf
        with pdf.open(result['file']) as doc:
            boxes=[[round(v*25.4/72,2) for v in bi['bbox']] for bi in doc[0].get_image_info()]
            result['boxes']=boxes
    (out/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(result),flush=True)
    app.exit(int('error' in result))
def poll():
    if time.monotonic()-start>45:
        print('Timeout');win.grab().save(str(out/'timeout.png'));app.exit(2);return
    win.page().runJavaScript("JSON.stringify(window.comparison)",done)
    win.page().runJavaScript("!!window.dragActive || (typeof drag!=='undefined' && !!drag)",capture)
def capture(active):
    if not active:return
    pix=win.screen().grabWindow(int(win.winId()))
    if pix.isNull():return
    if not samples:pix.save(str(out/'visible.png'))
    ratio=pix.width()/win.width()
    digests=[]
    for i,rect in enumerate([(2,2,1138,46),(8,90,115,370),(880,61,240,105)]):
        data=pix.copy(*(int(x*ratio) for x in rect)).toImage().convertToFormat(QImage.Format_RGB32)
        digests.append(hashlib.sha256(data.constBits()).hexdigest()[:10])
        if not samples:baseline.append(data)
        elif digests[-1]!=samples[0][i]:
            from PIL import ImageChops
            def rgb(q):return Image.frombytes('RGB',(q.width(),q.height()),bytes(q.constBits()),'raw','BGRX')
            diff=ImageChops.difference(rgb(data),rgb(baseline[i]))
            with (out/'backend.log').open('a') as fp:print('Change',len(samples),i,diff.getbbox(),diff.getextrema(),file=fp)
    samples.append(digests)
tm=QTimer();tm.timeout.connect(poll);tm.start(47)
win.loadFinished.connect(lambda ok:win.page().runJavaScript(js))
win.show()
sys.exit(app.exec())
