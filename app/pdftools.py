"""Non-destructive PDF page editing and independent image extraction."""
import io,base64,math,os
from pathlib import Path
import pymupdf as pdf
from PIL import Image,ImageOps,ImageFont,ImageDraw
from documentout import as_png

def indices(text,n):
    if not text.strip():return list(range(n))
    result=[]
    for chunk in text.replace('，',',').split(','):
        pair=chunk.strip().split('-')
        if len(pair)>2 or not all(k.strip().isdigit() for k in pair):raise ValueError('请填写页码，例如 1,3,5-8')
        x,y=int(pair[0]),int(pair[-1])
        if not (1<=x<=n and 1<=y<=n):raise ValueError(f'请填写 1 到 {n} 之间的页码')
        step=1 if y>=x else -1
        result.extend(range(x-1,y-1+step,step))
    if len(set(result))!=len(result):raise ValueError('页码重复，请检查')
    return result

def mark_image(opt):
    if opt.get('image'):
        with Image.open(opt['image']) as im:
            im=ImageOps.exif_transpose(im).convert('RGBA')
            im.thumbnail((2000,2000))
            width=float(opt.get('width',155))
    else:
        text=opt.get('text','').strip()
        if not text:return None
        if len(text)>160:raise ValueError('水印文字请限制在 160 字以内')
        name={'宋体':'simsun.ttc','黑体':'simhei.ttf','微软雅黑':'msyh.ttc'}.get(opt.get('font'),'msyh.ttc')
        font=ImageFont.truetype(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/name),80)
        x,y,r,b=font.getbbox(text)
        im=Image.new('RGBA',(r-x+12,b-y+12))
        ImageDraw.Draw(im).text((6-x,6-y),text,font=font,fill=opt.get('color','#526579'))
        width=im.width*float(opt.get('size',32))/80
    opacity=float(opt.get('opacity',20))/100
    im.putalpha(im.getchannel('A').point(lambda x:round(x*opacity)))
    scale=width/im.width
    im=im.rotate(float(opt.get('angle',30)),expand=True,resample=Image.Resampling.BICUBIC)
    if im.width>2200:scale*=im.width/2200;im.thumbnail((2200,2200))
    buf=io.BytesIO();im.save(buf,'PNG')
    return buf.getvalue(),im.width*scale,im.height*scale

def decorate(p,opt,idx,count,pic):
    if p.rotation:p.remove_rotation()
    w,h=p.rect.width,p.rect.height
    if pic:
        raw,pw,ph=pic
        k=min(1,w*.94/pw,h*.94/ph)
        pw*=k;ph*=k
        xp,yp=map(float,opt.get('position','0.5,0.5').split(','))
        points=[((w-pw)*xp,(h-ph)*yp)]
        if opt.get('tile'):
            sx=max(65,pw+40);sy=max(54,ph+38)
            nx=max(1,int((w+40)/sx));ny=max(1,int((h+38)/sy))
            if nx*ny>1200:raise ValueError('页面较大，请减少平铺密度')
            points=[((x+.5)*w/nx-pw/2,(y+.5)*h/ny-ph/2) for x in range(nx) for y in range(ny)]
        ref=0
        for x,y in points:ref=p.insert_image(pdf.Rect(x,y,x+pw,y+ph),stream=raw,xref=ref)
    if opt.get('number'):
        first=int(opt.get('begin',1))
        num=idx+first
        line=f'第 {num} 页 / 共 {count} 页' if opt.get('total') else str(num)
        pos=opt.get('numberAt','bottom1')
        y=12 if pos.startswith('top') else h-32
        if p.insert_textbox((18,y,w-18,y+24),line,fontname='china-s',fontsize=10,align=int(pos[-1]))<0:raise ValueError('页面过小，无法放置页码')
def selected(opt,n):
    return [i for i in indices(opt.get('range',''),n) if not (i==0 and opt.get('cover'))]
def pictures(doc):
    for pg in doc:
        for k,b in enumerate(pg.get_text('dict',flags=pdf.TEXT_PRESERVE_IMAGES)['blocks']):
            if b['type']==1 and b.get('image'):
                yield f'{pg.number+1:04d}_{k+1:03d}',b

def preview(a):
    opt=a.get('opt',{})
    with pdf.open(a['file']) as d:
        if d.needs_pass:raise ValueError('文件已加密')
        if a['fmt']=='pictures':
            items=[]
            for key,b in pictures(d):
                with Image.open(io.BytesIO(as_png(b))) as im:
                    im.thumbnail((160,124))
                    buf=io.BytesIO();im.save(buf,'PNG')
                items.append(dict(id=key,src=base64.b64encode(buf.getvalue()).decode(),size=f"{b['width']} × {b['height']}"))
            return dict(items=items,n=len(d))
        if d.get_sigflags()>0:raise ValueError('文档含签名域，不能修改')
        order=a.get('order') if a['fmt']=='pages' else None
        if order is None:order=list(range(len(d)))
        index=min(max(0,a.get('index',0)),len(order)-1)
        if not order:raise ValueError('须保留至少一页')
        p=d[order[index]]
        if a['fmt']=='decorate':
            choices=selected(opt,len(d))
            if p.number in choices:decorate(p,opt,choices.index(p.number),len(choices),mark_image(opt))
        else:p.set_rotation((p.rotation+int(a.get('angles',{}).get(str(p.number),0)))%360)
        k=min(2,1080/max(p.rect.width,p.rect.height))
        pix=p.get_pixmap(matrix=pdf.Matrix(k,k))
        return dict(n=len(d),index=index,src=base64.b64encode(pix.tobytes('png')).decode())
def apply(doc,folder,src,a,warnings):
    fmt=a['fmt'];opt=a.get('opt',{})
    if fmt=='pictures':
        keys=set(a['chosen']) if 'chosen' in a else None
        for key,b in pictures(doc):
            if keys is not None and key not in keys:continue
            if b['ext'] in ('jpeg','jpg','png') and not b.get('mask'):ext=b['ext'];buf=b['image']
            else:ext='png';buf=as_png(b)
            (folder/f'{src.stem}_{key}.{ext}').write_bytes(buf)
        return
    if fmt=='pages':
        order=a.get('order',[])
        if not order or len(set(order))!=len(order) or not all(isinstance(i,int) and 0<=i<len(doc) for i in order):raise ValueError('请检查页面顺序')
        for i in order:
            p=doc[i];p.set_rotation((p.rotation+int(a.get('angles',{}).get(str(i),0)))%360)
        doc.select(order)
    else:
        chosen=selected(opt,len(doc));pic=mark_image(opt)
        if not chosen or not (pic or opt.get('number')):raise ValueError('请选择水印或页码和有效的页面范围')
        for idx,i in enumerate(chosen):decorate(doc[i],opt,idx,len(chosen),pic)
    doc.save(folder/(src.stem+('_页面.pdf' if fmt=='pages' else '_水印页码.pdf')),garbage=3,deflate=True)
