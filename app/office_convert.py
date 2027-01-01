"""Local conversion worker. One subprocess per input to isolate document readers."""
import sys,json,tempfile,csv,io,re,os,shutil,uuid
from pathlib import Path
from zipfile import ZipFile
import pymupdf as pdf
from PIL import Image,ImageOps,ImageSequence
from sheetmedia import safe,loadsheets
from layoutread import page_layout
from documentout import word,excel,clean
import xlsxwriter
pdf.no_recommend_layout()
IMAGE={'.png','.jpg','.jpeg','.bmp','.tif','.tiff','.gif','.webp'}

def reserve(path):
    for k in range(10000):
        p=path if k==0 else path.with_stem(f'{path.stem} ({k})')
        if not p.exists():return p
    raise FileExistsError('重名文件过多')
def publish(src,target):
    target.parent.mkdir(exist_ok=True,parents=True)
    # Windows tempfile retries permission errors as possible name collisions.
    # Create directly so an unwritable output folder fails immediately.
    tmp=target.parent/('.sealdesk-'+uuid.uuid4().hex+'.tmp')
    with tmp.open('xb'):pass
    try:
        shutil.copyfile(src,tmp)
        while True:
            dst=reserve(target)
            try:tmp.rename(dst);return str(dst)
            except FileExistsError:continue
    finally:tmp.unlink(missing_ok=True)

def csvbook(src,dest,warnings):
    raw=src.read_bytes()
    for enc in ['utf-8-sig','gb18030','utf-16']:
        try:txt=raw.decode(enc);break
        except UnicodeError:continue
    else:raise ValueError('不支持的 CSV 编码')
    if raw[:2] in (b'\xff\xfe',b'\xfe\xff'):txt=raw.decode('utf-16')
    try:sep=csv.Sniffer().sniff(txt[:4096],delimiters=',\t;').delimiter
    except csv.Error:sep=','
    with xlsxwriter.Workbook(dest) as book:
        s=book.add_worksheet('数据')
        for i,row in enumerate(csv.reader(io.StringIO(txt,newline=''),delimiter=sep)):
            for j,val in enumerate(row):
                if s.write_string(i,j,clean(val.replace('\r\n','\n')))<0:raise ValueError('数据超出工作簿容量')
        s.freeze_panes(1,0);s.autofit(340)
    warnings.append('为保留编号前导零，CSV 字段按文本写入')
def as_csv(src,folder,warnings):
    warnings.append('每张表单独导出 UTF-8 CSV，保存单元格数据和已缓存的公式结果，图片、样式和公式不保留。请以文本列导入编号')
    with ZipFile(src) as z:
        for index,(name,s) in enumerate(loadsheets(z).items(),1):
            width=max((max(row,default=0) for row in s.values.values()),default=0)
            end=max(s.values,default=0)
            if width*end>20_000_000:raise ValueError('表格范围过大')
            p=folder/f'{src.stem}_{index}_{safe(name)}.csv'
            with p.open('w',encoding='utf-8-sig',newline='') as stream:
                writer=csv.writer(stream)
                for i in range(1,end+1):
                    row=s.values.get(i,{})
                    values=[row.get(j,'') for j in range(1,width+1)]
                    for j,v in enumerate(values):
                        if v.lstrip().startswith(('=','+','@','-')) and not re.fullmatch(r'[-+]\d+(\.\d+)?',v):
                            values[j]="'"+v
                            if '已保护疑似公式的 CSV 文本' not in warnings:warnings.append('已保护疑似公式的 CSV 文本')
                    writer.writerow(values)
def image_pdf(srcs,dest):
    with pdf.open() as d:
        for src in srcs:
            with Image.open(src) as im:
                for frame in ImageSequence.Iterator(im):
                    pic=ImageOps.exif_transpose(frame).convert('RGBA')
                    b=io.BytesIO();pic.save(b,'PNG')
                    w,h=pic.size;k=min(595/w,842/h) if h>w else min(842/w,595/h)
                    pg=d.new_page(width=w*k,height=h*k)
                    pg.insert_image(pg.rect,stream=b.getvalue())
        d.save(dest,garbage=3,deflate=True)
