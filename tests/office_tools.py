from pathlib import Path
import sys,tempfile,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from office_convert import convert,pdf,csv
from workspace import Workspace
from sheetmedia import loadsheets,ZipFile
from PIL import Image
from pdftools import preview

def checks(folder):
    img=folder/'00101.png'
    Image.new('RGB',(600,400),'red').save(img)
    def call(f,fmt,**kw):
        a=dict(file=str(f),fmt=fmt,**kw)
        return [Path(x) for x in convert(a)['paths']]
    src=call(img,'pdf',group=[str(img),str(img)])[0]
    src2=folder/'sample.pdf'
    with pdf.open(src) as d:
        for i,p in enumerate(d):
            p.insert_text((20,40),f'PAGE {i+1}')
        d[1].set_rotation(90)
        d.save(src2)
    digest=hashlib.sha256(src2.read_bytes()).digest()
    for fmt in ('jpg','png','tiff','pictures'):
        assert len(call(src2,fmt))==2
    for fmt in ('txt','md'):
        assert 'PAGE 2' in call(src2,fmt)[0].read_text('utf-8-sig')
    for opt in [dict(text='内部样例',tile=True,number=True,total=True,cover=True),
                dict(image=str(img),opacity=40,cover=True,number=True,numberAt='top0')]:
        preview(dict(fmt='decorate',file=str(src2),index=1,opt=opt))
        with pdf.open(call(src2,'decorate',opt=opt)[0]) as d:
            assert 'PAGE 1' in d[0].get_text() and len(d[0].get_image_info())==1
            assert len(d[1].get_image_info())>=2 and '1' in d[1].get_text()
    with pdf.open(call(src2,'pages',order=[1,0],angles={'1':90})[0]) as d:
        assert d[0].rotation==180 and 'PAGE 2' in d[0].get_text()
    assert hashlib.sha256(src2.read_bytes()).digest()==digest
    sample=folder/'sample.csv'
    sample.write_text('编号,名称,说明\r\n00102,商品,"长,句子"\r\n00103,样本,"多行\r\n文字"\r\n',encoding='utf-8-sig',newline='')
    book=call(sample,'xlsx')[0]
    result=call(book,'csv')[0]
    assert list(csv.reader(result.read_text('utf-8-sig').splitlines(True)))==list(csv.reader(sample.read_text('utf-8-sig').splitlines(True)))
    ws=Workspace()
    got=ws.work('officeConvert',dict(file=str(src2),fmt='txt'))
    assert 'PAGE 1' in Path(got['paths'][0]).read_text('utf-8-sig')
    print('PASS 3 image formats, independent pictures, image group, text, MD, rotated pages, stamps, pagination, CSV, process')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:checks(Path(tmp))
