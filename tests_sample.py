"""Reproducible, non-identifying acceptance examples."""
import sys,tempfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import xlsxwriter
sys.path.insert(0,str(Path(__file__).parent/'app'))
from sheetwrite import writebook

def demo(out):
    folder=out/'商品图片'
    folder.mkdir(exist_ok=True)
    files=[]
    labels=['00101-1','00101-2','00102','00103']
    for j,code in enumerate(labels):
        im=Image.new('RGB',(1920,1080),'#f0f6f7')
        d=ImageDraw.Draw(im)
        color=['#026659','#0074a5','#c94f1c','#6139a5'][j]
        d.rounded_rectangle((130,120,1790,960),60,fill='white')
        d.rounded_rectangle((190,180,780,900),36,fill=color)
        d.text((360,397),f'{j+1:02}',font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',220),fill='white')
        for y,label,size in [(300,'DEMO   /   SAMPLE',48),(425,code,142),(650,'BATCH   024       SIZE   280 x 120 mm',34),(762,'Reference detail    ABC123   0123456789',24)]:
            d.text((865,y),label,font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',size),fill=color)
        f=folder/(code+'.jpg');im.save(f,quality=94);files.append(f)
    book=out/'示例商品清单.xlsx'
    with xlsxwriter.Workbook(book) as b:
        s=b.add_worksheet('清单');s.set_column('A:F',19)
        s.write_row(0,0,['商品编号','品名','单价','主图','备注','附图'],b.add_format({'bg_color':'#C6E6DE','bold':True}))
        for i in range(1,4):
            s.set_row(i,74)
            s.write_row(i,0,[f'0010{i}','示例 '+str(i),20*i])
        s.write(1,4,'本格有内容')
    plan=[dict(row=r,col=c,path=f) for (r,c),f in zip([(2,4),(2,6),(3,4),(4,4)],files)]
    writebook(book,out/'嵌图效果示例.xlsx',{'清单':plan})
