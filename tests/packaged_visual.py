"""Packaged startup, rendering and stamp export using isolated DEMO fixtures."""
import os,sys,json,subprocess,tempfile,shutil
from pathlib import Path
import pymupdf as pdf
exe=Path(sys.argv[1]).resolve();captures=Path(sys.argv[2]).resolve();captures.mkdir(parents=True,exist_ok=True)
for mode,flags in [('兼容显示',[]),('原生显示',['--native-render'])]:
 with tempfile.TemporaryDirectory(prefix='sealdesk-visual-') as td:
  root=Path(td);shutil.copytree(exe.parent/'测试样本',root/'测试记录')
  before=(root/'测试记录/测试原件.pdf').read_bytes()
  subprocess.run([str(exe),'--smoke','--fixtures','--white',*flags],cwd=root,env=dict(os.environ,LOCALAPPDATA=str(root)),timeout=75,check=True)
  data=json.loads((root/'smoke.json').read_text('utf8'))
  assert data,data
  text,ready,result=json.loads(data)
  assert ready and result and Path(result).is_file(),(ready,result)
  with pdf.open(result) as doc:
   assert len(doc)>0 and any(p.get_images() for p in doc)
   pages=len(doc)
  assert (root/'测试记录/测试原件.pdf').read_bytes()==before
  shutil.copy2(root/'app-preview.png',captures/(mode+'.png'))
  print('PASS packaged',mode,'startup, stamp export',pages,'pages, original unchanged',flush=True)
