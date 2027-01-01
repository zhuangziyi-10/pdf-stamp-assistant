"""Closing the disposable image editor releases DOM without losing applied work."""
from pathlib import Path
exec(Path('tests/release.py').read_text('utf8').split('paths=[]')[0])
until('window.ready===true')
src=out/'demo.pdf'
with pdf.open() as d:
 d.new_page().insert_text((50,70),'DEMO ONLY');d.save(src)
image=root/'测试记录/白底样章.tiff';before=image.read_bytes()
try:
 task('await load('+json.dumps([str(src)])+')')
 for n in range(3):
  task('await dropInputs('+json.dumps([str(image)])+')')
  until("!!$('report')?.textContent")
  click('cancelInk');QTest.qWait(100)
  assert js("!modal.open&&!modal.querySelector('.inkdesk')&&marks.length===0&&closeState()==='clean'")
 task('await dropInputs('+json.dumps([str(image)])+')')
 until("!!$('report')?.textContent")
 click('apply');QTest.qWait(150)
 assert js("!modal.open&&!modal.querySelector('.inkdesk')&&marks.length===1&&m().w===40&&m().h>35")
 im=Image.open(io.BytesIO(base64.b64decode(js('m().src').split(',')[1])))
 assert min(im.size)>200,im.size
 click('undo');assert js('marks.length===0')
 click('redo');assert js('marks.length===1&&m().w===40')
 assert image.read_bytes()==before
 print('PASS editor 3 cancellations, real apply dimensions, undo/redo and original unchanged')
finally:
 win.allowed=True;win.close();app.quit()
