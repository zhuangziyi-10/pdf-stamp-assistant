import sys
from pathlib import Path
from engine import *
from PySide6.QtGui import QImage,QPainter
from PySide6.QtSvg import QSvgRenderer
import ast
from PySide6.QtCore import Qt
src=ast.parse(Path('app/main.py').read_text('utf8'))
exec(compile(ast.Module(body=[n for n in src.body if getattr(n,'name','')=='imagefile'],type_ignores=[]),'main.py','exec'))
with tempfile.TemporaryDirectory() as td:
    im=Image.open('测试记录/透明样章.tif')
    for ext in ['tif','tiff','png','jpg','jpeg','bmp','webp','gif','svg']:
        f=Path(td)/('test.'+ext)
        if ext=='svg':f.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80"><circle cx="40" cy="40" r="34" fill="red"/></svg>')
        else:(im.convert('RGB') if ext in ('jpg','jpeg','bmp') else im).save(f)
        data=imagefile(str(f))
        j=inspectfile('测试记录/测试原件.pdf');j.update(out=str(f.with_suffix('.pdf')),marks=[dict(src=data['src'],x=88,y=40,w=40,h=40,page=0,r=-9,a=96)])
        with pdf.open(export(j)) as out: assert len(out)==4 and out[0].get_images()
        print(ext,'OK')

