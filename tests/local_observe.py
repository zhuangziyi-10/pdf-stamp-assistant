"""Sample TCP tables during WPS环境复核.ps1. Only aggregate counts are emitted."""
import ctypes as c,sys,subprocess,ipaddress,time,struct
from pathlib import Path
import win32process,win32api
script=Path(sys.argv[1]).resolve()
old=set(win32process.EnumProcesses())
names={}
records=set()
def sample():
    for pid in set(win32process.EnumProcesses())-old-names.keys():
        try:
            h=win32api.OpenProcess(0x1010,False,pid)
            try:full=Path(win32process.GetModuleFileNameEx(h,0))
            finally:h.Close()
        except win32api.error:
            continue
        name=full.name.lower()
        if name in ['wps.exe','et.exe','winword.exe','excel.exe','soffice.bin','soffice.exe','wpscloudsvr.exe'] or script.parent in full.parents:
            names[pid]=name
        else:names[pid]=''
    for family,size,offset,length in [(2,24,12,4),(23,56,24,16)]:
        n=c.c_ulong(0)
        fn=c.windll.iphlpapi.GetExtendedTcpTable
        fn(None,c.byref(n),0,family,5,0)
        for tries in range(3):
            buf=c.create_string_buffer(n.value)
            rc=fn(buf,c.byref(n),0,family,5,0)
            if rc!=122:break
        if rc:raise RuntimeError(rc)
        b=buf.raw
        for i in range(struct.unpack_from('<I',b)[0]):
            start=4+i*size
            pid=struct.unpack_from('<I',b,start+size-4)[0]
            if not names.get(pid):continue
            ip=ipaddress.ip_address(b[start+offset:start+offset+length])
            if ip.version==6 and ip.ipv4_mapped:ip=ip.ipv4_mapped
            state=struct.unpack_from('<I',b,start+(0 if family==2 else 48))[0]
            if not (ip.is_loopback or ip.is_unspecified):
                records.add((names[pid],'global' if ip.is_global else 'non-global',state))
if '--allow-office' not in sys.argv:raise SystemExit('WPS may connect to the internet. Confirm with --allow-office.')
p=subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-File',str(script),'-AllowOffice'],creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
count=0
try:
    while p.poll() is None:
        sample()
        count+=1
        time.sleep(.04)
finally:
    log=p.communicate(timeout=140)[0]
print('samples',count,'new tracked processes',sorted(x for x in names.values() if x),'remote TCP observed',sorted(records))
if p.returncode:raise RuntimeError(log.decode('gbk','replace')[-600:])
assert '全能办公助手 v2.0.exe' in names.values()
assert {'wps.exe','et.exe'}<=set(names.values())
assert not {'winword.exe','excel.exe','soffice.bin','soffice.exe'}&set(names.values())
assert not any(rec[0]=='全能办公助手 v2.0.exe' for rec in records)
