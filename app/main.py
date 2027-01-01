import sys
def local_files_only(event,args):
    # asyncio on Windows builds a local socket pair to wake its event loop.
    if event=='socket.connect' and isinstance(args[1],tuple) and args[1][0] in ('127.0.0.1','::1'):
        return
    if event in ('socket.connect','socket.sendto','socket.gethostbyname','socket.gethostbyaddr','socket.getaddrinfo'):
        raise PermissionError('本地模式已阻止网络访问')
sys.addaudithook(local_files_only)
if '--office-worker' in sys.argv:
    import os
    if sys.stdout is None:sys.stdout=open(os.devnull,'w',encoding='utf8')
    if sys.stderr is None:sys.stderr=open(os.devnull,'w',encoding='utf8')
    from office_convert import run_worker
    run_worker()
    sys.exit(0)
from engine import *
import sys,subprocess,sqlite3
from contextlib import closing
if '--self-test' in sys.argv:
    import traceback
    with open('self-test.txt','w',encoding='utf8') as log:
        sys.stdout=sys.stderr=log
        try:import test_engine
        except Exception:traceback.print_exc();sys.exit(1)
    sys.exit(0)
home=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'SignPDF-Local-CN'
home.mkdir(parents=True,exist_ok=True)
render_pref=home/'render-v11.txt'
try:
    software=render_pref.read_bytes()!=b'native'
except OSError:
    software=True
if '--native-render' in sys.argv:software=False
if '--software-render' in sys.argv:software=True
# The Qt scene graph and Chromium use separate switches. Set both before Qt starts.
if software:
    os.environ['QT_QUICK_BACKEND']='software'
    os.environ['QTWEBENGINE_CHROMIUM_FLAGS']=(os.getenv('QTWEBENGINE_CHROMIUM_FLAGS','')+' --disable-gpu').strip()
from PySide6.QtCore import QObject,Slot,QUrl,QTimer,Qt,QEvent
from PySide6.QtWidgets import QApplication,QFileDialog,QInputDialog,QLineEdit,QMessageBox
from PySide6.QtGui import QIcon,QImage,QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWebChannel import QWebChannel
base=Path(__file__).resolve().parent
vault=home/'seals.bin';prefs=home/'settings.json'
def ask(label,secret=True):
    v,ok=QInputDialog.getText(win,'PDF 盖章助手',label,QLineEdit.Password if secret else QLineEdit.Normal)
    if not ok:raise ValueError('已取消')
    return v
def imagefile(p):
    if p.lower().endswith('.svg'):
        r=QSvgRenderer(p);check(r.isValid(),'SVG 格式异常')
        img=QImage(r.defaultSize().scaled(1600,1600,Qt.KeepAspectRatio),QImage.Format_RGBA8888)
        img.fill(Qt.transparent);q=QPainter(img);r.render(q);q.end()
        im=Image.frombytes('RGBA',(img.width(),img.height()),bytes(img.bits()))
    else:
        with Image.open(p) as inp:
            if getattr(inp,'n_frames',1)>1:
                n,ok=QInputDialog.getInt(win,'选择图片页','页码',1,1,inp.n_frames)
                if not ok:return
                inp.seek(n-1)
            im=ImageOps.exif_transpose(inp).convert('RGBA')
    im.thumbnail((3600,3600),Image.Resampling.LANCZOS)
    return dict(src=url(png(im)),name=Path(p).name)
def history(action,entry):
    with closing(sqlite3.connect(home/'activity-v12.sqlite',timeout=2)) as db,db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY,stamp_time TEXT,docname TEXT,seals TEXT,pages TEXT,status TEXT)")
        if action=='clearLog':
            db.execute('DELETE FROM log')
        elif action=='record':
            name,stamps,pages,status=entry
            db.execute("INSERT INTO log VALUES(NULL,datetime('now','localtime'),?,?,?,?)",
                       (Path(name).name,stamps[:1024],pages[:1024],status[:30]))
            db.execute("DELETE FROM log WHERE id NOT IN (SELECT id FROM log ORDER BY id DESC LIMIT 500)")
        else:
            return db.execute('SELECT stamp_time,docname,seals,pages,status FROM log ORDER BY id DESC').fetchall()

