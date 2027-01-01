"""Editable document writers for WPS and Office."""
import io,re,tempfile
from pathlib import Path
from PIL import Image
from layoutread import excel_tables
from sheetwrite import writebook
import xlsxwriter
import docx
from docx.shared import Pt
from docx.oxml.ns import qn

def clean(x):return re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F]','',str(x))
def as_png(pic):
    with Image.open(io.BytesIO(pic['image'])) as im:
        buf=io.BytesIO()
        if pic.get('mask'):
            with Image.open(io.BytesIO(pic['mask'])) as mask:
                im=im.convert('RGBA');im.putalpha(mask.convert('L'))
        im.convert('RGBA').save(buf,'PNG')
        return buf.getvalue()

def word(layouts,dest,mode,warnings):
    doc=docx.Document()
    if mode=='auto':
        mode='layout' if any(re.search('合同|协议|审批|申请表|签字|盖章',l.text()) or any('table' in b for b in l.blocks) for l in layouts) else 'edit'
    fixed=mode=='layout'
    normal=doc.styles['Normal'];normal.font.name='Calibri';normal.font.size=Pt(10.5)
    normal._element.rPr.rFonts.set(qn('w:eastAsia'),'宋体')
    normal.paragraph_format.space_after=Pt(0);normal.paragraph_format.line_spacing=1
    for ix,l in enumerate(layouts):
        if not ix or fixed:
            sec=doc.add_section() if ix else doc.sections[0]
            sec.page_width=Pt(l.width if fixed else 595)
            sec.page_height=Pt(l.height if fixed else 842)
            pad=min(36,l.width*.06,l.height*.06) if fixed else 54
            sec.left_margin=sec.right_margin=sec.top_margin=sec.bottom_margin=Pt(pad)
            width=sec.page_width.pt-2*pad
        prev=None;para=None;bottom=pad
        for block in l.blocks:
            a,b,c,d=block['bbox']
            if 'table' in block:
                t=block['table']
                table=doc.add_table(rows=len(t.rows),cols=len(t.rows[0]))
                table.style='Table Grid';table.autofit=False
                for j,col in enumerate(table.columns):
                    sizes=[row[j][2]-row[j][0] for row in t.cells if row[j]]
                    col.width=Pt(max(8,width*min(sizes)/(t.box[2]-t.box[0])) if sizes else width/len(t.rows[0]))
                    for cl in col.cells:cl.width=col.width
                for r,row in enumerate(table.rows):
                    for j,cell in enumerate(row.cells):
                        pp=cell.paragraphs[0]
                        run=pp.add_run(clean(t.rows[r][j]));run.bold=r==0;run.font.size=Pt(9)
                        for pic in t.images.get((r,j),[]):
                            pp.add_run().add_picture(io.BytesIO(as_png(pic)),width=Pt(max(8,min(94,table.columns[j].width.pt-12))))
                for y,x,Y,X in t.merges:table.cell(y,x).merge(table.cell(Y,X))
                para=prev=None
            elif 'image' in block:
                if fixed and (d-b)*(c-a)>l.width*l.height*.68 and l.text():
                    warnings.append(f'第 {l.page} 页大幅背景图未叠加，请核对原件')
                    continue
                pp=doc.add_paragraph()
                pp.add_run().add_picture(io.BytesIO(as_png(block)),width=Pt(max(1,min(width,c-a))))
                para=prev=None
            else:
                size=max(7,min(38,block.get('size',11)))
                text=clean(block['text'])
                join=not fixed and para is not None and prev and abs(prev['bbox'][0]-a)<10 and b-prev['bbox'][3]<size*.65 and abs(prev['size']-size)<1.5 and not re.search('[。！？：:;；]$',prev['text'])
                if not join:
                    para=doc.add_paragraph()
                    fmt=para.paragraph_format
                    if fixed:
                        fmt.left_indent=Pt(max(0,min(width-12,a-pad)))
                        fmt.space_before=Pt(max(0,b-bottom-2))
                        fmt.line_spacing=Pt(max(8,size*1.05))
                    else:fmt.space_after=Pt(5)
                elif re.search('[a-zA-Z0-9]$',prev['text']) and re.match('[a-zA-Z0-9]',text):text=' '+text
                run=para.add_run(text)
                run.font.size=Pt(size if fixed else 10.5 if size<15 else min(size,20))
                run.bold=bool(block.get('bold') or size>=17)
                prev=block
            bottom=max(bottom,d)
    if not any(l.text().strip() for l in layouts):raise ValueError('无可编辑文字，请先识别扫描页')
    doc.save(dest)
    docx.Document(dest)
    if fixed:warnings.append('排版优先已保留分节和页尺寸，请在 WPS 打印预览中复查分页')

