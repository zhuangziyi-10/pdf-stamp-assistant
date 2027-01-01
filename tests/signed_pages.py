"""Acceptance 08/09/15. Run against the extracted Windows release."""
import sys,os,json,hashlib,subprocess,tempfile,base64,io
from pathlib import Path
import pymupdf as pdf
from PIL import Image
exe=Path(sys.argv[1]).resolve()
def launch(root,*flags):
    subprocess.run([str(exe),*flags],cwd=root,env=dict(os.environ,LOCALAPPDATA=str(root)),timeout=120,
                   creationflags=subprocess.CREATE_NO_WINDOW,check=True)
def worker(src,fmt,**kw):
    with tempfile.TemporaryDirectory(prefix='sealdesk-') as tmp:
        p=Path(tmp)
        job=dict(file=str(src),fmt=fmt,out=str(src.parent/'results'),**kw)
        (p/'job.json').write_text(json.dumps(job),encoding='utf8')
        launch(p,'--office-worker',tmp)
        return json.loads((p/'result.json').read_text('utf8'))
def digest(p):return hashlib.sha256(p.read_bytes()).digest()
def main(root):
    launch(root,'--self-test')
    for n in (1,2):
        src=root/'测试记录'/f'签署{n}.pdf'
        before=digest(src)
        assert src.read_bytes().count(b'/ByteRange')>=n
        for fmt in ('pages','decorate'):
            for preview in (True,False):
                result=worker(src,fmt,preview=preview,opt={'text':'不应写入'},order=[0])
                assert '签名' in result.get('error',''),result.keys()
                assert digest(src)==before and not (src.parent/'results').exists()
    print('PASS signed PDF: 8 preview/export rejections, originals unchanged',flush=True)
    src=root/'cover.pdf'
    logo=root/'logo.png'
    Image.new('RGBA',(88,48),(120,15,220,170)).save(logo)
    with pdf.open() as d:
        for n in range(4):
            p=d.new_page(width=440,height=620)
            p.insert_text((110,110),'SOURCE '+str(n))
            p.set_rotation(n*90)
        d.save(src)
    before=digest(src)
    for tile in (False,True):
        opt=dict(number=True,begin=3,total=True,numberAt='top2',cover=True,tile=tile,angle=21,opacity=40,width=85)
        opt['range']='1-3'
        if tile:opt['image']=str(logo)
        else:opt['text']='内部资料'
        job=dict(fmt='decorate',opt=opt)
        dest=worker(src,**job)
        assert 'paths' in dest,dest
        with pdf.open(dest['paths'][0]) as out,pdf.open(src) as original:
            assert len(out)==4
            for n,p in enumerate(out):
                preview=worker(src,**job,preview=True,index=n)
                k=min(2,1080/max(p.rect.width,p.rect.height))
                rendered=p.get_pixmap(matrix=pdf.Matrix(k,k))
                from PIL import ImageChops
                shown=Image.open(io.BytesIO(base64.b64decode(preview['src']))).convert('RGB')
                assert shown.size==(rendered.width,rendered.height)
                diff=ImageChops.difference(shown,Image.frombytes('RGB',shown.size,rendered.samples))
                delta=max(hi for lo,hi in diff.getextrema())
                print('page',n+1,'max delta',delta)
                assert delta<=2
                reopened=worker(Path(dest['paths'][0]),'pages',preview=True,index=n)
                check=Image.open(io.BytesIO(base64.b64decode(reopened['src']))).convert('RGB')
                assert check.size==shown.size
                # Require identical rendering of the saved PDF in the two runtimes.
                assert check.tobytes()==rendered.samples,(tile,n)
                if n in (0,3):
                    assert rendered.samples==original[n].get_pixmap(matrix=pdf.Matrix(k,k)).samples
                else:
                    assert f'第{n+2}页/共2页' in ''.join(p.get_text().split()),p.get_text()
                    assert (len(p.get_image_info())>1 if tile else len(p.get_image_info())==1)
    assert digest(src)==before
    print('PASS cover, range, numbering, rotated pages, text and tiled PNG. 8 comparisons.',flush=True)
    for filename,data,expected in [('broken.pdf',b'%PDF-broken',''),('locked.pdf',None,'解密')]:
        bad=root/filename
        if data:bad.write_bytes(data)
        else:
            with pdf.open(src) as doc:doc.save(bad,encryption=pdf.PDF_ENCRYPT_AES_256,user_pw='test',owner_pw='owner')
        orig=digest(bad)
        res=worker(bad,'txt')
        assert 'error' in res and expected in res['error'] and digest(bad)==orig,res
    paths=[Path(worker(src,'txt')['paths'][0]) for _ in range(2)]
    assert paths[0]!=paths[1] and paths[0].read_bytes()==paths[1].read_bytes()
    print('PASS damaged, encrypted, subsequent good, no overwrite.')
with tempfile.TemporaryDirectory() as tmp:main(Path(tmp))
