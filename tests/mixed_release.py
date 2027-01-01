"""Use synthetic inputs and a private temporary directory only."""
from pathlib import Path
import tempfile,subprocess,json,sys
import pymupdf as pdf
import docx
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from sheetmedia import loadsheets
exe=Path(sys.argv[1]).resolve()
def run(src,fmt,out):
    with tempfile.TemporaryDirectory(prefix='sealdesk-') as folder:
        wd=Path(folder)
        (wd/'job.json').write_text(json.dumps(dict(file=str(src),fmt=fmt,out=str(out))))
        subprocess.run([str(exe),'--office-worker',folder],cwd=wd,timeout=120,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        return json.loads((wd/'result.json').read_text('utf8'))
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    src=root/'混合.pdf'
    with pdf.open() as d:
        for i in range(2):
            p=d.new_page()
            for r,row in enumerate([['商品编号','金额','日期'],[f'0010{i+1}','23.50','2026-12-31']]):
                for c,val in enumerate(row):
                    box=pdf.Rect(45+165*c,100+60*r,210+165*c,160+60*r)
                    p.draw_rect(box)
                    p.insert_text((box.x0+14,box.y0+39),val,fontsize=19,fontname='china-s' if not val.isascii() else 'helv')
        raster=d[1].get_pixmap(matrix=pdf.Matrix(2,2)).tobytes('png')
        d.delete_page(1)
        page=d.new_page()
        page.insert_image(page.rect,stream=raster)
        d.save(src)
    raw=src.read_bytes()
    for fmt in ('xlsx','docx'):
        result=run(src,fmt,root)
        p=Path(result['paths'][0])
        if fmt=='docx':
            doc=docx.Document(p)
            rows=[[c.text for c in r.cells] for t in doc.tables for r in t.rows]
        else:
            with ZipFile(p) as z:rows=[list(r.values()) for sh in loadsheets(z).values() for r in sh.values.values()]
        print(fmt,rows,result['warnings'][:2],flush=True)
        for code in ('00101','00102'):assert [code,'23.50','2026-12-31'] in rows
    assert src.read_bytes()==raw
