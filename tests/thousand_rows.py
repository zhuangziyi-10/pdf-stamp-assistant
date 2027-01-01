"""Acceptance case 16. 200 visible, 300 manually hidden, 500 filtered out."""
from sheet_roundtrip import *
from workspace import Workspace
import shutil
def run(td):
    book=td/'原表.xlsx';images=td/'图片';images.mkdir()
    with xlsxwriter.Workbook(book) as b:
        s=b.add_worksheet('商品')
        s.write_row(0,0,['编号','筛选','图片'])
        s.autofilter(0,0,1000,2);s.filter_column(1,'x == 1')
        for n in range(1,1001):
            code=f'{n:06d}'
            Image.new('RGB',(100,52),(n%255,n//255,33)).save(images/(code+'.png'))
            s.write_string(n,0,code);s.write_number(n,1,int(n<=500))
            if n>200:s.set_row(n,22,None,{'hidden':True})
    s=Workspace()
    def cycle(complete):
        size=1000 if complete else 200
        cfg=dict(uid=1,file=str(book),title='商品',key=1,start=3,header=1,fields=[1],pic='')
        a=dict(insert=True,sheets=[cfg],all=complete,folder=str(images),prefix='',sep='_',suffix='',ext='')
        result=s.work('sheetPreview',a)
        assert len(result['items'])==size
        assert all(not i['issue'] for i in result['items'])
        out=s.work('sheetExport',dict(items=result['items'],floating=False,out=str(td)))
        assert out[0].get('count')==size,out
        cfg['file']=out[0]['path']
        with ZipFile(cfg['file']) as z:
            sh=loadsheets(z)['商品']
            assert sh.hidden==set(range(202,1002)) and sh.root.find('{*}autoFilter/{*}filterColumn') is not None
            assert {p['row'] for p in sh.pictures}==set(range(2,size+2))
        print('Insert PASS',size,flush=True)
        return cfg['file']
    cycle(False)
    filled=cycle(True)
    for complete,n in ((False,200),(True,1000)):
        cfg=dict(uid=2,file=filled,title='商品',key=1,start=3,header=1,fields=[1],pic='')
        args=dict(insert=False,sheets=[cfg],all=complete,prefix='',sep='_',suffix='',ext='png')
        result=s.work('sheetPreview',args)
        assert len(result['items'])==n
        assert [x['name'] for x in result['items']]==[f'{r:06d}.png' for r in range(1,n+1)]
        out=s.work('sheetExport',dict(items=result['items'],out=str(td)))
        assert len(out)==n and all(p.get('count')==1 for p in out)
        for r,it in enumerate(out,1):
            with Image.open(it['path']) as im:
                assert max(abs(a-b) for a,b in zip(im.getpixel((20,20)),(r%255,r//255,33)))<=4
        print('Extract PASS',n,flush=True)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as root:run(Path(root))
