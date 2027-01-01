import sys,tempfile,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from layoutread import *
from documentout import *
from sheetmedia import loadsheets
from zipfile import ZipFile
from PIL import ImageDraw,ImageFont

def test(td):
    doc=fitz.open()
    img=io.BytesIO();Image.new('RGB',(100,50),'blue').save(img,'PNG')
    for i in range(2):
        page=doc.new_page()
        page.insert_text((85,50),'产品清单',fontname='china-s',fontsize=18)
        for r,row in enumerate([['商品编号','品名','金额','图片'],[f'0010{i+1}','打印机','23.50','']]):
            for c,value in enumerate(row):
                box=fitz.Rect(50+c*120,90+r*60,170+c*120,150+r*60)
                page.draw_rect(box)
                if value:page.insert_text((box.x0+5,box.y0+25),value,fontname='china-s' if not value.isascii() else 'helv')
                else:page.insert_image(box+ (8,5,-8,-5),stream=img.getvalue())
    doc.save(td/'source.pdf')
    layouts=[page_layout(p) for p in doc];warnings=[]
    for mode,n in [('one',1),('auto',1),('page',2)]:
        dst=td/(mode+'.xlsx');excel(layouts,dst,mode,warnings)
        with ZipFile(dst) as z:
            sheets=loadsheets(z)
            assert len(sheets)==n+1,list(sheets)
            items=[it['code'] for name,s in sheets.items() if name!='待核对' for it in s.plan(1)]
            assert items==['00101','00102'],items
    for mode in ['layout','edit','auto']:
        dst=td/(mode+'.docx');word(layouts,dst,mode,warnings)
        out=docx.Document(dst)
        assert len(out.tables)==2 and len(out.inline_shapes)==2
        assert out.tables[0].cell(1,0).text=='00101'
    print('PASS 3 xlsx modes, 3 docx modes, 2 tables and images',flush=True)
    from scanread import readscan
    page=Image.new('RGB',(1200,500),'white');d=ImageDraw.Draw(page)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',40)
    for r,row in enumerate([['商品编号','名称','金额'],['00101','打印机','23.50'],['00102','办公椅','45.00']]):
        for c,v in enumerate(row):
            x,y=60+c*360,50+r*130
            d.rectangle((x,y,x+360,y+130),outline='black',width=2)
            d.text((x+24,y+30),v,fill='black',font=font)
    for angle in [0,90,-3]:
        scan=readscan(page.rotate(angle,expand=True,fillcolor='white'))
        print(angle,scan.text()[:100],flush=True)
        assert '00101' in scan.text() and '23.50' in scan.text() and '打印机' in scan.text()
        assert any('table' in b for b in scan.blocks)
    print('PASS offline scan incl rotation and skew')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:test(Path(d))
