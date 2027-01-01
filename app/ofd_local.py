"""Read OFD packages in memory. Isolate font registration in the conversion worker."""
import base64,os,io,tempfile
from pathlib import Path,PurePosixPath
from zipfile import ZipFile
from contextlib import chdir
from unittest.mock import patch
import xmltodict
import pymupdf as pdf
from easyofd import OFD
from easyofd.draw.draw_pdf import DrawPDF
from easyofd.parser_ofd.file_deal import FileRead
from easyofd.parser_ofd.ofd_parser import OFDParser
from loguru import logger
import unicodedata

def advance(node):
    if isinstance(node,list):
        for n in node:advance(n)
    if not isinstance(node,dict):return
    if '@Size' in node and 'ofd:TextCode' in node:
        codes=node['ofd:TextCode']
        for c in codes if isinstance(codes,list) else [codes]:
            if not isinstance(c,dict) or '@DeltaX' in c or '@DeltaY' in c:continue
            txt=c.get('#text','')
            if len(txt)>1:
                size=float(node['@Size'])
                c['@DeltaX']=' '.join(str(size if unicodedata.east_asian_width(v) in ('W','F') else size*.5) for v in txt[:-1])
    for val in node.values():advance(val)

def in_memory(reader,*args,**kwargs):
    root=str(Path.cwd()/'ofd')
    tree=dict(root=root,pdf_name='result.pdf',root_doc=os.path.join(root,'OFD.xml'))
    with ZipFile(io.BytesIO(reader.ofdbyte)) as z:
        if sum(f.file_size for f in z.infolist())>400*1024**2:raise ValueError('OFD 展开后文件过大')
        for f in z.infolist():
            if f.is_dir():continue
            member=PurePosixPath(f.filename.replace('\\','/'))
            if member.is_absolute() or '..' in member.parts or ':' in f.filename:raise ValueError('OFD 资源路径无效')
            raw=z.read(f)
            if member.suffix.lower() in ('.jb2','.jbig2'):raise ValueError('文件含暂不支持的 JBIG2 图片，未生成不完整副本')
            value=xmltodict.parse(raw,disable_entities=True) if member.suffix.lower()=='.xml' else base64.b64encode(raw).decode()
            if isinstance(value,dict):advance(value)
            tree[os.path.join(root,*member.parts)]=value
    if tree['root_doc'] not in tree:raise ValueError('无效的 OFD 文档')
    return tree

def unsupported(*args,**kwargs):
    raise ValueError('不支持的压缩图像')
_draw_lines=DrawPDF.draw_line
def stroke_lines(self,canvas,line_list,page_size,drawparams):
    # The pinned renderer reads FillColor even when it strokes a path.
    lines=[]
    for line in line_list:
        color=line.get('StrokeColor') or []
        if len(color)<3:
            color=drawparams.get(line.get('DrawParam'),{}).get('StrokeColor',{}).get('value') or []
        lines.append(dict(line,FillColor=color) if len(color)>=3 else line)
    return _draw_lines(self,canvas,lines,page_size,drawparams)

def render(src,out,warnings):
    raw=src.read_bytes()
    out=out.resolve()
    logger.disable('easyofd')
    with tempfile.TemporaryDirectory() as folder,chdir(folder),patch.object(FileRead,'__call__',in_memory),patch.object(OFDParser,'jb22png',unsupported):
        ofd=OFD()
        ofd.read(raw,fmt='binary')
        with patch.object(DrawPDF,'draw_line',stroke_lines):
            result=ofd.to_pdf()
        if not result:raise ValueError('未能解析 OFD 内容')
        with pdf.open(stream=result,filetype='pdf') as d:
            if not d.page_count or any(not p.get_contents() or '格式错误,不支持解析' in p.get_text() for p in d):raise ValueError('OFD 存在未正常渲染的页面')
            # easyofd uses 200 units/inch. PDF points use 72. Keep vector content.
            with pdf.open() as scaled:
                for page in d:
                    dest=scaled.new_page(width=page.rect.width*72/200,height=page.rect.height*72/200)
                    dest.show_pdf_page(dest.rect,d,page.number)
                scaled.save(out,garbage=3,deflate=True)
    warnings.append('请核对 OFD 页数、字体、印迹与图形。转换副本不继承原文档数字签名，请保留原件。')
