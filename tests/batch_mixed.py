from pathlib import Path
exec(Path('tests/release.py').read_text(encoding='utf8').split('paths=[]')[0])
if len(sys.argv)>1:
    # Exercise the released conversion worker through the real desktop UI.
    import subprocess
    worker=str(Path(sys.argv[1]).resolve())
    original_run=subprocess.run
    def released_run(command,*args,**kwargs):
        if '--office-worker' in command:
            command=[worker]+command[command.index('--office-worker'):]
        return original_run(command,*args,**kwargs)
    subprocess.run=released_run
until('window.ready===true')
paths=[]
for name in ['cancel','broken','locked','blocked','same','good']:
    dest=out/name;dest.mkdir()
    src=dest/(name+'.pdf')
    if name=='broken':src.write_bytes(b'%PDF-broken')
    else:
        with pdf.open() as d:
            d.new_page().insert_text((90,60),'DEMO 00101')
            if name=='locked':d.save(src,encryption=pdf.PDF_ENCRYPT_AES_256,user_pw='demo',owner_pw='owner')
            else:d.save(src)
    if name=='blocked':
        import win32security as sec,win32file,pywintypes
        target=dest/'已转换'
        # Apply a non-inheritable restriction only at creation of this empty test folder.
        sa=pywintypes.SECURITY_ATTRIBUTES()
        sa.SECURITY_DESCRIPTOR=sec.ConvertStringSecurityDescriptorToSecurityDescriptor(
            'D:(D;;0x2;;;WD)(A;;FA;;;OW)',sec.SDDL_REVISION_1)
        win32file.CreateDirectory(str(target),sa)
        try:(target/'probe.txt').write_text('test')
        except PermissionError:pass
        else:raise AssertionError('test directory is writable')
    if name=='same':
        (dest/'已转换').mkdir()
        (dest/'已转换/same.txt').write_text('old')
    paths.append(str(src))
hashes=lambda:[hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in paths]
before=hashes()
js('converter('+json.dumps(paths)+')')
js("all('.omit')[0].click()")
for i in range(5):
    js(f"$('fmt{i}').value='"+('md' if i==4 else 'txt')+f"';$('fmt{i}').dispatchEvent(new Event('change'))")
click('startConvert');until("!!$('officeReport')")
print(js("JSON.stringify(all('.suite tbody tr').map(x=>x.innerText.slice(0,50)))"))
assert not list((out/'blocked/已转换').iterdir())
assert js("all('.suite tbody tr').length===5&&all('.suite tbody .good').length===2")
assert not (out/'cancel/已转换').exists() and before==hashes()
assert (out/'same/已转换/same.txt').read_text()=='old'
assert '00101' in (out/'same/已转换/same (1).txt').read_text(encoding='utf8')
assert '00101' in (out/'good/已转换/good.md').read_text(encoding='utf8')
assert not list(out.rglob('.sealdesk-*.tmp'))
print('PASS mixed cancellation and isolated override')
win.allowed=True;win.close();app.quit()
