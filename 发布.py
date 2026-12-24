from pathlib import Path
import shutil, zipfile,importlib.metadata as meta,sys,json
folder=Path(sys.argv[1] if len(sys.argv)>1 else '交付');folder.mkdir(exist_ok=True,parents=True)
target=folder/'PDF盖章助手V1.2'
target.mkdir(exist_ok=True)
lic=target/'第三方许可'
shutil.copytree('licenses',lic,dirs_exist_ok=True)
shutil.copy('app/SignPDF-LICENSE.txt',lic)
shutil.copy(Path(sys.base_prefix)/'LICENSE.txt',lic/'Python.txt')
for row in Path('requirements.txt').read_text(encoding='utf-8-sig').splitlines():
    dist=meta.distribution(row.split('==')[0])
    for item in dist.files:
        if '.dist-info/' in str(item) and item.name.lower().startswith(('license','copying','notice')) and 'commercial' not in str(item).lower():
            shutil.copy(dist.locate_file(item),lic/(dist.name+'-'+item.name))
for ext in ['*.js','*.css','*.html']:
    for js in Path('app').glob(ext):shutil.copy(js,Path('dist/SealDesk/_internal')/js.name)
shutil.copytree('dist/SealDesk/_internal',target/'_internal',dirs_exist_ok=True,ignore=shutil.ignore_patterns('*.debug.pak'))
shutil.copy('dist/SealDesk/SealDesk.exe',target/'PDF 盖章助手 V1.2.exe')
(target/'使用说明.txt').write_text(Path('使用说明.md').read_text(encoding='utf-8').replace('## ','').replace('# ',''),encoding='utf-8-sig')
(target/'测试报告.txt').write_text(Path('测试报告.md').read_text(encoding='utf-8').replace('## ','').replace('# ',''),encoding='utf-8-sig')
examples=target/'测试样本';examples.mkdir(exist_ok=True)
for n in ['测试原件.pdf','白底样章.tiff','透明样章.tif']:shutil.copy(Path('测试记录')/n,examples)
for n in ['mixed.tif','partial.tif','faint.tif']:
    src=Path('测试记录/tiff')/n
    if src.exists():shutil.copy(src,examples/{'mixed.tif':'灰底带黑字.tif','partial.tif':'单点半透明.tif','faint.tif':'浅色印迹.tif'}[n])
for n,label in [('backgrounds.pdf','多种底色原件.pdf'),('shadow.tif','阴影红章.tif'),('shadow.pdf','阴影红章去底示例.pdf')]:
    f=Path('测试记录/paper')/n
    if f.exists():shutil.copy(f,examples/label)
for n in ['使用说明.md','测试报告.md','试盖预览.png','原PDF试盖.png','源码说明.md','工作台.png','批量预览.png','逐页核对.png']:
    if Path(n).exists():shutil.copy(n,folder)
shutil.copy('源码说明.md',lic)
def archive(paths,zpath):
    with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as f:
        for path,base in paths:
            for p in ([path] if path.is_file() else path.rglob('*')):
                if p.is_file() and not set(p.parts)&{'.git','__pycache__'}:f.write(p,p.relative_to(base))
    with zipfile.ZipFile(zpath) as f:assert not f.testzip()
    print(zpath,zpath.stat().st_size)
archive([(Path(n),Path('.')) for n in ['app','tests','SignPDF','licenses','build.ps1','requirements.txt','使用说明.md','源码说明.md','测试报告.md','发布.py']]+[(lic,folder)],folder/'源码与构建说明.zip')
archive([(target,folder)],folder/'PDF盖章助手V1.2-Windows-x64.zip')
