"""Check native TIFF import, cancel, preview, re-open and PDF alpha through the real Qt bridge."""
from pathlib import Path
import os,sys,json,time,io,base64
from PIL import Image,ImageDraw,ImageChops
import pymupdf as pdf
root=Path.cwd()
out=root/'测试记录'/'tiff'
out.mkdir(exist_ok=True,parents=True)
os.environ['LOCALAPPDATA']=str(out)
stamp=Image.open(root/'测试记录'/'透明样章.tif').convert('RGBA')
fixtures=[]
for name,method in [('white','red'),('gray','red'),('mixed','red'),('clear','orig'),('partial','red'),('faint','red')]:
    im=Image.new('RGBA',stamp.size,'#ccc' if name in ['mixed','gray'] else 'white')
    if name=='mixed':
        draw=ImageDraw.Draw(im)
        draw.text((28,115),'BLACK TEXT',font_size=50,fill='#171717')
        draw.rectangle((24,279,400,308),fill='#121212')
    if name=='clear':im=stamp.copy()
    else:im.paste('#ffe5e5' if name=='faint' else '#d01624',mask=stamp.getchannel('A'))
    if name=='partial':im.putpixel((0,0),(255,255,255,150))
    filename=out/(name+'.tif')
    im.save(filename,compression='tiff_lzw')
    fixtures.append([name,method,str(filename),str(filename.with_suffix('.pdf'))])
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
 while(!window.ready)await pause(50)
 const check=(pass,what)=>{if(!pass)throw Error(what)}
 const resp=[]
 await load([ORIGINAL])
 for(const [name,method,path,out] of SAMPLES){
  await dropInputs([path])
  check($('method').value===method,'auto '+name+' '+$('method').value)
  $('cancelInk').click()
  check(marks.length===0,'cancel')
  await pause(40)
  await dropInputs([path])
  if(name==='white'){window.capturePreview=true;await pause(500);window.capturePreview=false}
  const pixels=()=>{const B=$('preview');return B.getContext('2d').getImageData(0,0,B.width,B.height)}
  const before=pixels()
  const cropped=trimTransparentBounds(before,0)
  const status=$('report').textContent
  $('apply').click()
  check(marks.length===1,'apply')
  const expected=m().src
  await pause(30)
  await cutout({...m()},true)
  const after=pixels()
  check(after.width===cropped.width&&after.height===cropped.height,'size')
  check(after.data.every((v,i)=>i%4!==3||v===cropped.data[i]),'alpha')
  $('apply').click()
  check(expected===m().src,'saved png')
  const q=plan(doc,marks)
  const file=await call('export',{...doc,marks:q.marks,cert:false,out})
  resp.push({name,status,file,expected})
  $('remove').click()
  await pause(25)
 }
 await call('display','native')
 window.flow=resp
})().catch(e=>window.flow={error:String(e),trace:e.stack})
""".replace('ORIGINAL',json.dumps(str(root/'测试记录'/'测试原件.pdf'))).replace('SAMPLES',json.dumps(fixtures))
win.loadFinished.connect(lambda ok:win.page().runJavaScript(js))
def complete(v):
    if not v:return
    tm.stop()
    (out/'data.json').write_text(v,encoding='utf8')
    app.quit()
def poll():
    win.page().runJavaScript("JSON.stringify(window.flow)",complete)
    win.page().runJavaScript("!!window.capturePreview",lambda v:win.grab().save(str(root/'试盖预览.png')) if v else None)
tm=QTimer();tm.timeout.connect(poll);tm.start(120)
QTimer.singleShot(45000,lambda:app.exit(1))
assert app.exec()==0
v=json.loads((out/'data.json').read_text('utf8'))
if isinstance(v,dict):raise AssertionError(str(v))
assert len(v)==6
for entry in v:
    data=base64.b64decode(entry.pop('expected').split(',')[1])
    png=Image.open(io.BytesIO(data)).convert('RGBA')
    alpha=png.getchannel('A')
    with pdf.open(entry['file']) as d:
        xref,mask=d[0].get_images()[0][:2]
        assert mask
        restored=Image.open(io.BytesIO(d.extract_image(mask)['image'])).convert('L')
        assert restored.size==alpha.size
        assert ImageChops.difference(restored,alpha).getbbox() is None
        assert alpha.getpixel((207,284))==0 and alpha.getpixel((7,205))>70
        assert d[0].get_text().strip()
        entry['size']=png.size
        entry['alpha']='match'
        print(entry['name'],entry['status'],png.size,entry['alpha'])
assert (out/'SignPDF-Local-CN'/'render-v11.txt').read_bytes()==b'native'
(out/'validation.json').write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
print('NATIVE TIFF FLOW PASS')
