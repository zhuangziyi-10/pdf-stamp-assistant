"""Archive reviewed committed source only. Never packages local delivery folders."""
from pathlib import Path,PurePosixPath
import argparse,subprocess,zipfile,hashlib

def git(*args):
    return subprocess.check_output(['git','-c','safe.directory='+Path.cwd().as_posix(),*args])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref',default='HEAD');parser.add_argument('--output',default='public-source.zip')
    args=parser.parse_args()
    manifest=git('show',args.ref+':public-source-files.txt').decode('utf8').splitlines()
    tree=git('ls-tree','-r','--name-only','-z',args.ref).decode('utf8').strip('\0').split('\0')
    if set(manifest)!=set(tree):raise SystemExit('Committed source manifest does not match the Git tree')
    blocked={'.pdf','.pfx','.p12','.pem','.key','.zip','.exe','.dll','.pyd','.onnx','.ttf','.otf','.ttc','.lnk'}
    for name in tree:
        p=PurePosixPath(name)
        if p.suffix.lower() in blocked or any(s in {'交付','测试记录','内存复核','美化复核','.venv','__pycache__','.git'} for s in p.parts):
            raise SystemExit('Forbidden source archive artifact: '+name)
        if any(s in p.name.lower() for s in ['handoff','status.local','memory.local']):raise SystemExit('Private note: '+name)
    output=Path(args.output).resolve()
    subprocess.run(['git','-c','safe.directory='+Path.cwd().as_posix(),'archive','--format=zip','--prefix=pdf-stamp-assistant-2.0/','-o',str(output),args.ref],check=True)
    with zipfile.ZipFile(output) as archive:
        if archive.testzip():raise SystemExit('ZIP integrity failure')
        assert {n.removeprefix('pdf-stamp-assistant-2.0/') for n in archive.namelist() if not n.endswith('/')}==set(tree)
    print(output.name,output.stat().st_size,hashlib.sha256(output.read_bytes()).hexdigest())

if __name__=='__main__':main()
