"""Exercise the frozen worker without launching third-party office suites."""
import tempfile,json,subprocess,os,sys
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
src=exe.parent/'测试样本'/'示例商品清单.xlsx'
assert src.is_file()
def run(home,fmt,ms=False,explicit=False):
    with tempfile.TemporaryDirectory(prefix='sealdesk-') as t:
        td=Path(t)
        (td/'job.json').write_text(json.dumps(dict(file=str(src),out=str(home/'out'),fmt=fmt,ms=ms)),encoding='utf8')
        flags=['--allow-office'] if explicit else []
        subprocess.run([str(exe),'--office-worker',*flags,t],cwd=t,env=dict(os.environ,LOCALAPPDATA=str(home)),
                       timeout=90,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        return json.loads((td/'result.json').read_text(encoding='utf8'))
with tempfile.TemporaryDirectory() as td:
    home=Path(td)
    assert '首次使用' in run(home,'pdf')['error']
    policy=home/'SignPDF-Local-CN'/'office-permission.txt'
    policy.parent.mkdir(exist_ok=True)
    policy.write_text('deny',encoding='utf8')
    for ms in (True,False):
        for explicit in (True,False):
            assert '已禁用' in run(home,'pdf',ms,explicit)['error']
    assert not (home/'out').exists()
    assert all(Path(p).is_file() for p in run(home,'csv')['paths'])
    print('PASS first-use gate, WPS and MS disabled including explicit command, local CSV available')
