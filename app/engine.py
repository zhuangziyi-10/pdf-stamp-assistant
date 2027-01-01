import io, os, json, base64, hashlib, datetime, uuid, logging, csv, tempfile
from pathlib import Path
from PIL import Image, ImageOps
import pymupdf as pdf
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from pyhanko.sign import signers, fields
from pyhanko.pdf_utils.reader import PdfFileReader
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.pdf_utils.images import PdfImage
from pyhanko.pdf_utils.layout import SimpleBoxLayoutRule, AxisAlignment, InnerScaling
from pyhanko.stamp import StaticStampStyle
from pyhanko.sign.validation import validate_pdf_signature
from pyhanko_certvalidator import ValidationContext
from functools import wraps
pdf.no_recommend_layout()
logging.getLogger('pyhanko').setLevel(logging.CRITICAL)
MM=72/25.4

def _release_pdf_cache(fn):
    @wraps(fn)
    def run(*args,**kwargs):
        try:return fn(*args,**kwargs)
        finally:
            # These operations open disposable Documents; their decoded images
            # cannot be reused by the next newly opened Document. Drop the real
            # MuPDF cache, not the process working set, once all contexts close.
            pdf.TOOLS.store_shrink(100)
    return run
def check(ok,msg):
    if not ok: raise ValueError(msg)
def digest(data):return hashlib.sha256(data).hexdigest()
def png(img):
    f=io.BytesIO()
    img.save(f,'PNG')
    return f.getvalue()
def url(data):return 'data:image/png;base64,'+base64.b64encode(data).decode()
def decode(src):return base64.b64decode(src.split(',',1)[1])
def atomic(path,data,replace=False):
    p=Path(path)
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(data)
    try:
        if replace:tmp.replace(p)
        else:
            for i in range(10000):
                dest=p if not i else p.with_stem(f'{p.stem} ({i})')
                try:tmp.rename(dest);return str(dest)
                except FileExistsError:continue
            raise ValueError('同名文件过多')
        return str(p)
    finally:tmp.unlink(missing_ok=True)
def vaultkey(password,salt):
    return Scrypt(salt=salt,length=32,n=32768,r=8,p=1).derive(password.encode())
def vaultsave(path,items,key,salt):
    raw=json.dumps(items,ensure_ascii=False).encode()
    nonce=os.urandom(12)
    atomic(path,b'SV01'+salt+nonce+AESGCM(key).encrypt(nonce,raw,b'SV01'),True)
def vaultopen(path,password):
    if not path.exists():
        check(len(password)>=8,'新密码至少 8 位')
        salt=os.urandom(16);key=vaultkey(password,salt)
        vaultsave(path,[],key,salt)
        return [],key,salt
    raw=path.read_bytes()
    salt=raw[4:20];key=vaultkey(password,salt)
    try:return json.loads(AESGCM(key).decrypt(raw[20:32],raw[32:],raw[:4])),key,salt
    except Exception:raise ValueError('印章库密码错误或文件损坏')
def makecert(name,pw):
    check(name.strip() and len(pw)>=8,'请填写名称，密码至少 8 位')
    key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
    dn=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,name)])
    now=datetime.datetime.now(datetime.timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(dn).issuer_name(dn).public_key(key.public_key())
       .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5))
       .not_valid_after(now+datetime.timedelta(days=730))
       .add_extension(x509.KeyUsage(True,True,False,False,False,False,False,None,None),True)
       .sign(key,hashes.SHA256()))
    return pkcs12.serialize_key_and_certificates(name.encode(),key,cert,None,ser.BestAvailableEncryption(pw.encode()))