def excel(layouts,dest,mode,warnings):
    groups=excel_tables(layouts,mode,warnings)
    with tempfile.TemporaryDirectory() as td:
        td=Path(td);tmp=td/'draft.xlsx';plans={};counter=0;notes=[]
        with xlsxwriter.Workbook(tmp,{'strings_to_urls':False,'strings_to_formulas':False}) as book:
            base={'font_name':'Microsoft YaHei','font_size':10,'valign':'vcenter','border':1,'border_color':'#CCD9DD','text_wrap':True}
            normal=book.add_format(base)
            header=book.add_format(dict(base,bold=True,bg_color='#DCEDEB',font_color='#165A53'))
            for gi,group in enumerate(groups,1):
                title='第'+str(group[0][0])+'页' if mode=='page' else '表格'+str(gi)
                sheet=book.add_worksheet(title);sheet.freeze_panes(1,0)
                sheet.set_landscape();sheet.fit_to_pages(1,0);sheet.repeat_rows(0)
                widths={};offset=0;last=None
                for page,t in group:
                    skip=int(bool(last and last==t.key and any(t.key) and mode!='page' and not any(r==0 for r,c in t.images)))
                    last=t.key
                    merged={(r,c):(rr,cc) for r,c,rr,cc in t.merges if r>=skip}
                    covered={(r,c) for (y,x),(Y,X) in merged.items() for r in range(y,Y+1) for c in range(x,X+1) if (r,c)!=(y,x)}
                    for r,row in enumerate(t.rows):
                        if r<skip:continue
                        idx=offset+r-skip
                        fmt=header if r==0 else normal
                        sheet.set_row(idx,24 if not r else min(180,max([23]+[17*(v.count('\n')+1) for v in row])))
                        for j,v in enumerate(row):
                            if (r,j) in covered:continue
                            widths[j]=max(widths.get(j,12),min(54,3+sum(2 if ord(x)>127 else 1 for x in v)))
                            if (r,j) in merged:
                                y,x=merged[r,j];sheet.merge_range(idx,j,offset+y-skip,x,clean(v),fmt)
                            else:sheet.write(idx,j,clean(v),fmt)
                        if r==skip:sheet.write_comment(idx,0,'原文件第 '+str(page)+' 页')
                    spare=len(row)
                    for (r,c),pics in sorted(t.images.items()):
                        if r<skip:continue
                        for num,pic in enumerate(pics):
                            j=c
                            if num or t.rows[r][c] or (r,c) in merged or (r,c) in covered:
                                j=spare;spare+=1
                                sheet.write(offset,j,'附图 '+str(j-len(row)+1),header)
                                warnings.append(f'第 {page} 页第 {r+1} 行的图片已移至附图列，请复核')
                            idx=offset+r-skip
                            counter+=1;path=td/f'img{counter}.png';path.write_bytes(as_png(pic))
                            sheet.set_row(idx,68);widths[j]=max(18,widths.get(j,0))
                            plans.setdefault(title,[]).append(dict(row=idx+1,col=j+1,path=path))
                    offset+=len(t.rows)-skip
                for j,w in widths.items():sheet.set_column(j,j,w)
            for l in layouts:
                has_grid=any('table' in b for b in l.blocks)
                for b in l.blocks:
                    if ('text' in b and has_grid) or 'image' in b:
                        notes.append((l.page,b))
            if notes:
                sheet=book.add_worksheet('待核对');sheet.set_column(0,0,14);sheet.set_column(1,1,70)
                sheet.write_row(0,0,['来源页','表外内容'],header)
                for i,(page,b) in enumerate(notes,1):
                    sheet.write(i,0,page)
                    if 'text' in b:sheet.write(i,1,clean(b['text']),normal)
                    else:
                        sheet.set_row(i,90);counter+=1
                        path=td/f'img{counter}.png';path.write_bytes(as_png(b))
                        plans.setdefault('待核对',[]).append(dict(row=i+1,col=2,path=path))
                        warnings.append(f'第 {page} 页有未匹配图片，见“待核对”表')
        if plans:writebook(tmp,dest,plans)
        else:Path(dest).write_bytes(tmp.read_bytes())
