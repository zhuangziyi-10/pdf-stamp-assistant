import sys,tempfile,docx,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from office_convert import convert
import pymupdf as pdf
from sheetmedia import loadsheets
from zipfile import ZipFile
from PIL import Image
with tempfile.TemporaryDirectory() as tmp:
    td=Path(tmp).resolve()
    for name,expected in [('采购合同',2),('付款审批表',2),('秋天的校园',1)]:
        src=td/(name+'.pdf')
        with pdf.open() as d:
            for n in (1,2):
                p=d.new_page(width=500,height=720)
                p.insert_text((50,60),name,fontname='china-s')
                p.insert_text((50,100),'第'+str(n)+'页内容可以直接编辑。',fontname='china-s')
            d.save(src)
        for mode,num in [('auto',expected),('edit',1),('layout',2)]:
            doc=docx.Document(convert(dict(file=str(src),fmt='docx',mode=mode))['paths'][0])
            assert len(doc.sections)==num,(name,mode,len(doc.sections))
            assert name in ''.join(p.text for p in doc.paragraphs)
        print(name,'PASS')
    src=td/'mixed.pdf'
    with pdf.open() as d:
        for n in range(3):
            p=d.new_page()
            img=io.BytesIO();Image.new('RGB',(100,50),['red','green','blue'][n]).save(img,'PNG')
            for r,row in enumerate([['商品编号','品名' if n<2 else '供应商','图片'],[f'0010{n+1}','示例','']]):
                for c,val in enumerate(row):
                    box=pdf.Rect(45+c*140,90+r*70,185+c*140,160+r*70)
                    p.draw_rect(box)
                    if val:p.insert_text((box.x0+5,box.y0+35),val,fontname='china-s' if not val.isascii() else 'helv')
                    else:p.insert_image(box+(10,10,-10,-10),stream=img.getvalue())
        d.save(src)
    for mode,num in [('auto',2),('page',3),('one',1)]:
        f=convert(dict(file=str(src),fmt='xlsx',tables=mode))['paths'][0]
        with ZipFile(f) as z:
            sh=loadsheets(z)
            assert len(sh)==num,(mode,list(sh))
            pics=[im for s in sh.values() for im in s.plan(1)]
            assert [im['code'] for im in pics]==['00101','00102','00103']
            for j,im in enumerate(pics):
                color=Image.open(io.BytesIO(z.read(im['path']))).convert('RGB').getpixel((30,20))
                assert color.index(max(color))==j
            if mode=='auto':assert sum(row.get(1)=='商品编号' for s in sh.values() for row in s.values.values())==2
            print('PASS',mode,num)

