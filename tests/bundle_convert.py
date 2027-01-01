"""Check the frozen worker with no developer packages on its Python path."""
import json,subprocess,tempfile,sys,os
from pathlib import Path
import pymupdf as pdf
from PIL import Image,ImageDraw,ImageFont
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from sheetmedia import loadsheets
import docx
from ofd_check import check as ofd_sample
exe=Path(sys.argv[1]).resolve()
def run(src,fmt,**extra):
    with tempfile.TemporaryDirectory(prefix='sealdesk-') as tmp:
        folder=Path(tmp)
        req=dict(file=str(src),fmt=fmt,**extra)
        (folder/'job.json').write_text(json.dumps(req),encoding='utf8')
        flags=['--allow-office'] if '--wps' in sys.argv else []
        p=subprocess.run([str(exe),'--office-worker',*flags,tmp],cwd=tmp,timeout=120,creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True)
        if p.returncode:raise RuntimeError((p.returncode,p.stderr[-160:]))
        info=json.loads((folder/'result.json').read_text('utf8'))
        assert 'error' not in info,info
        out=Path(info['paths'][0]);assert out.stat().st_size
        print(src.suffix,fmt,'OK',flush=True)
        return out
def main(td):
    label=exe.parent/'测试样本'/'商品图片'/'00101-1.jpg'
    if label.exists():
        result=run(label,'txt',out=str(td))
        assert '00101-1' in result.read_text('utf8'), '商品图的大号编号缺失'
    src=td/'test.pdf'
    with pdf.open() as d:
        pg=d.new_page()
        for i,v in enumerate(['编号','名称','00101','商品']):
            x=40+(i%2)*150;y=70+50*(i//2)
            pg.draw_rect((x,y,x+150,y+50))
            pg.insert_text((x+15,y+30),v,fontsize=15,fontname='china-s' if not v.isascii() else 'helv')
        d.save(src)
    im=Image.new('RGB',(940,300),'white')
    ImageDraw.Draw(im).text((45,80),'测试商品 00101',fill='black',font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',55))
    png=td/'test.png';im.save(png)
    ofd_sample(td)
    errors=[]
    for key,format in [(src,'xlsx'),(src,'docx'),(src,'decorate'),(png,'txt'),(td/'示例.ofd','pdf')]:
        try:
            output=run(key,format,opt={'text':'内部资料','number':True})
            if format=='xlsx':
                with ZipFile(output) as z:assert next(iter(loadsheets(z).values())).values[2][1]=='00101'
            if format=='docx':assert docx.Document(output).tables[0].cell(1,0).text=='00101'
            if format=='txt':
                text=output.read_text('utf-8-sig')
                assert '00101' in text and '商品' in text,text
            if format=='pdf':
                with pdf.open(output) as d:assert '00101' in d[0].get_text()
            if format in ('docx','xlsx') and '--wps' in sys.argv:
                dest=run(output,'pdf')
                with pdf.open(dest) as d:assert '00101' in d[0].get_text()
        except Exception as e:
            errors.append((format,str(e)[:260]));print('FAIL',errors[-1],flush=True)
    if errors:raise AssertionError(errors)
with tempfile.TemporaryDirectory() as tmp:main(Path(tmp))