def loadcert(path,pw):
    try:
        s=signers.SimpleSigner.load_pkcs12(str(path),passphrase=pw.encode())
        check(s,'无法读取')
    except Exception:raise ValueError('证书密码错误或文件不含可用私钥')
    c=s.signing_cert
    check(c.not_valid_before<=datetime.datetime.now(datetime.timezone.utc)<=c.not_valid_after,'证书过期或尚未生效')
    return s, c.subject.human_friendly+' · 有效至 '+str(c.not_valid_after.date())+(' · 自签名，身份未受外部认证' if c.subject==c.issuer else ' · 离线未核实信任链')
def signatures(raw,verify=True):
    rd=PdfFileReader(io.BytesIO(raw))
    sigs=rd.embedded_signatures
    if verify:
        for sig in sigs:
            vc=ValidationContext(allow_fetching=False)
            st=validate_pdf_signature(sig,signer_validation_context=vc)
            check(st.intact and st.valid and st.docmdp_ok and st.coverage.name in ('ENTIRE_FILE','ENTIRE_REVISION'),'签名完整性或修改权限检查未通过')
    return sigs
def opened(raw):
    doc=pdf.open(stream=raw,filetype='pdf')
    check(doc.is_pdf and len(doc)>0,'无有效 PDF 页面')
    check(not doc.is_encrypted and doc.xref_get_key(-1,'Encrypt')[0]=='null','加密文件，请先使用有权解密的副本')
    return doc
@_release_pdf_cache
def inspectfile(path):
    p=Path(path);raw=p.read_bytes()
    with opened(raw) as doc:
        sizes=[[page.rect.width/MM,page.rect.height/MM] for page in doc]
        signed=doc.get_sigflags()>0 or b'/ByteRange' in raw or any(list(pg.widgets(types=[pdf.PDF_WIDGET_TYPE_SIGNATURE])) for pg in doc)
        count=len(signatures(raw,False)) if signed else 0
        if not count:
            check(doc.permissions & pdf.PDF_PERM_MODIFY,'文件禁止修改')
        return dict(path=str(p),name=p.name,hash=digest(raw),pages=sizes,signed=count)
@_release_pdf_cache
def rendered(path,page,width):
    with opened(Path(path).read_bytes()) as doc:
        pg=doc[page];s=min(width/pg.rect.width,4000/max(pg.rect))
        return url(pg.get_pixmap(matrix=pdf.Matrix(s,s),colorspace=pdf.csRGB).tobytes('png'))
def prepare(m):
    im=Image.open(io.BytesIO(decode(m['src']))).convert('RGBA')
    w,h=m['w']*MM,m['h']*MM
    check(0<w<10000 and 0<h<10000,'印章尺寸异常')
    x,y=m['x']*MM,m['y']*MM
    if m.get('seam'):
        idx,num=m['seam']
        check(im.width>=num,'印章像素宽度不足以分割为这些页数')
        im=im.crop((round(im.width*idx/num),0,round(im.width*(idx+1)/num),im.height))
        w/=num
    elif m['r']:
        scale=min(12,2800/max(w,h))
        im=im.resize((max(1,round(w*scale)),max(1,round(h*scale))),Image.Resampling.LANCZOS)
        im=im.rotate(-m['r'],Image.Resampling.BICUBIC,expand=True)
        x+=(w-im.width/scale)/2;y+=(h-im.height/scale)/2
        w,h=im.width/scale,im.height/scale
    im.putalpha(im.getchannel('A').point(lambda a:a*m['a']/100))
    return im,pdf.Rect(x,y,x+w,y+h)
def place_image(pg,im,rect):
    rot=pg.rotation
    pg.set_rotation(0)
    try:
        pg.insert_image(rect,stream=png(im),keep_proportion=False)
    finally:
        pg.set_rotation(rot)