class DeskWindow(QWebEngineView):
    closePending=False
    allowed=False
    def closeEvent(self,event):
        if self.allowed or '--smoke' in sys.argv:
            return super().closeEvent(event)
        event.ignore()
        if not self.closePending:
            self.closePending=True
            self.page().runJavaScript("typeof closeState==='function'?closeState():'empty'",self.finishClose)
    def finishClose(self,state):
        self.closePending=False
        if state=='busy':
            QMessageBox.information(self,'正在处理','请等待当前文件处理结束。批量任务可先停止，再退出。')
            return
        if state not in ('empty','clean'):
            box=QMessageBox(self)
            box.setWindowTitle('退出 PDF 盖章助手')
            box.setIcon(QMessageBox.Warning)
            box.setText('还有未导出的修改，退出后将丢失。')
            box.setInformativeText('请返回编辑并导出需要保留的文件。')
            keep=box.addButton('返回编辑',QMessageBox.RejectRole)
            discard=box.addButton('放弃修改并退出',QMessageBox.DestructiveRole)
            box.setDefaultButton(keep)
            box.setEscapeButton(keep)
            box.exec()
            if box.clickedButton()!=discard:return
        self.allowed=True
        self.close()

class Bridge(QObject):
    def eventFilter(self,obj,event):
        if event.type() in (QEvent.DragEnter,QEvent.DragMove,QEvent.Drop) and event.mimeData().hasUrls():
            paths=[u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            if paths:
                event.acceptProposedAction()
                if event.type()==QEvent.Drop:win.page().runJavaScript("dropInputs("+json.dumps(paths)+")")
                return True
        return False
    signer=None
    safe=None
    vaultVersion=None
    @Slot(str,result=str)
    def call(self,req):
        try:
            op,a=json.loads(req)
            return json.dumps({'v':self.run(op,a)},ensure_ascii=False)
        except Exception as e:
            return json.dumps({'error':str(e)[:350] or '处理失败，请检查文件格式和权限'},ensure_ascii=False)
    def run(self,op,a):
        if op=='pickBooks':return QFileDialog.getOpenFileNames(win,'选择工作簿','','Excel 工作簿 (*.xlsx)')[0]
        if op=='pickOffice':return QFileDialog.getOpenFileNames(win,'选择文件','','文档和图片 (*.pdf *.doc *.docx *.xls *.xlsx *.csv *.ofd *.png *.jpg *.jpeg *.tiff *.tif *.bmp *.webp *.gif)')[0]
        if op=='markFile':return QFileDialog.getOpenFileName(win,'选择水印图片','','图片 (*.png *.jpg *.jpeg *.bmp *.tiff *.tif *.webp)')[0]
        if op=='officePolicy':
            from officepolicy import policy,location
            if a in ('allow','deny','ask'):
                atomic(location(),a.encode('utf8'),True)
            return policy()
        if op in ('sheetInfo','sheetReset','sheetPreview','sheetExport','jobStatus','officeConvert'):
            if not hasattr(self,'workspace'):
                from workspace import Workspace
                self.workspace=Workspace()
            return self.workspace.dispatch(op,a)
        if op in ('record','logs','clearLog'):return history(op,a)
        if op=='proof':return proof(a)
        if op=='display':
            if a in ('native','software'):
                atomic(render_pref,a.encode('ascii'),True)
            return 'software' if software else 'native'
        if op=='dropped':return imagefile(a)
        if op=='prefs':
            if a:atomic(prefs,json.dumps(a).encode(),True)
            return json.loads(prefs.read_bytes()) if prefs.exists() else {}
        if op=='folder':return QFileDialog.getExistingDirectory(win,'选择文件夹')
        if op=='choose':return QFileDialog.getOpenFileNames(win,'添加 PDF','','PDF (*.pdf)')[0]
        if op=='list':return [str(p) for p in Path(a).glob('*.pdf') if p.is_file() and p.parent.name!='已盖章']
        if op=='inspect':return inspectfile(a)
        if op=='read':
            check(Path(a).suffix.lower()=='.pdf' and Path(a).is_file(),'仅能打开导出的 PDF')
            os.startfile(os.path.abspath(a));return
        if op=='render':return rendered(*a)
        if op=='locate':
            check(Path(a).exists(),'路径不存在')
            subprocess.Popen(['explorer.exe','/select,',os.path.normpath(a)])
            return
        if op=='path':
            p=Path(a[0])
            return str((Path(a[1]) if a[1] else p.parent/'已盖章')/(p.stem+'_已盖章.pdf'))
        if op=='dest':
            f=QFileDialog.getSaveFileName(win,'另存 PDF',a,'PDF (*.pdf)')[0]
            if f:return str(Path(f).with_suffix('.pdf'))
        if op=='image':
            f=QFileDialog.getOpenFileName(win,'导入印章','','图片 (*.tif *.tiff *.jpg *.jpeg *.png *.bmp *.webp *.gif *.svg)')[0]
            if f:return imagefile(f)
        if op=='saveimg':
            f=QFileDialog.getSaveFileName(win,'透明 PNG 不受印章库密码保护','印章.png','PNG (*.png)')[0]
            if f:return atomic(Path(f).with_suffix('.png'),decode(a))
        if op=='unlock':
            if self.safe is not None and (not vault.exists() or digest(vault.read_bytes())!=self.vaultVersion):
                self.safe=None
            if self.safe is None:
                pw=ask('输入印章库密码' if vault.exists() else '首次使用请设置印章库密码（至少 8 位，请妥善保管）')
                if not vault.exists():check(pw==ask('再次输入密码'),'两次密码不一致')
                self.safe=vaultopen(vault,pw)
                self.vaultVersion=digest(vault.read_bytes())
            return self.safe[0]
        if op=='lock':self.safe=None;self.signer=None;return
        if op=='setvault':
            check(self.safe,'印章库已锁定')
            if not vault.exists() or digest(vault.read_bytes())!=self.vaultVersion:
                self.safe=None
                raise ValueError('其他窗口已更新印章库，请重新打开印章库，以免覆盖较新的收藏。')
            vaultsave(vault,a,*self.safe[1:])
            self.vaultVersion=digest(vault.read_bytes())
            self.safe=(a,*self.safe[1:]);return
        if op=='cert':
            if a=='new':
                name=ask('自签名证书持有人（仅供测试，不证明单位授权）',False)
                pw=ask('新证书密码（至少 8 位）')
                check(pw==ask('再次输入密码'),'两次密码不一致')
                f=QFileDialog.getSaveFileName(win,'请妥善保管证书和私钥','试签证书.p12','证书 (*.p12)')[0]
                if not f:return
                f=atomic(Path(f).with_suffix('.p12'),makecert(name,pw))
            else:
                f=QFileDialog.getOpenFileName(win,'选择签名证书','','证书 (*.p12 *.pfx)')[0]
                if not f:return
                pw=ask('请输入证书密码')
            self.signer,label=loadcert(f,pw)
            return label
        if op=='export':
            if a['cert']:check(self.signer,'请重新选择证书')
            return export(a,self.signer if a['cert'] else None)
        if op=='csv':
            f=QFileDialog.getSaveFileName(win,'导出处理清单','处理结果.csv','CSV (*.csv)')[0]
            if not f:return
            buf=io.StringIO(newline='')
            w=csv.writer(buf)
            for row in a:w.writerow([("'"+v if v.lstrip().startswith(('=','+','-','@')) else v) for v in row])
            return atomic(Path(f).with_suffix('.csv'),buf.getvalue().encode('utf-8-sig'))
app=QApplication(sys.argv)
app.setApplicationName('全能办公助手')
win=DeskWindow();win.resize(1320,900);win.setMinimumSize(970,660)
win.setWindowTitle('全能办公助手 V2.0  ·  本地测试版')
win.setWindowIcon(QIcon(str(base/'seal.ico')))
win.setContextMenuPolicy(Qt.NoContextMenu)
win.setAcceptDrops(True)
ch=QWebChannel();bridge=Bridge();ch.registerObject('backend',bridge);win.page().setWebChannel(ch)
app.installEventFilter(bridge)
win.settings().setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls,False)
win.setUrl(QUrl.fromLocalFile(str(base/'index.html')))
if '--smoke' in sys.argv:
    win.setAttribute(Qt.WA_DontShowOnScreen, True)
    win.show()
    if '--fixtures' in sys.argv:
        def starttest(ok):
            paths=[str(Path('测试记录',n).resolve()) for n in ['测试原件.pdf','白底样章.tiff' if '--white' in sys.argv else '透明样章.tif']]
            win.page().runJavaScript("setTimeout(()=>testFlow("+json.dumps(paths)+"),500)")
        win.loadFinished.connect(starttest)
    def smoke():
        def done(v):
            if '--fixtures' in sys.argv and smoke.tries<40:
                if not v or json.loads(v)[2] is None:
                    smoke.tries+=1
                    QTimer.singleShot(800,smoke)
                    return
            win.grab().save('app-preview.png')
            Path('smoke.json').write_text(json.dumps(v,ensure_ascii=False),encoding='utf8')
            app.quit()
        win.page().runJavaScript("JSON.stringify([document.body.innerText.slice(0,320),window.ready,window.testResult])",done)
    smoke.tries=0
    QTimer.singleShot(9500,smoke)
else:win.showMaximized()
sys.exit(app.exec())
