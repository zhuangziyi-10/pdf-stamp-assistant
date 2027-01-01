"""Patch only the target parts of an XLSX package. Never overwrite the original."""
import os, tempfile
from sheetmedia import *

def compact(path,edge=1600,typ=''):
    with Image.open(path) as source:
        if source.width*source.height>80000000:raise ValueError('图片过大')
        im=ImageOps.exif_transpose(source)
        if edge:im.thumbnail((edge,edge),Image.Resampling.LANCZOS)
        out=io.BytesIO()
        alpha='A' in im.getbands() or 'transparency' in im.info
        typ=typ or ('png' if alpha else 'jpg')
        if typ=='png':im.save(out,'PNG',optimize=True)
        elif typ in ('jpg','jpeg'):
            if alpha:
                rgba=im.convert('RGBA')
                im=Image.new('RGB',im.size,'white');im.paste(rgba,mask=rgba.getchannel('A'))
            im.convert('RGB').save(out,'JPEG',quality=88,optimize=True)
        else:raise ValueError('仅支持 JPG 和 PNG 转换')
        return out.getvalue(),typ,im.size

def match(sheet,paths,key,start,header=1,all_rows=False):
    lookup=defaultdict(list)
    for p in paths:lookup[Path(p).stem.casefold()].append(Path(p))
    codes=defaultdict(list)
    for r in sorted(sheet.values):
        code=sheet.values[r].get(key,'').strip()
        if r>header and code and (all_rows or r not in sheet.hidden):codes[code.casefold()].append(r)
    groups=defaultdict(list);extras=[]
    for stem,files in lookup.items():
        m=re.fullmatch(r'(.+)-([1-9]\d*)',stem)
        direct=stem in codes
        byseq=m and m[1] in codes
        if not direct and not byseq:extras.extend(files);continue
        for p in files:
            groups[stem if direct else m[1]].append((0 if direct else int(m[2]),p,bool(direct and byseq or len(files)>1)))
    result=[]
    before=sheet.taken.copy()
    try:
        for code,rows in codes.items():
            for i in rows:
                if not groups[code]:result.append(dict(row=i,code=sheet.values[i][key],issue='未找到图片',path=''))
                for seq,p,amb in sorted(groups[code]):
                    col=sheet.free(i,start)
                    result.append(dict(row=i,col=col,code=sheet.values[i][key],path=str(p),
                        issue='重复或歧义，须确认' if amb or len(rows)>1 else ''))
    finally:sheet.taken=before
    return result,extras

def child(node,ns,k,**attrs):
    return E.SubElement(node,tag(ns,k),attrs)
def relate(root,kind,target):
    rid='rId'+uuid.uuid4().hex
    child(root,P,'Relationship',Id=rid,Type=kind,Target=target)
    return rid
def picture(node,n,name,rid,w,h):
    pic=child(node,X,'pic')
    nv=child(pic,X,'nvPicPr')
    child(nv,X,'cNvPr',id=str(n),name=name)
    child(child(nv,X,'cNvPicPr'),A,'picLocks',noChangeAspect='1')
    fill=child(pic,X,'blipFill')
    child(fill,A,'blip').set(tag(R,'embed'),rid)
    child(child(fill,A,'stretch'),A,'fillRect')
    prop=child(pic,X,'spPr')
    tr=child(prop,A,'xfrm')
    child(tr,A,'off',x='0',y='0')
    child(tr,A,'ext',cx=str(w),cy=str(h))
    child(child(prop,A,'prstGeom',prst='rect'),A,'avLst')
def fillcell(sheet,i,j,name):
    row=sheet.rows[i]
    c=row.find('{*}c[@r="'+letters(j)+str(i)+'"]')
    if c is None:
        c=E.Element(tag(S,'c'),r=letters(j)+str(i))
        pos=next((n for n,x in enumerate(row) if x.get('r') is None or number(x.get('r'))>j),len(row))
        row.insert(pos,c)
    c.set('t','str')
    f='DISPIMG("'+name+'",1)'
    c.insert(0,E.Element(tag(S,'f')));c[0].text='_xlfn.'+f
    c.insert(1,E.Element(tag(S,'v')));c[1].text='='+f
    dim=sheet.root.find('{*}dimension')
    if dim is not None:
        a,b=dim.get('ref').split(':')[0],dim.get('ref').split(':')[-1]
        dim.set('ref',letters(min(number(a),j))+str(min(i,int(re.search(r'\d+',a)[0])))+':'+letters(max(j,number(b)))+str(max(i,int(re.search(r'\d+',b)[0]))))
    if row.get('spans'):del row.attrib['spans']

