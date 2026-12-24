from engine import *
from PIL import ImageDraw
import sys
root=Path('测试记录').absolute();root.mkdir(exist_ok=True)
im=Image.new('RGBA',(420,420));dr=ImageDraw.Draw(im);dr.ellipse((2,2,417,417),outline='red',width=18);dr.text((84,150),'DEMO',font_size=82,fill='red');dr.rectangle((195,30,225,85),fill='red')
im.save(root/'透明样章.tif',compression='tiff_lzw')
bg=Image.new('RGB',im.size,'white');bg.paste(im,mask=im.getchannel('A'));bg.save(root/'白底样章.tiff')
doc=pdf.open()
for i in range(4):
    pg=doc.new_page(width=650,height=910);pg.insert_text((65,115),'DEMO / SIGNATURE PLACEMENT TEST    '+str(i+1),fontsize=18);pg.set_cropbox(pdf.Rect(20,30,615,872));pg.set_rotation(i*90)
p=root/'测试原件.pdf';doc.save(p);doc.close()
job=inspectfile(p);job['out']=str(root/'定位.pdf');job['marks']=[dict(x=60,y=75,r=0,w=40,h=40,a=100,src=url(png(im)),page=i) for i in range(4)]
q=export(job)
with pdf.open(q) as d:
 for pg in d:
    pix=pg.get_pixmap(matrix=pdf.Matrix(2,2))
    R,G,B=Image.frombytes('RGB',(pix.width,pix.height),pix.samples).split()
    from PIL.ImageChops import subtract
    box=tuple(round(z/2/MM,2) for z in subtract(R,G).getbbox());print(pg.rotation,box);assert max(abs(a-b) for a,b in zip(box,(60,75,100,115)))<.5
assert digest(p.read_bytes())==job['hash']
with tempfile.TemporaryDirectory() as t:
 v=Path(t)/'vault';items,k,s=vaultopen(v,'Test!123456');vaultsave(v,[dict(name='aaa')],k,s);assert vaultopen(v,'Test!123456')[0][0]['name']=='aaa'
 try:vaultopen(v,'invalid')
 except ValueError:pass
 else:raise AssertionError()
 for i in range(2):
    f=Path(t)/'temp.pfx';f.write_bytes(makecert('TEST ONLY '+str(i),'test00001'))
    signer,_=loadcert(f,'test00001')
    job['out']=str(root/f'签署{i+1}.pdf')
    out=export(job,signer);print(out)
    job=inspectfile(out);assert job['signed']==i+1
    job['marks']=[dict(x=120,y=110,r=-6,w=42,h=42,a=96,src=url(png(im)),page=0)]
print('PASS')
job.update(hash='wrong',signed=0)
try:export(job)
except ValueError as e:assert '原件已变化' in str(e)
else:raise AssertionError()
job=inspectfile(p)
job.update(out=str(root/'骑缝章.pdf'),marks=[dict(x=size[0]-10,y=60,w=40,h=40,r=0,a=100,src=url(png(im)),page=i,seam=[i,4]) for i,size in enumerate(job['pages'])])
with pdf.open(export(job)) as doc:
    for page in doc:
        assert len(page.get_images()) and page.get_text().strip()
print('SEAM AND CHANGE PASS')
