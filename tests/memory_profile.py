"""Windows process-tree Private Bytes sampler; no working-set trimming or GC."""
import ctypes as c,ctypes.wintypes as w,csv,json,os,sys,time,threading,subprocess,statistics,socket
from pathlib import Path
K=c.WinDLL('kernel32',use_last_error=True);P=c.WinDLL('psapi',use_last_error=True)
class Entry(c.Structure):
 _fields_=[('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),('heap',c.c_size_t),('module',w.DWORD),('threads',w.DWORD),('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),('name',w.WCHAR*260)]
class Memory(c.Structure):
 _fields_=[('cb',w.DWORD),('faults',w.DWORD)]+[(x,c.c_size_t) for x in ['peak_ws','ws','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile','private']]
K.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];K.CreateToolhelp32Snapshot.restype=w.HANDLE
K.Process32FirstW.argtypes=[w.HANDLE,c.POINTER(Entry)];K.Process32NextW.argtypes=K.Process32FirstW.argtypes
K.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];K.OpenProcess.restype=w.HANDLE
K.CloseHandle.argtypes=[w.HANDLE]
P.GetProcessMemoryInfo.argtypes=[w.HANDLE,c.POINTER(Memory),w.DWORD]
def processes():
 handle=K.CreateToolhelp32Snapshot(2,0);entry=Entry();entry.size=c.sizeof(entry);result={}
 try:
  ok=K.Process32FirstW(handle,c.byref(entry))
  while ok:
   result[entry.pid]=(entry.parent,entry.name);ok=K.Process32NextW(handle,c.byref(entry))
 finally:K.CloseHandle(handle)
 return result
def memory(pid):
 handle=K.OpenProcess(0x410,False,pid)
 if not handle:return None
 try:
  m=Memory();m.cb=c.sizeof(m)
  return (m.private,m.ws) if P.GetProcessMemoryInfo(handle,c.byref(m),c.sizeof(m)) else None
 finally:K.CloseHandle(handle)
def fixtures(folder):
 import pymupdf as pdf
 from PIL import Image,ImageDraw
 import io,random
 folder.mkdir(parents=True,exist_ok=True);paths=[]
 for file in range(3):
  path=folder/f'demo-{file}.pdf'
  with pdf.open() as doc:
   for n in range(12):
    im=Image.new('RGB',(1600,2100),'#f8f8f5');draw=ImageDraw.Draw(im);rng=random.Random(file*100+n)
    for k in range(120):
     x,y=rng.randrange(1500),rng.randrange(2000);draw.rectangle((x,y,x+55,y+35),fill=(rng.randrange(120,240),170,190))
    b=io.BytesIO();im.save(b,'JPEG',quality=85);im.close()
    page=doc.new_page();page.insert_image(pdf.Rect(30,160,565,780),stream=b.getvalue())
    page.insert_text((40,55),f'DEMO OFFICE MEMORY / {file} / PAGE {n+1}',fontsize=16)
    page.insert_text((40,90),'Synthetic purchase order 00101. Date 2027-01-01. Amount 23.50.',fontsize=11)
    page.insert_text((40,120),'Original quality and page size must remain unchanged.',fontsize=11)
   doc.save(path,deflate=True)
  paths.append(str(path.resolve()))
 (folder/'files.json').write_text(json.dumps(paths),encoding='utf8')
 return folder/'files.json'
def close_window(pid):
 U=c.WinDLL('user32');callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
 U.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)];U.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
 @callback
 def visit(hwnd,param):
  found=w.DWORD();U.GetWindowThreadProcessId(hwnd,c.byref(found))
  if found.value==pid:U.PostMessageW(hwnd,0x10,0,0)
  return True
 U.EnumWindows(visit,0)
def main():
 exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
 fixture=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else fixtures(out.parent/'fixtures')
 if (out/'samples.csv').exists():raise FileExistsError('Choose a new output directory; existing measurements are preserved')
 port=19327
 with socket.socket() as probe:
  probe.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1);probe.bind(('127.0.0.1',port))
 state=['startup'];stop=threading.Event();start=time.perf_counter();rows=[];details=[];seen={}
 env=dict(os.environ,LOCALAPPDATA=str(out/'settings'),QTWEBENGINE_REMOTE_DEBUGGING=f'127.0.0.1:{port}')
 app=subprocess.Popen([str(exe)],cwd=out,env=env)
 def sample():
  while not stop.is_set():
   current=processes();tree={app.pid};changed=True
   while changed:
    extra={pid for pid,(parent,name) in current.items() if parent in tree};changed=not extra.issubset(tree);tree|=extra
   totals=[0,0];main_values=(0,0);count=0;timestamp=round(time.perf_counter()-start,3)
   for pid in tree:
    value=memory(pid)
    if not value:continue
    count+=1;totals=[a+b for a,b in zip(totals,value)]
    if pid==app.pid:main_values=value
    if pid not in seen:seen[pid]=(current.get(pid),timestamp)
    details.append([timestamp,state[0],pid,*value])
   rows.append([timestamp,state[0],count,*totals,*main_values]);stop.wait(.25)
 sampler=threading.Thread(target=sample);sampler.start()
 try:
  controller=subprocess.Popen(['node',str(Path(__file__).with_name('memory_scenario.mjs')),str(port),str(fixture),*sys.argv[4:]],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf8')
  events=[]
  for line in controller.stdout:
   event=json.loads(line);event['elapsed']=round(time.perf_counter()-start,3);events.append(event)
   if 'stage' in event:state[0]=event['stage']
  err=controller.stderr.read();assert controller.wait()==0,err
  assert events[-1].get('complete'),events[-1:]
  (out/'events.json').write_text(json.dumps(events,indent=2),encoding='utf8')
 finally:
  stop.set();sampler.join();close_window(app.pid)
  try:app.wait(timeout=15)
  except subprocess.TimeoutExpired:raise RuntimeError(f'Test app did not exit normally: {app.pid}')
  for name,data,header in [('samples.csv',rows,['seconds','stage','processes','tree_private_bytes','tree_working_set','main_private_bytes','main_working_set']),('processes.csv',details,['seconds','stage','pid','private_bytes','working_set'])]:
   with (out/name).open('w',newline='',encoding='utf8') as f:w=csv.writer(f);w.writerow(header);w.writerows(data)
  (out/'process_inventory.json').write_text(json.dumps(seen,indent=2),encoding='utf8')
 summary=[]
 for stage in dict.fromkeys(row[1] for row in rows):
  group=[r for r in rows if r[1]==stage];tail=group[-20:]
  summary.append(dict(stage=stage,peak_private_mib=round(max(r[3] for r in group)/2**20,2),stable_private_mib=round(statistics.median(r[3] for r in tail)/2**20,2),stable_main_mib=round(statistics.median(r[5] for r in tail)/2**20,2),peak_working_set_mib=round(max(r[4] for r in group)/2**20,2)))
 (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8');print(json.dumps(summary))
if __name__=='__main__':main()
