"""Compare rendered PDF pixels under a stamp against the actual original."""
from pathlib import Path
import os,sys,json,io
from PIL import Image,ImageDraw,ImageChops,ImageFilter
import pymupdf as pdf
root=Path.cwd()
out=root/'测试记录'/'paper'
out.mkdir(parents=True,exist_ok=True)
os.environ['LOCALAPPDATA']=str(out)
source=out/'backgrounds.pdf'
MM=72/25.4
with pdf.open() as d:
    for color in [(255,255,255),(243,235,224),(175,209,232),(178,178,178)]:
        pg=d.new_page(width=100*MM,height=100*MM)
        pg.draw_rect(pg.rect,fill=tuple(n/255 for n in color),color=None)
        for y in range(55,220,28):
            pg.insert_text((54,y),'DEMO    |    PDF PAPER TEST',fontsize=11)
            pg.draw_line((50,y+2),(234,y+2),color=(.25,.36,.45),width=.45)
    d.save(source)
alpha=Image.open(root/'测试记录/透明样章.tif').convert('RGBA').getchannel('A')
samples=[]
for name in ['shadow','warm','nearly_clear','white_veil','residue','blue','black']:
    im=Image.new('RGBA',alpha.size,'white')
    px=im.load()
    for x in range(im.width):
        for y in range(im.height):
            n=250-(x*7+y*11)%6
            if name=='shadow':n-=int(64*(y/420)**1.8)
            if name=='warm':n-=int(30*abs(x-210)/210)
            rgb=(n+4,n-3,n-8) if name=='warm' else (n+1,n,n-1)
            a={'nearly_clear':5,'white_veil':80,'residue':60 if x<22 else 0}.get(name,255)
            px[x,y]=(*rgb,a)
    im.paste({'blue':'#214ca0','black':'#282828'}.get(name,'#af292f'),mask=alpha)
    file=out/(name+'.tif')
    im.save(file,compression='tiff_lzw')
    samples.append([name,str(file),str(out/(name+'.pdf'))])
appdir=root/'app'
sys.path.insert(0,str(appdir))
f=appdir/'main.py'
ns={'__file__':str(f),'__name__':'__main__'}
exec(compile(f.read_text('utf8').split("if '--smoke'")[0],str(f),'exec'),ns)
win,app=ns['win'],ns['app']
from PySide6.QtCore import QTimer,Qt
win.setAttribute(Qt.WA_DontShowOnScreen,True)
win.resize(1240,820)
win.show()
js=r"""
(async()=>{
 const pause=n=>new Promise(r=>setTimeout(r,n))
 while(!window.ready)await pause(40)
 const check=(ok,what)=>{if(!ok)throw Error(what)}
 const list=[]
 await load([SOURCE]);await page(2)
 for(const [name,path,out] of SAMPLES){
  await dropInputs([path])
  const method=$('method').value
  check(method===(['black','blue'].includes(name)?'paper':'red'),name+' '+method)
  $('trim').click()
  const read=()=>Array.from($('trial').getContext('2d').getImageData(0,0,640,640).data)
  check(!$('usePage').hidden,'no document preview')
  $('usePage').click()
  const preview=read()
  $('compare').click()
  const orig=read()
  check(preview.some((p,i)=>p!==orig[i]),'missing ink')
  for(let y=387;y<480;y++)for(let x=240;x<370;x++)for(let c=0;c<4;c++){
    const i=4*(640*y+x)+c
    check(preview[i]===orig[i],'preview tint '+name)
  }
  $('compare').click()
  check(read().every((p,i)=>p===preview[i]),'preview changed on toggle')
  if(name==='shadow'){window.capture=true;await pause(580);window.capture=false}
  $('apply').click()
  await pause(60)
  if(name==='residue'){
   const current=m().src
   await cutout({...m()},true)
   check($('method').value==='applied','reopened')
   $('usePage').click();$('compare').click();$('apply').click()
   check(m().src===current,'compare affected output')
  }
  m().scope='all';sync()
  const q=plan(doc,marks)
  const file=await call('export',{...doc,marks:q.marks,cert:false,out})
  list.push([name,method,file]);$('remove').click()
  await pause(40)
 }
 window.result=list
})().catch(e=>window.result={error:String(e),trace:e.stack})
""".replace('SOURCE',json.dumps(str(source))).replace('SAMPLES',json.dumps(samples))
win.loadFinished.connect(lambda ok:win.page().runJavaScript(js))
results=[]
def complete(v):
    if v:
        results.append(json.loads(v));timer.stop();app.quit()
def poll():
    win.page().runJavaScript('JSON.stringify(window.result)',complete)
    win.page().runJavaScript('!!window.capture',lambda flag:win.grab().save(str(root/'原PDF试盖.png')) if flag else None)
timer=QTimer();timer.timeout.connect(poll);timer.start(150)
QTimer.singleShot(60000,lambda:app.exit(1))
assert app.exec()==0
rows=results[0]
assert isinstance(rows,list) and len(rows)==len(samples),rows
def render(page):
    p=page.get_pixmap(matrix=pdf.Matrix(10.5/MM,10.5/MM),alpha=False)
    return Image.frombytes('RGB',(p.width,p.height),p.samples).crop((315,315,735,735))
exterior=ImageChops.invert(alpha.filter(ImageFilter.MaxFilter(9)))
testMask=exterior.point(lambda v:255 if v==255 else 0)
with pdf.open(source) as d:
    pages=[render(pg) for pg in d]
stats=[]
for name,method,file in rows:
    with pdf.open(file) as d:
        assert len(d)==4
        for i,pg in enumerate(d):
            _,mask=pg.get_images()[0][:2]
            assert mask
            actual=Image.open(io.BytesIO(d.extract_image(mask)['image'])).convert('L')
            assert actual.size==alpha.size
            assert not ImageChops.multiply(actual,alpha.point(lambda v:255 if not v else 0)).getbbox(),name
            assert actual.getpixel((7,207))>200
            difference=ImageChops.difference(render(pg),pages[i])
            assert difference.getbbox() and pg.get_text().strip()
            residual=ImageChops.multiply(difference,testMask.convert('RGB'))
            assert residual.getbbox() is None,(name,i,residual.getbbox(),residual.getextrema())
            stats.append([name,i,testMask.histogram()[255],0])
    print(name,method,'4 backgrounds match')
(out/'report.json').write_text(json.dumps(stats),encoding='utf8')
print('COLOR PASS',len(stats),'pages',sum(r[2] for r in stats),'pixels')