@_release_pdf_cache
def proof(job):
    """Render a disposable copy with the same bitmap, rotation and crop as export."""
    raw=Path(job['path']).read_bytes()
    check(digest(raw)==job['hash'],'原件发生变化，请重新打开')
    with opened(raw) as doc:
        pg=doc[job['page']]
        constrained=False
        for m in job['marks']:
            check(m['page']==pg.number,'预览页码不匹配')
            im,box=prepare(m)
            rect=box*pg.derotation_matrix
            if pg.rotation:im=im.rotate(pg.rotation,expand=True)
            if job.get('signed'):
                widgets=[a for a in pg.widgets(types=[pdf.PDF_WIDGET_TYPE_SIGNATURE]) if not a.is_signed and not a.field_flags&1]
                if widgets:
                    field=next((a for a in widgets if a.rect.contains((rect.tl+rect.br)*.5)),None)
                    check(field is not None,'请将印章放入本页空白签名框')
                    rect=field.rect
                    constrained=True
            place_image(pg,im,rect)
        scale=min(5,job['edge']/max(pg.rect.width,pg.rect.height))
        settings=dict(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB)
        if job['edge']>=512:
            # Render the same serialized PDF objects as the saved file. MuPDF's
            # live image cache can differ by a colour level on soft masks.
            with opened(doc.tobytes()) as saved:
                pix=saved[job['page']].get_pixmap(**settings)
        else:
            pix=pg.get_pixmap(**settings)
        return dict(src=url(pix.tobytes('png')),constrained=constrained)

@_release_pdf_cache
def export(job,signer=None):
    p=Path(job['path']);raw=p.read_bytes()
    check(digest(raw)==job['hash'],'原件已变化，请重新导入并预览')
    marks=job['marks'];check(marks,'没有印章')
    prev=signatures(raw) if job['signed'] else []
    if prev:
        check(signer and len(marks)==1 and not marks[0].get('seam'),'已有签名，只允许追加一枚证书签章')
        for sig in prev:
            check(sig.docmdp_level!=fields.MDPPerm.NO_CHANGES,'已锁定，禁止追加签名')
    style=spec=None
    field='Seal'+uuid.uuid4().hex[:14]
    with opened(raw) as doc:
        for m in marks:
            idx=m['page'];pg=doc[idx]
            im,box=prepare(m)
            check(box.x0>=-.3 and box.y0>=-.3 and box.x1<=pg.rect.width+.3 and box.y1<=pg.rect.height+.3,'印章越界，请调整位置')
            rot=pg.rotation
            rect=box*pg.derotation_matrix
            if rot:im=im.rotate(rot,expand=True)
            if not prev:
                place_image(pg,im,rect)
            else:
                widgets=[a for a in pg.widgets(types=[pdf.PDF_WIDGET_TYPE_SIGNATURE]) if not a.is_signed and not a.field_flags&1]
                if widgets:
                    w=next((a for a in widgets if a.rect.contains(rect.tl+(rect.br-rect.tl)*.5)),None)
                    check(w is not None,'请将印章放入本页空白签名框')
                    field=w.field_name
                else:
                    pg.set_rotation(0)
                    q=rect*~pg.transformation_matrix
                    spec=fields.SigFieldSpec(field,on_page=idx,box=tuple(q))
                for sig in prev:
                    check(not sig.fieldmdp or not sig.fieldmdp.is_locked(field),'签名域已锁定')
                style=StaticStampStyle(border_width=0,background=PdfImage(im),background_layout=SimpleBoxLayoutRule(AxisAlignment.ALIGN_MID,AxisAlignment.ALIGN_MID,inner_content_scaling=InnerScaling.STRETCH_TO_FIT))
        if not prev:raw=doc.tobytes(deflate=True)
    if signer:
        wr=IncrementalPdfFileWriter(io.BytesIO(raw))
        raw=signers.PdfSigner(signers.PdfSignatureMetadata(field_name=field),signer,stamp_style=style,new_field_spec=spec).sign_pdf(wr).getvalue()
        check(len(signatures(raw))==len(prev)+1,'签名复核失败')
    with opened(raw) as out:check(len(out)==len(job['pages']),'导出页数不符')
    check(digest(p.read_bytes())==job['hash'],'处理期间原件已变化')
    return atomic(job['out'],raw)