def build(a,folder,work,warnings):
    src=Path(a['file']);suffix=src.suffix.lower();fmt=a['fmt']
    if fmt not in ('pdf','xlsx','docx','csv','txt','md','png','jpg','tiff','pictures','pages','decorate'):raise ValueError('目标格式无效')
    out=folder/(src.stem+'.'+fmt)
    if a.get('group'):
        image_pdf(a['group'],out);return
    if suffix in ('.doc','.docx','.xls','.xlsx'):
        if fmt=='csv':
            if suffix=='.xls':
                from officehost import office_export
                tmp=work/(src.stem+'.xlsx');office_export(src,tmp,a.get('ms',False));src=tmp
            if suffix not in ('.xls','.xlsx'):raise ValueError('请使用 Excel 工作簿')
            return as_csv(src,folder,warnings)
        if fmt==suffix[1:]:raise ValueError('源文件与目标格式相同')
        from officehost import office_export
        return office_export(src,out,a.get('ms',False))
    if suffix=='.csv' and fmt=='xlsx':return csvbook(src,out,warnings)
    if suffix=='.ofd' and fmt=='pdf':
        from ofd_local import render
        return render(src,out,warnings)
    if suffix in IMAGE:
        if fmt=='pdf':return image_pdf([src],out)
        if fmt not in ('docx','xlsx','txt','md'):raise ValueError('当前图片不支持此转换')
        from scanread import readscan
        with Image.open(src) as im:layouts=[readscan(f,n+1) for n,f in enumerate(ImageSequence.Iterator(im))]
    elif suffix=='.pdf':
        with pdf.open(src) as d:
            if d.needs_pass:raise ValueError('请提供获准解密的 PDF 副本')
            if d.get_sigflags()>0 or any(w.field_type==pdf.PDF_WIDGET_TYPE_SIGNATURE and w.field_value for p in d for w in p.widgets()):
                if fmt in ('pages','decorate'):raise ValueError('包含签名域，已阻止修改，请使用未签名原件')
                warnings.append('转换副本不保留原件数字签名的验证能力')
            if fmt in ('jpg','png','tiff'):
                for page in d:
                    pix=page.get_pixmap(dpi=180,colorspace=pdf.csRGB)
                    dest=folder/f'{src.stem}_{page.number+1:04d}.{fmt}'
                    if fmt=='tiff':Image.frombytes('RGB',(pix.width,pix.height),pix.samples).save(dest,compression='tiff_lzw',dpi=(180,180))
                    else:pix.save(dest,jpg_quality=94)
                return
            if fmt in ('pages','decorate','pictures'):
                from pdftools import apply
                return apply(d,folder,src,a,warnings)
            if fmt not in ('docx','xlsx','txt','md'):raise ValueError('请选择 PDF 支持的目标格式')
            layouts=[page_layout(page,a.get('forceOCR',False)) for page in d]
    else:raise ValueError('该输入格式不支持此目标，请检查文件类型')
    for layout in layouts:warnings.extend(layout.warnings)
    if fmt=='docx':word(layouts,out,a.get('mode','auto'),warnings)
    elif fmt=='xlsx':excel(layouts,out,a.get('tables','auto'),warnings)
    else:
        txt='\n\n'.join(l.text(fmt=='md') for l in layouts)
        if not txt.strip():raise ValueError('未识别到正文')
        out.write_text(txt,encoding='utf-8-sig')

def convert(a):
    src=Path(a['file']);warnings=[]
    target=Path(a['out']) if a.get('out') else src.parent/'已转换'
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);folder=root/'result';folder.mkdir()
        build(a,folder,root,warnings)
        files=sorted(folder.iterdir())
        if not files:raise ValueError('未生成任何输出')
        for file in files:
            if file.suffix=='.pdf':
                with pdf.open(file) as doc:
                    if not len(doc):raise ValueError('输出 PDF 为空')
            elif file.suffix in ('.xlsx','.docx'):
                with ZipFile(file) as z:
                    if z.testzip():raise ValueError('输出文件损坏')
        if len(files)>1:target=reserve(target/safe(src.stem))
        return dict(paths=[publish(f,target/f.name) for f in files],warnings=list(dict.fromkeys(warnings)))
def run_worker():
    root=Path(sys.argv[-1]).resolve()
    if not root.name.startswith('sealdesk-') or root.parent!=Path(tempfile.gettempdir()).resolve():raise ValueError('任务目录无效')
    request=json.loads((root/'job.json').read_text(encoding='utf8'))
    try:
        from officepolicy import check_request
        check_request(request,'--allow-office' in sys.argv[1:-1])
        if request.get('preview'):
            from pdftools import preview
            result=preview(request)
        else:result=convert(request)
    except Exception as e:result={'error':str(e)[:420] or type(e).__name__}
    with (root/'result.json').open('x',encoding='utf8') as f:json.dump(result,f)
if __name__=='__main__':run_worker()
