"""Local background commands for the office workspace."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from base64 import b64encode
from hashlib import sha256
from zipfile import ZipFile
import io,os,uuid
from sheetwrite import compact, match, writebook, loadsheets, letters, safe
from PIL import Image, ImageOps

def fingerprint(path):
    h=sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def unique(p):
    out=p;i=0
    while out.exists():
        i+=1;out=p.with_name(f'{p.stem} ({i}){p.suffix}')
    return out
def thumbnail(raw):
    with Image.open(raw) as image:
        image.thumbnail((84,68))
        buf=io.BytesIO();ImageOps.exif_transpose(image).convert('RGBA').save(buf,'PNG')
        return 'data:image/png;base64,'+b64encode(buf.getvalue()).decode()
def imagepaths(folder):
    return [p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in ('.jpg','.jpeg','.png','.tif','.tiff','.bmp','.webp','.gif')]

class Workspace:
    def __init__(self):
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.future=None
        self.review={}
    def dispatch(self,op,arg):
        if op=='jobStatus':
            if self.future is None:raise ValueError('任务已结束')
            if not self.future.done():return {'done':False}
            f=self.future;self.future=None
            return {'done':True,'value':f.result()}
        if self.future and not self.future.done():raise ValueError('请等待上个任务完成')
        self.future=self.pool.submit(self.work,op,arg)
    def work(self,op,a):
        if op=='officeConvert':
            import json,sys,subprocess,tempfile
            command=[sys.executable]
            if not getattr(sys,'frozen',False):command.append(str(Path(__file__).with_name('main.py')))
            with tempfile.TemporaryDirectory(prefix='sealdesk-') as t:
                root=Path(t)
                (root/'job.json').write_text(json.dumps(a),encoding='utf8')
                r=subprocess.run(command+['--office-worker',t],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                 creationflags=subprocess.CREATE_NO_WINDOW,timeout=900)
                if r.returncode or not (root/'result.json').exists():
                    raise ValueError('转换进程异常退出 '+str(r.returncode)+' '+r.stderr.decode('utf8','replace')[-160:])
                value=json.loads((root/'result.json').read_text(encoding='utf8'))
                if 'error' in value:raise ValueError(value['error'])
                return value
        if op=='sheetReset':
            self.review.clear();return
        if op=='sheetInfo':
            self.review.clear()
            results=[]
            for file in a:
                try:
                    with ZipFile(file) as z:
                        for name,s in loadsheets(z).items():
                            results.append(dict(file=file,title=name,**s.suggest()))
                except Exception as e:results.append(dict(file=file,error=str(e)))
            return results
        if op=='sheetPreview':
            self.review.clear()
            out=[];warnings=[];cache={};codes={}
            paths=imagepaths(a['folder']) if a['insert'] else []
            unused=set(paths)
            for path,configs in grouped(a['sheets'],'file').items():
                try:
                    stamp=fingerprint(path)
                    with ZipFile(path) as z:
                        sheets=loadsheets(z)
                        for cfg in configs:
                            title=cfg['title'];s=sheets[title]
                            common=dict(key=int(cfg['key']),header=int(cfg['header']),all_rows=a['all'])
                            if a['insert']:
                                items,extras=match(s,paths,int(cfg['key']),int(cfg['start']),common['header'],a['all'])
                                unused.intersection_update(extras)
                            else:
                                codes[cfg['uid']]={r:[row.get(common['key'],''),a['sep'].join(row.get(col,'').strip() for col in cfg['fields'] if row.get(col,'').strip())] for r,row in s.values.items() if r>common['header'] and (a['all'] or r not in s.hidden)}
                                items=s.plan(**common,cols=[int(cfg['pic'])] if cfg['pic'] else None,
                                    fields=cfg['fields'],prefix=a['prefix'],suffix=a['suffix'],sep=a['sep'],ext=a['ext'])
                            if not items:warnings.append(f'{title} 没有符合条件的记录')
                            warnings.extend(title+' · '+x for x in s.warnings)
                            for item in items:
                                key=uuid.uuid4().hex
                                issue=item.get('issue') or '、'.join(item.get('issues',[]))
                                pic=item['path'];image=''
                                try:
                                    if pic:
                                        slot=(path,pic)
                                        if slot not in cache:cache[slot]=thumbnail(pic if a['insert'] else io.BytesIO(z.read(pic)))
                                        image=cache[slot]
                                        if a['insert']:item['hash']=fingerprint(pic)
                                except Exception:issue='无法预览图片，请检查源文件'
                                self.review[key]=dict(file=path,stamp=stamp,title=title,insert=a['insert'],item=item,ext=a['ext'],cfg=cfg,all=a['all'])
                                out.append(dict(id=key,uid=cfg['uid'],file=path,title=title,row=item['row'],code=item['code'],
                                    dest=letters(item['col'])+str(item['row']) if pic else '',thumb=image,issue=issue,
                                    name=Path(pic).name if a['insert'] else item['name'],kind=item.get('kind','嵌入')))
                except Exception as e:warnings.append(Path(path).name+' · '+str(e))
            if unused:warnings.append('未匹配的图片：'+'、'.join(p.name for p in sorted(unused)))
            return dict(items=out,warnings=warnings,codes=codes)
        if op=='sheetExport':
            selected=[dict(self.review[p['id']],edit=p) for p in a['items']]
            if not selected:raise ValueError('请勾选图片')
            result=[]
            for file,rows in grouped(selected,'file').items():
                p=Path(file);folder=Path(a['out']) if a['out'] else p.parent
                try:
                    if fingerprint(p)!=rows[0]['stamp']:raise ValueError('原表已变化，请重新预览')
                    if rows[0]['insert']:
                        plans={}
                        for name,entries in grouped(rows,'title').items():
                            plans[name]=[x['item'] for x in entries]
                            if any(fingerprint(x['path'])!=x['hash'] for x in plans[name]):raise ValueError('图片已变化，请重新预览')
                        dst=unique(folder/'已插图'/(p.stem+'_已插图.xlsx'))
                        writebook(p,dst,plans,a['floating'])
                        result.append(dict(path=str(dst),count=len(rows)))
                    else:
                        base=unique(folder/'已提取图片'/safe(p.stem))
                        with ZipFile(p) as z:
                            for x in rows:
                                item=x['item'];edit=x['edit']
                                try:
                                    target=base/safe(x['title'])
                                    if not item['code'] and not edit.get('corrected'):target=target/'异常图片'
                                    ext=x['ext'] or Path(item['path']).suffix[1:].lower()
                                    if ext not in ('jpg','jpeg','png','tif','tiff','bmp','gif','webp','emf','wmf','svg'):raise ValueError('不支持的图片格式')
                                    raw=z.read(item['path'])
                                    if x['ext']:raw=compact(io.BytesIO(raw),0,ext)[0]
                                    name=edit['name']
                                    if name.lower().endswith('.'+ext):name=name[:-len(ext)-1]
                                    out=unique(target/(safe(name)+'.'+ext))
                                    target.mkdir(parents=True,exist_ok=True)
                                    with out.open('xb') as f:f.write(raw)
                                    result.append(dict(path=str(out),count=1))
                                except Exception as e:result.append(dict(error=f'{x["title"]} 第 {item["row"]} 行 · {e}'))
                except Exception as e:result.append(dict(error=p.name+' · '+str(e)))
            return result
        raise ValueError('未知操作')
def grouped(items,field):
    groups={}
    for item in items:groups.setdefault(item[field],[]).append(item)
    return groups
