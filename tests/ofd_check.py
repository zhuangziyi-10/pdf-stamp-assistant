from pathlib import Path
import sys,tempfile
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from office_convert import convert,pdf
def check(root):
    src=root/'示例.ofd'
    ns='xmlns:ofd="http://www.ofdspec.org/2016"'
    with ZipFile(src,'w') as z:
        z.writestr('OFD.xml',f'<ofd:OFD {ns} Version="1.0" DocType="OFD"><ofd:DocBody><ofd:DocInfo><ofd:DocID>EF25323FC9AB4E129877000000000000</ofd:DocID></ofd:DocInfo><ofd:DocRoot>Doc_0/Document.xml</ofd:DocRoot></ofd:DocBody></ofd:OFD>')
        z.writestr('Doc_0/Document.xml',f'<ofd:Document {ns}><ofd:CommonData><ofd:MaxUnitID>20</ofd:MaxUnitID><ofd:PageArea><ofd:PhysicalBox>0 0 210 297</ofd:PhysicalBox></ofd:PageArea><ofd:PublicRes>PublicRes.xml</ofd:PublicRes></ofd:CommonData><ofd:Pages><ofd:Page ID="1" BaseLoc="Pages/Page_0/Content.xml"/></ofd:Pages></ofd:Document>')
        z.writestr('Doc_0/PublicRes.xml',f'<ofd:Res {ns} BaseLoc="Res"><ofd:Fonts><ofd:Font ID="2" FontName="SimSun"/></ofd:Fonts></ofd:Res>')
        z.writestr('Doc_0/Pages/Page_0/Content.xml',f'<ofd:Page {ns}><ofd:Area><ofd:PhysicalBox>0 0 210 297</ofd:PhysicalBox></ofd:Area><ofd:Content><ofd:Layer ID="3" Type="Body"><ofd:TextObject ID="4" Boundary="10 10 120 20" Font="2" Size="5"><ofd:TextCode X="0" Y="6">测试商品00101</ofd:TextCode></ofd:TextObject></ofd:Layer></ofd:Content></ofd:Page>')
    result=convert(dict(file=str(src),fmt='pdf'))
    with pdf.open(result['paths'][0]) as d:
        print(len(d),d[0].get_text()[:100]);assert len(d)==1 and '00101' in d[0].get_text()
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:check(Path(d))