def writebook(src,dst,plans,floating=False,edge=1600):
    """plans maps sheet names to user-confirmed rows {row,col,path}."""
    dst=Path(dst)
    if dst.exists():raise FileExistsError(dst)
    if not any(plans.values()):raise ValueError('没有待插入图片')
    with ZipFile(src) as z:
        sheets=loadsheets(z);changes={};media={}
        def part(name,k,ns):
            if name not in changes:
                changes[name]=xml(z.read(name)) if name in z.NameToInfo else E.Element(tag(ns,k),nsmap=({None:P} if ns==P else {'xdr':X,'a':A,'r':R,'etc':C}))
            return changes[name]
        ct=part('[Content_Types].xml','Types',CT)
        def override(p,typ):
            if not any(x.get('PartName')=='/'+p for x in ct):child(ct,CT,'Override',PartName='/'+p,ContentType=typ)
        if not floating:
            path='xl/cellimages.xml'
            if path not in z.NameToInfo:
                relate(part(relfile('xl/workbook.xml'),'Relationships',P),WPS_REL,'cellimages.xml')
                override(path,'application/vnd.wps-officedocument.cellimage+xml')
            root=part(path,'cellImages',C)
        for title,items in plans.items():
            if not items:continue
            sheet=sheets[title]
            if sheet.root.find('{*}sheetProtection') is not None:raise ValueError('工作表受保护')
            changes[sheet.part]=sheet.root
            if floating:
                if sheet.drawings:path=sheet.drawings[0][0]
                else:
                    path='xl/drawings/drawing'+uuid.uuid4().hex+'.xml'
                    ref=relate(part(relfile(sheet.part),'Relationships',P),R+'/drawing','../'+path[3:])
                    d=E.Element(tag(S,'drawing'));d.set(tag(R,'id'),ref)
                    pos=next((k for k,x in enumerate(sheet.root) if E.QName(x).localname in ('legacyDrawing','legacyDrawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst')),len(sheet.root))
                    sheet.root.insert(pos,d)
                    override(path,'application/vnd.openxmlformats-officedocument.drawing+xml')
                root=part(path,'wsDr',X)
            rel=part(relfile(path),'Relationships',P)
            n=max([int(x.get('id','0')) for x in root.iterfind('.//{*}cNvPr')]+[0])
            for item in items:
                i,j=item['row'],item['col']
                if sheet.free(i,j)!=j:raise ValueError('目标单元格已有内容，请重新预览')
                raw,ext,(w,h)=compact(item['path'],edge)
                name='ID_'+uuid.uuid4().hex.upper();n+=1
                file='xl/media/'+name+'.'+ext
                media[file]=raw
                if not any(x.get('Extension','').lower()==ext for x in ct):
                    ct.insert(0,E.Element(tag(CT,'Default'),Extension=ext,ContentType='image/'+('jpeg' if ext=='jpg' else ext)))
                rid=relate(rel,R+'/image',posixpath.relpath(file,posixpath.dirname(path)))
                if floating:
                    cw=max(1,int(sheet.widths.get(j,8.43)*7+5))*9525
                    ch=sheet.height(i)
                    scale=min(cw/w,ch/h)*.96
                    dx=(cw-w*scale)/2;dy=(ch-h*scale)/2
                    anchor=child(root,X,'twoCellAnchor',editAs='twoCell')
                    for k,x,y in [('from',dx,dy),('to',cw-dx,ch-dy)]:
                        p=child(anchor,X,k)
                        for a,b in [('col',j-1),('colOff',x),('row',i-1),('rowOff',y)]:child(p,X,a).text=str(int(b))
                    picture(anchor,n,name,rid,int(w*scale),int(h*scale));child(anchor,X,'clientData')
                else:
                    picture(child(root,C,'cellImage'),n,name,rid,w*9525,h*9525)
                    fillcell(sheet,i,j,name)
        dst.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as tmp:path=Path(tmp.name)
        try:
            with ZipFile(path,'w',ZIP_DEFLATED) as out:
                for name in z.namelist():
                    if name not in changes:out.writestr(name,z.read(name))
                for name,el in changes.items():out.writestr(name,data(el))
                for name,raw in media.items():out.writestr(name,raw)
            with ZipFile(path) as check:
                if check.testzip():raise ValueError('输出文件损坏')
                actual=loadsheets(check)
                for title,items in plans.items():
                    observed={(p['row'],p['col']) for p in actual[title].pictures if p['path'] in media}
                    if observed!={(x['row'],x['col']) for x in items}:raise ValueError('图片行列校验失败')
            if os.name=='nt':path.rename(dst)
            else:os.link(path,dst)
        finally:path.unlink(missing_ok=True)
    return dst
