"""Generate benign WPS legacy samples and verify the new editable copies."""
from pathlib import Path
import sys,tempfile,win32com.client,win32process
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from officehost import office_export
from zipfile import ZipFile
from sheetmedia import loadsheets
from docx import Document
def create(src,sheet):
    before=set(win32process.EnumProcesses())
    app=win32com.client.DispatchEx('ket.Application' if sheet else 'kwps.Application')
    docs=app.Workbooks if sheet else app.Documents
    assert not docs.Count
    opened=docs.Add()
    owned=False
    try:
        try:hwnd=int(app.Hwnd)
        except Exception:hwnd=int(opened.ActiveWindow.Hwnd)
        owned=win32process.GetWindowThreadProcessId(hwnd)[1] not in before
        assert owned
        app.DisplayAlerts=0
        if sheet:opened.Worksheets(1).Range('A1').Value='商品00123'
        else:opened.Content.Text='商品00123'
        opened.SaveAs(str(src),56 if sheet else 0)
    finally:
        opened.Close(0)
        if owned and not docs.Count:app.Quit()
def verify(td,ext):
    src=td/('示例.'+ext);out=src.with_suffix('.'+ext+'x')
    import pythoncom
    pythoncom.CoInitialize()
    try:create(src,ext=='xls')
    finally:pythoncom.CoUninitialize()
    office_export(src,out)
    if ext=='xls':
        with ZipFile(out) as z:assert next(iter(loadsheets(z).values())).values[1][1]=='商品00123'
    else:assert Document(out).paragraphs[0].text=='商品00123'
    print(ext,'PASS WPS old format',flush=True)
with tempfile.TemporaryDirectory() as folder:
    for ext in ['xls','doc']:verify(Path(folder),ext)
