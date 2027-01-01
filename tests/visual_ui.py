"""Deterministic desktop captures and geometry checks; synthetic inputs only."""
from pathlib import Path
import sys
capture=Path(sys.argv[1]).resolve();capture.mkdir(parents=True,exist_ok=True)
exec(Path('tests/release.py').read_text(encoding='utf8').split('paths=[]')[0])
until('window.ready===true')
print('Actual device pixel ratio:',win.devicePixelRatioF(),flush=True)
try:
    with pdf.open() as d:
        page=d.new_page()
        page.insert_text((55,65),'OFFICE / DEMO 00101',fontsize=18)
        page.insert_text((55,110),'Purchase order - synthetic preview only',fontsize=12)
        for i in range(5):
            page.draw_rect(pdf.Rect(55,150+i*40,530,190+i*40),color=(.7,.75,.8))
            page.insert_text((70,175+i*40),f'00{i+1}    Office supplies                  {25+i}.00')
        d.save(out/'演示采购清单.pdf')
    for width,height in [(1300,850),(970,660)]:
        win.resize(width,height)
        click('stampTools')
        grab(str(capture/f'盖章空白-{width}.png'))
        for target,label in [('convertTools','格式转换'),('excelTools','表格图片'),('pdfTools','PDF工具'),('scanTools','扫描识别')]:
            click(target)
            assert js("document.body.scrollWidth<=innerWidth")
            assert js("document.querySelector('.officeNav [aria-current]').id")==target
            assert js("[...document.querySelectorAll('.officeNav button')].every(x=>{const r=x.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.height>=40})")
            grab(str(capture/f'{label}-{width}.png'))
        click('stampTools')
    task('await load('+json.dumps([str(out/'演示采购清单.pdf')])+')')
    until('!!doc&&!loading')
    for width,height in [(1300,850),(970,660)]:
        win.resize(width,height);QTest.qWait(350)
        assert not js("String(window.testResult||'').includes('ResizeObserver')"),js('window.testResult')
        grab(str(capture/f'文档预览-{width}.png'))
        click('convertTools')
        task('await dropInputs('+json.dumps([str(out/'演示采购清单.pdf')])+')')
        grab(str(capture/f'转换设置-{width}.png'))
        click('stampTools')
    # Actual Qt keyboard focus, not a CSS-only imitation.
    win.setAttribute(Qt.WA_DontShowOnScreen,False)
    win.show();win.raise_();win.activateWindow();win.focusProxy().setFocus();QTest.qWait(300)
    js("$('stampTools').focus()")
    QTest.keyClick(win.focusProxy(),Qt.Key_Tab);QTest.qWait(100)
    assert js("document.activeElement.id==='convertTools'")
    assert js("getComputedStyle(document.activeElement).outlineWidth==='2px'"),js("JSON.stringify([document.activeElement.id,document.activeElement.matches(':focus-visible'),getComputedStyle(document.activeElement).outline])")
    grab(str(capture/'键盘焦点.png'))
    print('PASS visual captures, navigation and viewport geometry',flush=True)
finally:
    win.allowed=True;win.close();app.quit()
