"""Windows slider regression. Dispatch Qt mouse events only to our own DEMO view."""
import os,sys,json,time,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
root=Path.cwd()
mode=sys.argv[1] if len(sys.argv)>1 else 'default'
out=root/'测试记录'/('slider-'+mode)
out.mkdir(parents=True,exist_ok=True)
os.environ['LOCALAPPDATA']=str(out)
sys.argv=[sys.argv[0]]+(['--native-render'] if mode=='native' else [])
appdir=root/'app'
sys.path.insert(0,str(appdir))
f=appdir/'main.py'
ns={'__file__':str(f),'__name__':'__main__'}
exec(compile(f.read_text('utf8').split("if '--smoke'")[0],str(f),'exec'),ns)
from PySide6.QtCore import QPointF,QEvent,Qt
from PySide6.QtGui import QMouseEvent,QImage
from PySide6.QtTest import QTest
win,app=ns['win'],ns['app']
im=Image.open(root/'测试记录'/'白底样章.tiff').convert('RGB').resize((2100,2100))
ImageDraw.Draw(im).rectangle((390,1490,1730,1540),fill='#d1d1d1')
img=out/'demo.tif'
im.save(img,compression='tiff_lzw')
win.resize(1140,795)
win.show()
def js(code):
    result=[]
    win.page().runJavaScript(code,lambda x:result.append(x))
    deadline=time.monotonic()+8
    while not result:
        if time.monotonic()>deadline:raise TimeoutError(code[:80])
        QTest.qWait(5)
    return result[0]
def until(code):
    deadline=time.monotonic()+15
    while not js(code):
        if time.monotonic()>deadline:raise TimeoutError(str(js('document.body.innerText.slice(-200)')))
        QTest.qWait(40)
def geometry(id):
    return json.loads(js("JSON.stringify($('"+id+"').getBoundingClientRect())"))
def mouse(x,y,kind):
    view=win.focusProxy()
    assert view
    point=QPointF(x,y)
    button=Qt.NoButton if kind==QEvent.MouseMove else Qt.LeftButton
    buttons=Qt.NoButton if kind==QEvent.MouseButtonRelease else Qt.LeftButton
    event=QMouseEvent(kind,point,point,view.mapToGlobal(point),button,buttons,Qt.NoModifier)
    app.sendEvent(view,event)
    QTest.qWait(18)
def snap():
    pix=win.screen().grabWindow(int(win.winId()))
    assert not pix.isNull()
    k=pix.width()/win.width()
    checks=[]
    for rect in regions:
        part=pix.copy(*(round(k*v) for v in rect)).toImage().convertToFormat(QImage.Format_RGB32)
        checks.append(hashlib.sha256(part.constBits()).hexdigest()[:12])
    return checks
def ownArea(id):
    r=geometry(id)
    return (r['x']+3,r['y']+3,r['width']-6,r['height']-6)
def sliderGesture(id,last):
    rect=geometry(id)
    def xy(fraction):
        return (rect['x']+10+(rect['width']-20)*fraction,rect['y']+rect['height']*.5)
    mouse(*xy(.19),QEvent.MouseButtonPress)
    checks=[]
    for k in range(56):
        p=(k%28)/27
        mouse(*xy(p if k<28 else 1-p),QEvent.MouseMove)
        if k in [13,42]:QTest.qWait(240)
        checks.append(snap())
    mouse(*xy(last),QEvent.MouseMove)
    QTest.qWait(250)
    if id=='strength':
        win.grab().save(str(out/'while-dragging.png'))
        assert js("window.edits===0 && window.trialWrites===0"),js("JSON.stringify([window.edits,window.trialWrites])")
        assert js("$('level').value===$('strength').value")
    else:assert js("!window.sideWrites")
    mouse(*xy(last),QEvent.MouseButtonRelease)
    QTest.qWait(550)
    return [len(set(x)) for x in zip(*checks)]
try:
    until('!!window.ready')
    samples=[str(root/'测试记录'/'测试原件.pdf'),str(img)]
    js('dropInputs('+json.dumps(samples)+').then(()=>window.loaded=true)')
    until('!!window.loaded')
    QTest.qWait(300)
    assert js("$('method').value==='red'")
    js("$('method').value='paper';$('method').dispatchEvent(new Event('change'))")
    assert js("$('preview').getContext('2d').getImageData(890,1500,1,1).data[3]")>180
    # The change from red to paper repaints both previews. Finish that frame
    # before measuring the held pointer. No gesture frames are excluded.
    QTest.qWait(520)
    js("""window.edits=0;window.trialWrites=0;window.eventsQA=0
      $('strength').addEventListener('input',()=>window.eventsQA++)
      const qaPut=CanvasRenderingContext2D.prototype.putImageData
      const qaDraw=CanvasRenderingContext2D.prototype.drawImage
      CanvasRenderingContext2D.prototype.putImageData=function(...args){
        if(this.canvas.id==='preview')window.edits++
        return qaPut.apply(this,args)
      }
      CanvasRenderingContext2D.prototype.drawImage=function(...args){
        if(this.canvas.id==='trial')window.trialWrites++
        return qaDraw.apply(this,args)
      }""")
    regions=[(8,2,1110,41),ownArea('source'),ownArea('preview'),ownArea('trial')]
    result={'mode':js("$('display').textContent"),'strength':sliderGesture('strength',.79)}
    result['events']=js('window.eventsQA')
    result['writes']=[js('window.edits'),js('window.trialWrites')]
    result['value']=js("$('strength').value")
    print(result,flush=True)
    assert result['events']>35 and result['writes']==[1,1] and int(result['value'])>54
    assert js("$('preview').getContext('2d').getImageData(890,1500,1,1).data[3]")==0
    assert result['strength']==[1,1,1,1]
    js("$('apply').click()")
    until("!!$('sheet').dataset.key && all('img.mini').filter(i=>i.src).every(i=>i.complete) && $('sample').complete")
    QTest.qWait(850)
    js("""window.sideWrites=0
      new MutationObserver(q=>window.sideWrites+=q.length).observe($('thumbs'),{childList:true,subtree:true,attributes:true})""")
    regions=[(8,2,1110,41),ownArea('thumbs'),ownArea('stampActions')]
    for id in ['r','a']:
        result[id]=sliderGesture(id,.64)
        assert js("m()['"+id+"']===+$('"+id+"').value")
        assert result[id]==[1,1,1],(id,result[id])
    result['angle']=js('m().r')
    result['opacity']=js('m().a')
    assert result['angle']>10 and 45<result['opacity']<85
    js("$('undo').click()")
    assert js('m().a===100') and js('m().r')==result['angle']
    js("$('undo').click()")
    assert js('m().r===0')
    (out/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print('SLIDER PASS',result)
finally:
    win.allowed=True
    win.close()
    app.quit()
