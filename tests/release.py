"""Run the actual Qt bridge and PDF renderer. Use private test settings only."""
import os,time,sys,json,io,base64,hashlib,tempfile
from pathlib import Path
from PIL import Image,ImageChops
import pymupdf as pdf
root=Path.cwd()
folder=root/'测试记录'/'release'
folder.mkdir(parents=True,exist_ok=True)
out=Path(tempfile.mkdtemp(dir=folder))
os.environ['LOCALAPPDATA']=str(out)
base=root/'app'
sys.path.insert(0,str(base))
f=base/'main.py'
ns={'__file__':str(f),'__name__':'__main__'}
exec(compile(f.read_text('utf8').split("if '--smoke'")[0],str(f),'exec'),ns)
from PySide6.QtCore import Qt,QTimer,QPointF,QEvent
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QMessageBox
from PySide6.QtTest import QTest
win,app=ns['win'],ns['app']
app.setQuitOnLastWindowClosed(False)
win.setAttribute(Qt.WA_DontShowOnScreen,True)
win.resize(1300,850)
win.show()
def js(code):
    result=[]
    win.page().runJavaScript(code,result.append)
    deadline=time.monotonic()+20
    while not result:
        if time.monotonic()>deadline:raise TimeoutError(code[:120])
        QTest.qWait(10)
    return result[0]
def until(code):
    end=time.monotonic()+18
    while not js(code):
        if time.monotonic()>end:
            raise TimeoutError(code+str(js("document.body.innerText.slice(-260)")))
        QTest.qWait(40)
def task(code):
    js("window.ended=false;window.failure='';(async()=>{"+code+"})().catch(e=>window.failure=String(e)).finally(()=>window.ended=true)")
    until('window.ended')
    assert not js('window.failure'),js('window.failure')
def click(id):
    js("$('"+id+"').click()");QTest.qWait(80)
def grab(name):
    QTest.qWait(300)
    assert win.grab().save(str(root/name))
def width(n):
    js("$('vw').value="+str(n)+";$('vw').dispatchEvent(new Event('change'))")
paths=[]
for i,title in enumerate(['采购清单','验收记录','入库清单']):
    p=out/(title+'.pdf')
    with pdf.open() as doc:
        for pageNo in (1,2):
            pg=doc.new_page()
            def label(x,y,s,size=12):
                pg.insert_text((x,y),s,fontsize=size,fontname='china-s',color=(.1,.18,.25))
            label(47,56,'示例文件    /    仅用于软件测试',11)
            label(218,119,title+'（样本）',19)
            pg.draw_line((47,74),(545,74),color=(.15,.4,.4))
            label(47,164,'项目名称     办公用品采购             单据编号     DEMO-00'+str(i+1))
            label(47,192,'经办部门     办公室                   页码         '+str(pageNo)+' / 2')
            for j in range(8):
                pg.draw_rect(pdf.Rect(48,234+37*j,545,271+37*j),color=(.75,.8,.83),width=.8,fill=(.91,.95,.96) if j==0 else None)
                for x in (119,340,431):pg.draw_line((x,234+37*j),(x,271+37*j),color=(.75,.8,.83),width=.8)
                row=['序号','物品名称','单位','数量'] if not j else [str(j),['','打印纸','文件夹','签字笔','笔记本','档案袋','装订夹','便签纸'][j],'件',str(3*j)]
                for x,val in zip((65,145,365,455),row):label(x,257+37*j,val)
            label(49,602,'以上信息已核对。请在指定位置签字并盖章。')
            label(49,683,'经办人   ________________')
            label(320,683,'确认单位（盖章）')
            label(320,747,'日期       年      月      日')
            label(48,790,'DEMO    /    本页所有内容均为虚构示例',10)
        doc.save(p)
    paths.append(str(p))
hashes=[hashlib.sha256(Path(p).read_bytes()).digest() for p in paths]
until('window.ready===true')
task("await dropInputs("+json.dumps(paths+[str(root/'测试记录'/'白底样章.tiff')])+")")
click('apply')
assert js("closeState()==='dirty'")
js("Object.assign(m(),{x:134,y:221,scope:'all'});sync()")
width(45);click('sealsTab')
task('await preview(true)')
until("document.querySelectorAll('.proofButton img').length===3")
js("all('.selected')[2].click();all('.adjustOne')[1].click()")
until("active===docs[1]&&doc===active")
width(35)
task('await preview(false)')
js("all('.adjustOne')[0].click()")
until("!modal.open")
assert js('m().w===35')
width(31)
task('await preview(false)')
assert js('queue[0].marks[0].w===31')
click('close')
task('await preview(true)')
until("document.querySelectorAll('.proofButton img').length===3")
assert js("JSON.stringify(queue.map(q=>[q.checked,q.marks[0].w]))")=='[[true,45],[true,31],[false,45]]'
grab('批量预览.png')
js("all('.proofButton')[1].click()")
until("!!document.querySelector('#proofStage img')")
click('morePage')
until("!!document.querySelector('#proofStage img')")
grab('逐页核对.png')
click('backList');until("!all('.selected')[2].checked")
click('run');until("!!$('csv')")
files=json.loads(js("JSON.stringify(queue.map(q=>q.result||null))"))
assert files[2] is None and not (out/'已盖章/入库清单_已盖章.pdf').exists()
for i,file in enumerate(files[:2]):
    with pdf.open(file) as d:
        for pg in d:
            box=pdf.Rect(pg.get_image_info()[0]['bbox'])
            assert abs(box.width*25.4/72-[45,31][i])<.02
            assert abs(box.x0*25.4/72-134)<.02
            assert pg.get_text().strip()
