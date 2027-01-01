"""Acceptance 04. Compare actual output pixels with independent expected row mappings."""
import sys,tempfile,hashlib
from pathlib import Path
from PIL import Image
import xlsxwriter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from workspace import Workspace

def test(root):
    src=root/'跨行产品.xlsx'
    colors=['#AA0000','#00BB00','#0000CC','#FFDD00']
    for i,color in enumerate(colors):
        Image.new('RGB',(30,40),color).save(root/f'{i}.png')
    with xlsxwriter.Workbook(src) as b:
        fmt=b.add_format({'num_format':'00000'})
        for k in range(2):
            sh=b.add_worksheet(['商品','附件'][k])
            sh.write_row(0,0,['商品编号','图片','图片2'])
            for r in range(1,9):
                sh.set_row_pixels(r,40)
                if r!=7:sh.write_number(r,0,100+min(r,6)+k*100,fmt)
            # Occupy 8 pixels of row 2 and 32 of row 3.
            sh.insert_image(1,1,str(root/'0.png'),{'y_offset':32})
            sh.insert_image(2,2,str(root/'1.png'))
            # Exactly half in rows 4 and 5, expect visible review warning.
            sh.insert_image(3,1,str(root/'2.png'),{'y_offset':20})
            for r,img in [(5,0),(6,3),(7,1),(8,2)]:
                sh.insert_image(r,1,str(root/f'{img}.png'))
    before=hashlib.sha256(src.read_bytes()).digest()
    ws=Workspace()
    cfg=ws.work('sheetInfo',[str(src)])
    assert len(cfg)==2 and all(x['key']==1 and x['pics']==[2,3] for x in cfg),cfg
    for i,x in enumerate(cfg):x.update(uid=str(i),pic='',fields=[1])
    job=dict(sheets=cfg,insert=False,all=False,sep='_',prefix='',suffix='',ext='')
    result=ws.work('sheetPreview',job)
    assert not result['warnings'],result['warnings']
    assert len(result['items'])==14
    ws.work('sheetReset',{})
    assert not ws.review and not (root/'已提取图片').exists()
    rows=ws.work('sheetPreview',job)['items']
    for i in range(2):
        group=[x for x in rows if x['uid']==str(i)]
        assert [x['row'] for x in group]==[3,3,4,6,7,8,9]
        assert '确认对应行' in group[2]['issue']
        assert all('编号重复' in group[j]['issue'] for j in (4,6))
        assert '缺少编号' in group[5]['issue']
        assert [x['name'] for x in group[:2]]==[f'00{i+1}02-{n}.png' for n in (1,2)]
    exports=ws.work('sheetExport',dict(items=rows,out=''))
    assert len(exports)==14 and all('path' in e for e in exports),exports
    paths=[Path(e['path']) for e in exports]
    assert len(set(paths))==14
    for r,path,color in zip(rows,paths,[0,1,2,0,3,1,2]*2):
        assert path.relative_to(root/'已提取图片'/src.stem).parts[0]==r['title']
        assert (path.parent.name=='异常图片')==(r['row']==8)
        assert path.read_bytes()==(root/f'{color}.png').read_bytes()
    assert before==hashlib.sha256(src.read_bytes()).digest()
    print('PASS 14 results, 2 sheets, 8:32 and 20:20 overlap, duplicate/blank, preview cancellation, source unchanged')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:test(Path(d))
