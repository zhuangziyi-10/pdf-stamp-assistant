"""Windows desktop integration test. Use only temporary, generated workbooks."""
import tempfile
from sheet_roundtrip import *
import win32com.client,win32process,win32gui

def check():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        fixtures(root)
        old=set(win32process.EnumProcesses())
        app=win32com.client.DispatchEx('ket.Application')
        book=None
        try:
            hwnd=int(app.Hwnd)
            pid=win32process.GetWindowThreadProcessId(hwnd)[1]
            owned=pid not in old and app.Workbooks.Count==0
            print('WPS',app.Version,'isolated',owned,flush=True)
            if not owned:raise RuntimeError('No separate instance. Halt to protect existing windows.')
            app.Visible=False
            app.DisplayAlerts=False
            for name in ('wps','float'):
                book=app.Workbooks.Open(str(root/(name+'.xlsx')),0,True)
                s=book.Worksheets(1)
                print(name,'D2',s.Range('D2').Formula,'E2',s.Range('E2').Value,'shapes',s.Shapes.Count,flush=True)
                s.Range('B2').Value='已编辑'
                dest=root/(name+'-saved.xlsx')
                book.SaveAs(str(dest),51)
                book.Close(False);book=None
                inspect(dest)
                with ZipFile(dest) as z:assert loadsheets(z)['产品'].values[2][2]=='已编辑'
                print(name,'WPS edit save re-read PASS',flush=True)
            for jpg in root.glob('*.jpg'):jpg.unlink()
            book=app.Workbooks.Open(str(root/'wps-saved.xlsx'),0,True)
            s=book.Worksheets(1)
            s.Rows(3).Hidden=False
            s.Range('A2:F3').Sort(s.Range('A2'),2)
            assert str(s.Range('A2').Value)=='00102'
            assert 'DISPIMG' in s.Range('D2').Formula
            s.Range('A1:F3').AutoFilter(1,'00102')
            assert s.Rows(3).Hidden
            dest=root/'sorted.xlsx'
            book.SaveAs(str(dest),51)
            book.Close(False);book=None
            with ZipFile(dest) as z:
                sheet=loadsheets(z)['产品']
                assert [x['code'] for x in sheet.plan(1)]==['00102']
                for it in sheet.plan(1,all_rows=True):
                    blue=Image.open(io.BytesIO(z.read(it['path']))).convert('RGB').getpixel((50,30))[2]>180
                    assert blue==(it['code']=='00102')
            print('PASS sorting and filtering in WPS after removal of source images')
        finally:
            if book is not None:book.Close(False)
            if 'owned' in locals() and owned and not app.Workbooks.Count:app.Quit()

if __name__=='__main__':check()