assert [hashlib.sha256(Path(p).read_bytes()).digest() for p in paths]==hashes
print('REAL BATCH PASS',flush=True)
click('close')
assert js("closeState()==='clean'")
click('history');until("all('.logTable tbody tr').length===2")
click('clearLog');click('confirmClear');until("!!$('logEnabled')&&!all('.logTable tbody tr').length")
click('close')
assert not ns['history']('logs',None)
task("await switchDoc(docs[0],false,0)")
until("$('sheet').dataset.key===doc.path+'#0'")
click('sealsTab');QTest.qWait(2300)
grab('工作台.png')
js("Object.assign(m(),{x:111,y:160,r:23,a:88});sync()")
for seam in [False,True]:
    if seam:js("m().scope='seam';sync()")
    task("const q=plan(doc,marks);window.proofSample=await proofPage({...q,sheetNums:[0,1]},0,1040);window.proofExport=await call('export',{...doc,marks:q.marks,cert:false,out:"+json.dumps(str(out/('seam.pdf' if seam else 'rot.pdf')))+"})")
    preview=Image.open(io.BytesIO(base64.b64decode(js('window.proofSample.src').split(',')[1]))).convert('RGB')
    with pdf.open(js('window.proofExport')) as d:
        pg=d[0];scale=1040/max(pg.rect.width,pg.rect.height)
        pix=pg.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB)
        compare=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
        assert not ImageChops.difference(preview,compare).getbbox()
print('PROOF AND LOG PASS',flush=True)
test_password='demo-vault-qa-12'
assert ns['vault'].is_relative_to(out)
ns['ask']=lambda *args,**kwargs:test_password
click('fav');until("!!$('store')")
js("$('nv').value='TEST-RECENT-12'")
click('store');until("!modal.open")
for button in ('.pick','.recentSeal'):
    click('lib');until("!!document.querySelector('"+button+"')")
    js("document.querySelector('"+button+"').click()")
    until("!modal.open&&marks.length===2&&m().private")
    click('lock');until('marks.length===1&&!m().private&&!library.length')
entries,key,salt=ns['vaultopen'](ns['vault'],test_password)
assert entries[0]['lastUse']>0 and entries[0]['name']=='TEST-RECENT-12'
assert b'TEST-RECENT-12' not in ns['vault'].read_bytes()
click('lib');until("!!document.querySelector('.recentSeal')")
entries[0]['name']='UPDATED-IN-OTHER-WINDOW'
ns['vaultsave'](ns['vault'],entries,key,salt)
task("try{await call('setvault',library)}catch(e){if(String(e).includes('其他窗口'))return;throw e}throw Error('stale update accepted')")
assert ns['vaultopen'](ns['vault'],test_password)[0]==entries
click('lockNow');until("!modal.open")
print('ENCRYPTED RECENT AND STALE UPDATE PASS',flush=True)
js("m().scope='one';m().r=0;sync()")
r=json.loads(js("JSON.stringify(document.querySelector('.onpaper').getBoundingClientRect())"))
view=win.focusProxy()
pt=QPointF(r['x']+5,r['y']+5)
for typ in (QEvent.MouseButtonPress,QEvent.MouseButtonRelease):
    buttons=Qt.RightButton if typ==QEvent.MouseButtonPress else Qt.NoButton
    app.sendEvent(view,QMouseEvent(typ,pt,pt,view.mapToGlobal(pt),Qt.RightButton,buttons,Qt.NoModifier))
    QTest.qWait(70)
assert js("!$('contextMenu').hidden")
js('hideMenu()')
def testClose(action):
    seen=[]
    def dismiss():
        box=app.activeModalWidget()
        if isinstance(box,QMessageBox):
            seen.append(box.text())
            next(b for b in box.buttons() if action in b.text()).click()
    timer=QTimer();timer.timeout.connect(dismiss);timer.start(75)
    win.close();QTest.qWait(540);timer.stop()
    assert seen,action
testClose('返回编辑')
assert win.isVisible() and js('marks.length===1')
testClose('放弃修改')
assert not win.isVisible()
print('NATIVE MENU AND CLOSE PASS')
app.quit()
