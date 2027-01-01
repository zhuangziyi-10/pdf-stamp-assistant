"""Page analysis shared by DOCX, XLSX, text and Markdown exporters."""
import io,re,math
import pymupdf as fitz
from PIL import Image
from dataclasses import dataclass,field

@dataclass
class Table:
    box:tuple
    rows:list
    cells:list
    images:dict=field(default_factory=dict)
    merges:list=field(default_factory=list)
    @property
    def key(self):
        return tuple(re.sub(r'\s+','',x).casefold() for x in self.rows[0])
    def attach(self,pic):
        rect=fitz.Rect(pic['bbox'])
        hits=[]
        for r,row in enumerate(self.cells):
            for c,loc in enumerate(row):
                if loc:
                    area=(fitz.Rect(loc)&rect).get_area()
                    if area>0:hits.append((area,r,c))
        hits.sort(reverse=True)
        if not hits or hits[0][0]<rect.get_area()*.55:return False
        _,r,c=hits[0]
        self.images.setdefault((r,c),[]).append(pic)
        return True
    def md(self):
        rows=['| '+' | '.join(v.replace('|',r'\|').replace('\n','<br>') for v in row)+' |' for row in self.rows]
        rows.insert(1,'| '+' | '.join(['---']*len(self.rows[0]))+' |')
        return '\n'.join(rows)
    def spans(self):
        if not self.cells:return
        xs=[min((row[j][0] for row in self.cells if row[j]),default=math.inf) for j in range(len(self.rows[0]))]
        ys=[min((v[1] for v in row if v),default=math.inf) for row in self.cells]
        for r,row in enumerate(self.cells):
            for j,b in enumerate(row):
                if not b:continue
                endcol=j;endrow=r
                while endcol+1<len(row) and xs[endcol+1]<b[2]-.8:endcol+=1
                while endrow+1<len(ys) and ys[endrow+1]<b[3]-.8:endrow+=1
                if (endcol>j or endrow>r) and all(not self.cells[y][x] for y in range(r,endrow+1) for x in range(j,endcol+1) if (y,x)!=(r,j)):
                    self.merges.append((r,j,endrow,endcol))

@dataclass
class Layout:
    page:int
    width:float
    height:float
    blocks:list
    warnings:list=field(default_factory=list)
    def text(self,md=False):
        lines=[]
        for b in self.blocks:
            if 'table' in b:
                t=b['table']
                lines.append(t.md() if md else '\n'.join('\t'.join(row) for row in t.rows))
            elif 'text' in b:lines.append(('## ' if md and b.get('size',0)>=17 else '')+b['text'])
        return '\n\n'.join(lines) if md else '\n'.join(lines)

def inside(tables,box):
    p=fitz.Rect(box)
    return any((p&fitz.Rect(t.box)).get_area()>.55*p.get_area() for t in tables)

def page_layout(page,force_ocr=False):
    result=Layout(page.number+1,page.rect.width,page.rect.height,[])
    raw=page.get_text('dict',sort=True)
    text=[line for b in raw['blocks'] if b['type']==0 for line in b['lines']]
    pics=[b for b in raw['blocks'] if b['type']==1 and b.get('image')]
    if force_ocr or (not text and (pics or page.get_drawings())):
        from scanread import readscan
        pix=page.get_pixmap(matrix=fitz.Matrix(2,2),colorspace=fitz.csRGB,alpha=False)
        return readscan(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),page.number+1)
    tables=[]
    if text:
        for t in page.find_tables().tables:
            if t.row_count<2 or t.col_count<2:continue
            rows=[[(v or '').strip() for v in row] for row in t.extract()]
            if not any(any(row) for row in rows):continue
            tb=Table(t.bbox,rows,[list(row.cells) for row in t.rows])
            tb.spans();tables.append(tb)
    for line in text:
        if inside(tables,line['bbox']):continue
        txt=''.join(s['text'] for s in line['spans']).strip()
        if txt:result.blocks.append(dict(text=txt,bbox=line['bbox'],size=max(s['size'] for s in line['spans']),bold=any(s['flags']&16 for s in line['spans'])))
    for pic in pics:
        if any(t.attach(pic) for t in tables):continue
        if inside(tables,pic['bbox']):result.warnings.append(f'第 {page.number+1} 页图片跨行，请复核对应关系')
        result.blocks.append(pic)
    result.blocks.extend(dict(table=t,bbox=t.box) for t in tables)
    result.blocks.sort(key=lambda b:(round(b['bbox'][1]/3),b['bbox'][0]))
    return result

def fallback_table(lines):
    groups=[]
    for b in sorted(lines,key=lambda b:b['bbox'][1]):
        if not groups or b['bbox'][1]-groups[-1][0]['bbox'][1]>max(3,b.get('size',10)*.6):groups.append([])
        groups[-1].append(b)
    if not groups:return None
    for row in groups:row.sort(key=lambda b:b['bbox'][0])
    anchors=max(groups,key=len)
    starts=[b['bbox'][0] for b in anchors]
    rows=[]
    for row in groups:
        vals=['']*len(anchors);last=-1
        for k,b in enumerate(row):
            j=min(range(last+1,len(starts)-len(row)+k+1),key=lambda n:abs(starts[n]-b['bbox'][0]))
            vals[j]=b['text'];last=j
        rows.append(vals)
    return Table((0,0,0,0),rows,[])

def excel_tables(layouts,mode,warnings):
    out=[]
    for layout in layouts:
        ts=[b['table'] for b in layout.blocks if 'table' in b]
        lines=[b for b in layout.blocks if 'text' in b]
        if not ts and lines:
            ts=[fallback_table(lines)]
            warnings.append(f'第 {layout.page} 页没有明确网格，已按文字位置分列，请复核')
        elif lines:
            warnings.append(f'第 {layout.page} 页另有表外文字，见“待核对”表')
        if not ts:
            warnings.append(f'第 {layout.page} 页未提取到表格数据')
            continue
        for t in ts:
            compatible=out and out[-1][0][1].key==t.key and any(t.key)
            if out and (mode=='one' or mode=='page' and out[-1][-1][0]==layout.page or mode=='auto' and compatible and out[-1][-1][0]+1==layout.page):
                out[-1].append((layout.page,t))
            else:out.append([(layout.page,t)])
    if not out:raise ValueError('未找到可编辑数据，请检查页面或使用扫描识别')
    return out
