import sys, tempfile, hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from sheetwrite import *
import xlsxwriter

def fixtures(folder):
    folder.mkdir(exist_ok=True,parents=True)
    paths=[]
    for j,c in enumerate(('red','green','blue')):
        path=folder/['00101-1.jpg','00101-2.jpg','00102.jpg'][j]
        Image.new('RGB',(2000,1000),c).save(path)
        paths.append(path)
    src=folder/'source.xlsx'
    with xlsxwriter.Workbook(src) as b:
        s=b.add_worksheet('产品')
        s.set_column('D:F',22)
        s.write_row(0,0,['商品编号','名称','备注','图片','公式'])
        s.write(1,0,101,b.add_format({'num_format':'00000'}));s.set_row(1,60)
        s.write_formula(1,4,'=2+3',None,5)
        s.write(2,0,'00102');s.set_row(2,60,None,{'hidden':True})
    with ZipFile(src) as z:
        sh=loadsheets(z)['产品']
        plan,_=match(sh,paths,1,4)
        assert [(p['row'],p['col']) for p in plan]==[(2,4),(2,6)]
        plan,unused=match(sh,paths,1,4,all_rows=True)
        assert not unused and len(plan)==3
    for mode in ['wps','float']:
        dst=folder/(mode+'.xlsx')
        writebook(src,dst,{'产品':plan},mode=='float')
        inspect(dst)
    with xlsxwriter.Workbook(folder/'native.xlsx') as b:
        s=b.add_worksheet('测试');s.write(0,0,'商品编号')
        for i,key in enumerate(['001','002','002',''],1):
            s.write(i,0,key);s.embed_image(i,1,str(paths[0]))
    with ZipFile(folder/'native.xlsx') as z:
        s=loadsheets(z)['测试']
        items=s.plan(1)
        assert len(items)==4 and len({x['path'] for x in items})==1
        assert [bool(p['issues']) for p in items]==[False,True,True,True]
    print('PASS WPS, floating, Excel embedded, duplicate, blank, hidden rows, multi-image, formula')
def inspect(dst):
    with ZipFile(dst) as z:
        s=loadsheets(z)['产品']
        assert s.suggest()['key']==1
        assert len(s.plan(1))==2 and len(s.plan(1,all_rows=True))==3,(s.pictures,s.warnings)
        names=[x['name'] for x in s.plan(1)]
        assert [x.replace('.jpeg','.jpg') for x in names]==['00101-1.jpg','00101-2.jpg'],names
        assert s.root.find('.//{*}c[@r="E2"]/{*}f').text=='2+3'
        assert s.heights[2]==60 and s.widths[4]>21
        for p in s.pictures:assert Image.open(io.BytesIO(z.read(p['path']))).size==(1600,800)
if __name__=='__main__':
    if len(sys.argv)>1:fixtures(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as d:fixtures(Path(d))
