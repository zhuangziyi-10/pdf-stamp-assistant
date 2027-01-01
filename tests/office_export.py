import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from officehost import office_export
from convert_layout import test,fitz
from layoutread import page_layout
from documentout import word,excel

def check(td):
    test(td)
    for ext in ['xlsx','docx']:
        src=td/('auto.'+ext)
        dest=td/(ext+'.pdf')
        office_export(src,dest)
        with fitz.open(dest) as d:
            text=''.join(p.get_text() for p in d)
            print(ext,len(d),text[:120],sum(len(p.get_images()) for p in d),flush=True)
            assert '00101' in text and '00102' in text
            placements=[p.get_image_info() for p in d]
            print('image placements',[[x['bbox'] for x in group] for group in placements],flush=True)
            assert sum(map(len,placements))>=2
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:check(Path(d))
