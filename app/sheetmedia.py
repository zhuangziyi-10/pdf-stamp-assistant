"""Read workbook image relationships without opening external links or recalculating formulas."""
import io, posixpath, re, uuid, math
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E
from PIL import Image, ImageOps

S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P='http://schemas.openxmlformats.org/package/2006/relationships'
X='http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
C='http://www.wps.cn/officeDocument/2017/etCustomData'
WPS_REL='http://www.wps.cn/officeDocument/2020/cellImage'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
def tag(ns,k): return '{'+ns+'}'+k
def xml(raw):
    tree=E.fromstring(raw,E.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
    if tree.getroottree().docinfo.doctype: raise ValueError('不支持带 DTD 的表格')
    return tree
def data(tree):return E.tostring(tree,encoding='UTF-8',xml_declaration=True,standalone=True)
def relfile(part):return posixpath.join(posixpath.dirname(part),'_rels',posixpath.basename(part)+'.rels')
def links(z,part):
    if relfile(part) not in z.NameToInfo:return {}
    return {r.get('Id'):posixpath.normpath(posixpath.join(posixpath.dirname(part),r.get('Target'))).lstrip('/')
            for r in xml(z.read(relfile(part))) if r.get('TargetMode','Internal')=='Internal'}
def letters(n):
    if not 1<=n<=16384:raise ValueError('列号越界')
    out=''
    while n:
        n,i=divmod(n-1,26);out=chr(65+i)+out
    return out
def number(s):
    n=0
    for c in s.upper():
        if c not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':break
        n=n*26+ord(c)-64
    return n
def richtext(node):return ''.join(t.text or '' for t in node.findall('{*}t')+node.findall('{*}r/{*}t'))
def bookparts(z):
    root='xl/workbook.xml'
    targets=links(z,root)
    return {s.get('name'):targets[s.get(tag(R,'id'))] for s in xml(z.read(root)).findall('{*}sheets/{*}sheet') if s.get(tag(R,'id')) in targets}
def styles(z):
    if 'xl/styles.xml' not in z.NameToInfo:return []
    t=xml(z.read('xl/styles.xml'))
    fmt={x.get('numFmtId'):x.get('formatCode','').split(';')[0] for x in t.findall('{*}numFmts/{*}numFmt')}
    return [fmt.get(x.get('numFmtId'),'') for x in t.findall('{*}cellXfs/{*}xf')]
def wpsimages(z):
    path='xl/cellimages.xml'
    if path not in z.NameToInfo:return {}
    rel=links(z,path)
    return {p.find('.//{*}cNvPr').get('name'):rel.get(p.find('.//{*}blip').get(tag(R,'embed'))) for p in xml(z.read(path)).iterfind('.//{*}pic')}
def msimages(z):
    # vm -> valueMetadata -> XLRICHVALUE -> rich value -> local image relation
    folder='xl/richData/'
    names=[folder+'richValueRel.xml',folder+'rdrichvalue.xml','xl/metadata.xml']
    if not all(n in z.NameToInfo for n in names):return {}
    rel=links(z,names[0])
    images=[rel.get(r.get(tag(R,'id'))) for r in xml(z.read(names[0]))]
    vals=[v.findtext('{*}v','') for v in xml(z.read(names[1])).findall('{*}rv')]
    meta=xml(z.read(names[2]))
    types=[x.get('name') for x in meta.findall('{*}metadataTypes/{*}metadataType')]
    ids=[x.get('i') for x in meta.iter() if E.QName(x).localname=='rvb']
    out={}
    for i,b in enumerate(meta.findall('{*}valueMetadata/{*}bk'),1):
        for rc in b.findall('{*}rc'):
            try:
                if types[int(rc.get('t'))-1]=='XLRICHVALUE':
                    out[str(i)]=images[int(vals[int(ids[int(rc.get('v'))])])]
            except (TypeError,ValueError,IndexError):continue
    return out

class Sheet:
    def __init__(self,z,part,strings,formats,wps,ms):
        self.part=part
        self.root=root=xml(z.read(part))
        self.values=defaultdict(dict)
        self.taken=set()
        self.hidden=set()
        self.pictures=[]
        self.merges=[]
        self.warnings=[]
        self.rows={}
        self.widths={}
        self.heights={}
        self.drawings=[]
        sf=root.find('{*}sheetFormatPr')
        self.default=float(sf.get('defaultRowHeight','15')) if sf is not None else 15
        for col in root.findall('{*}cols/{*}col'):
            for j in range(int(col.get('min')),min(16384,int(col.get('max')))+1):
                self.widths[j]=float(col.get('width','8.43'))
        for el in root.findall('{*}mergeCells/{*}mergeCell'):
            a,b=el.get('ref').split(':')
            self.merges.append((int(a[len(re.match('[A-Z]+',a)[0]):]),number(a),int(re.search('[0-9]+',b)[0]),number(b)))
        for row in root.findall('{*}sheetData/{*}row'):
            i=int(row.get('r'));self.rows[i]=row
            self.heights[i]=float(row.get('ht',self.default))
            if row.get('hidden') in ('true','1') or not self.heights[i]:self.hidden.add(i)
            for c in row.findall('{*}c'):
                j=number(c.get('r'));v=c.findtext('{*}v','') or ''
                f=c.findtext('{*}f','') or ''
                if c.find('{*}f') is not None or v or c.find('{*}is') is not None or c.get('vm'):self.taken.add((i,j))
                m=re.search(r'DISPIMG\s*\(\s*"([^"]+)"',f or v,re.I)
                if m or c.get('vm'):
                    path=wps.get(m[1]) if m else ms.get(c.get('vm'))
                    if path:self.picture(i,j,path,'WPS' if m else 'Excel')
                    else:self.warnings.append(f'{letters(j)}{i} 无法读取内嵌资源')
                    continue
                if c.get('t')=='s':v=strings[int(v)]
                elif c.get('t')=='inlineStr' and c.find('{*}is') is not None:v=richtext(c.find('{*}is'))
                elif c.get('t','n')=='n' and v.isdigit():
                    ix=int(c.get('s','0'))
                    if ix<len(formats) and re.fullmatch('0+',formats[ix]):v=v.zfill(len(formats[ix]))
                if v:self.values[i][j]=v
        paths=links(z,part)
        for d in root.findall('{*}drawing'):
            p=paths.get(d.get(tag(R,'id')))
            if p:self.drawing(z,p)
    def picture(self,i,j,path,kind,ambiguous=False):
        self.taken.add((i,j))
        self.pictures.append(dict(row=i,col=j,path=path,kind=kind,review=ambiguous))
    def height(self,i):return max(1,self.heights.get(i,self.default))*12700
    def drawing(self,z,p):
        root=xml(z.read(p));rel=links(z,p);self.drawings.append((p,root))
        for anchor in root:
            pic=anchor.find('{*}pic')
            if pic is None:continue
            start=anchor.find('{*}from');end=anchor.find('{*}to')
            blip=pic.find('.//{*}blip')
            path=rel.get(blip.get(tag(R,'embed'))) if blip is not None else None
            if start is None or not path:
                self.warnings.append('存在未定位或外链图片，请人工检查');continue
            i=int(start.findtext('{*}row'))+1;j=int(start.findtext('{*}col'))+1
            off=int(start.findtext('{*}rowOff','0'))
            last=int(end.findtext('{*}row'))+1 if end is not None else None
            remaining=int(anchor.find('{*}ext').get('cy')) if last is None else math.inf
            scores=[]
            for r in range(i,min(i+10000,1048577)):
                h=self.height(r)
                if r==last:h=int(end.findtext('{*}rowOff','0'))
                overlap=min(remaining,max(0,h-off))
                if overlap:scores.append((overlap,r))
                remaining-=overlap;off=0
                if r==last or remaining<=0:break
            scores.sort(key=lambda x:-x[0])
            self.taken.add((i,j))
            self.picture(scores[0][1] if scores else i,j,path,'浮动',not scores or len(scores)>1 and scores[1][0]>=scores[0][0]*.85)
    def free(self,i,j):
        while j<=16384:
            if (i,j) not in self.taken and not any(a<=i<=b and c<=j<=d for a,c,b,d in self.merges):
                self.taken.add((i,j));return j
            j+=1
        raise ValueError('本行没有剩余空格')
    def suggest(self):
        opts=[]
        for i in sorted(self.values)[:30]:
            for j,val in self.values[i].items():
                if re.fullmatch(r'.{0,8}(编号|编码|货号|款号|货品代码|料号|sku|商品ID|item\s*no\.?)',val.strip(),re.I):
                    opts.append((i,j))
        h,key=min(opts,default=(1,1))
        pics=sorted({p['col'] for p in self.pictures})
        return dict(header=h,key=key,columns={j:self.values[h].get(j,'') for j in sorted(set(self.values[h])|set(pics)|{key})},pics=pics,detected=bool(opts),warnings=self.warnings)
    def plan(self,key,header=1,all_rows=False,cols=None,fields=None,sep='_',prefix='',suffix='',ext=''):
        items=[];groups=defaultdict(list);ids=defaultdict(set)
        for k,p in sorted(enumerate(self.pictures),key=lambda pair:(pair[1]['row'],pair[1]['col'])):
            r=p['row']
            if r<=header or not all_rows and r in self.hidden or cols is not None and p['col'] not in cols:continue
            v=self.values[r];code=v.get(key,'').strip()
            name=prefix+sep.join(v.get(c,'').strip() for c in fields or [key] if v.get(c,'').strip())+suffix
            item=dict(p,index=k,code=code,stem=name if code else f'未命名_第{r}行',issues=[])
            if not code:item['issues'].append('缺少编号')
            if p['review'] or any(a<=r<=b and a!=b and c<=key<=d for a,c,b,d in self.merges):item['issues'].append('请确认对应行')
            ids[code.casefold()].add(r);groups[r].append(item);items.append(item)
        for group in groups.values():
            for n,it in enumerate(group,1):
                if it['code'] and len(ids[it['code'].casefold()])>1:it['issues'].append('编号重复')
                it['name']=safe(it['stem']+(f'-{n}' if len(group)>1 else ''))+'.'+(ext or Path(it['path']).suffix[1:]).lower()
        return items

def safe(name):
    s=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',name).strip().strip('.')[:150].rstrip('. ')
    if not s:raise ValueError('文件名为空')
    return '_'+s if re.match(r'^(CON|AUX|NUL|PRN|COM\d|LPT\d)(\.|$)',s,re.I) else s

def loadsheets(z):
    strs=[richtext(t) for t in xml(z.read('xl/sharedStrings.xml')).findall('{*}si')] if 'xl/sharedStrings.xml' in z.NameToInfo else []
    w,m,fmt=wpsimages(z),msimages(z),styles(z)
    return {name:Sheet(z,p,strs,fmt,w,m) for name,p in bookparts(z).items() if p.startswith('xl/worksheets/')}
