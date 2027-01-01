"""Local export through an isolated WPS automation instance. Never attach to a user's session."""
from pathlib import Path
from zipfile import ZipFile
from sheetmedia import xml
import pythoncom,win32process,win32com.client

def verify_local(path):
    if path.suffix.lower() not in ('.xlsx','.docx'):return
    with ZipFile(path) as z:
        for entry in z.namelist():
            if entry.lower().endswith('vbaproject.bin') or entry.startswith(('xl/externalLinks/','xl/queryTables/','xl/connections.xml')):
                raise ValueError('请先移除宏或外部数据连接，再另存副本')
            if entry.endswith('.rels'):
                for r in xml(z.read(entry)):
                    if r.get('TargetMode')=='External' and not r.get('Type','').endswith('/hyperlink'):
                        raise ValueError('文档包含外部内容，请先另存为仅含本地资源的副本')
def office_export(src,dest,ms=False):
    src=Path(src).resolve();dest=Path(dest).resolve()
    if dest.exists():raise FileExistsError(dest)
    verify_local(src)
    sheet=src.suffix.lower() in ('.xls','.xlsx')
    if sheet and dest.suffix not in ('.pdf','.xlsx') or not sheet and dest.suffix not in ('.pdf','.docx'):
        raise ValueError('不支持此目标格式')
    prog=(('Excel.Application' if sheet else 'Word.Application') if ms else ('ket.Application' if sheet else 'kwps.Application'))
    app=opened=None;owned=False
    pythoncom.CoInitialize()
    try:
        old=set(win32process.EnumProcesses())
        try:app=win32com.client.DispatchEx(prog)
        except Exception as exc:raise RuntimeError('本机无法启动 '+prog+'，请核实办公软件安装和本地接口') from exc
        docs=app.Workbooks if sheet else app.Documents
        if docs.Count:raise ValueError('检测到已有办公窗口，已取消本次自动操作')
        try:pid=win32process.GetWindowThreadProcessId(int(app.Hwnd))[1]
        except Exception:
            # Some word processors only expose a window handle after creating a blank document.
            blank=docs.Add()
            try:pid=win32process.GetWindowThreadProcessId(int(blank.ActiveWindow.Hwnd))[1]
            finally:blank.Close(0)
        owned=pid not in old and not docs.Count
        if not owned:raise ValueError('无法建立独立办公窗口，已停止，避免影响其他文档')
        app.Visible=False
        app.DisplayAlerts=False if sheet else 0
        try:app.AutomationSecurity=3
        except Exception:
            if src.suffix.lower() in ('.doc','.xls'):raise ValueError('本机接口不支持禁用宏，无法安全处理旧格式')
        if sheet:
            opened=docs.Open(str(src),0,True)
            if dest.suffix=='.pdf':opened.ExportAsFixedFormat(0,str(dest))
            else:opened.SaveAs(str(dest),51)
        else:
            opened=docs.Open(str(src),False,True,False)
            if dest.suffix=='.pdf':opened.ExportAsFixedFormat(str(dest),17)
            else:opened.SaveAs(str(dest),12)
        if not dest.exists() or not dest.stat().st_size:raise ValueError('办公程序没有生成输出文件')
    finally:
        try:
            if opened is not None:opened.Close(0)
        finally:
            if owned and not docs.Count:app.Quit()
            opened=app=None
            pythoncom.CoUninitialize()
