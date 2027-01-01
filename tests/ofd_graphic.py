from pathlib import Path
import tempfile,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ofd_check import *
with tempfile.TemporaryDirectory() as t:
    root=Path(t).resolve()
    check(root)
    src=root/'graphic.ofd'
    with ZipFile(root/'示例.ofd') as old,ZipFile(src,'w') as z:
        for n in old.namelist():
            buf=old.read(n)
            if n.endswith('Content.xml'):
                graphic='<ofd:PathObject ID="5" Boundary="30 40 42 42" LineWidth="0.8" Stroke="true"><ofd:StrokeColor Value="210 20 30"/><ofd:AbbreviatedData>M 1 1 L 40 1 L 40 40 L 1 40 C</ofd:AbbreviatedData></ofd:PathObject><ofd:TextObject ID="6" Boundary="35 56 35 12" Font="2" Size="6"><ofd:FillColor Value="210 20 30"/><ofd:TextCode X="0" Y="7">样章</ofd:TextCode></ofd:TextObject>'
                buf=buf.replace(b'</ofd:Layer>',graphic.encode()+b'</ofd:Layer>')
            z.writestr(n,buf)
    f=convert(dict(file=str(src),fmt='pdf'))['paths'][0]
    with pdf.open(f) as d:
        p=d[0]
        print(p.get_text()[:60],len(p.get_drawings()))
        assert abs(p.rect.width-595.276)<.02 and abs(p.rect.height-841.89)<.02 and p.get_drawings()[0]["color"][0]>.8;pix=p.get_pixmap()
        a=pix.samples
        print(sum(r>g+80 for r,g in zip(a[0::3],a[1::3])))
        assert '样章' in p.get_text() and len(p.get_drawings()) and sum(r>g+80 for r,g in zip(a[0::3],a[1::3]))>500


