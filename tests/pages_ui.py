from pathlib import Path
exec(Path('tests/release.py').read_text(encoding='utf8').split('paths=[]')[0])
until('window.ready===true')
with pdf.open() as d:
    d.new_page().insert_text((50,100),'Demo')
    d.save(out/'demo.pdf')
task('await load('+json.dumps([str(out/'demo.pdf')])+')')
until('!!doc&&!loading')
js("window.heldDoc=doc")
for size in [1300,970]:
    win.resize(size,850 if size>1000 else 660)
    for target,control in [('convertTools','addSources'),('excelTools','insertMode'),('pdfTools','selectPDF'),('scanTools','addSources'),('stampTools','open')]:
        click(target)
        print(target,js("document.querySelector('.officeNav [aria-current]')?.id"),flush=True)
        assert js(f"!!$('{control}')&&$('{control}').getBoundingClientRect().height>0")
        assert js("document.querySelector('.officeNav [aria-current]').id")==target
        assert js("!!document.querySelector('.layout').offsetWidth")== (target=='stampTools')
        assert js("!modal.matches(':modal')&&document.body.scrollWidth<=innerWidth&&doc===heldDoc")
        if target=='excelTools':
            if size==1300:click('insertMode')
            assert js("$('insertMode').getAttribute('aria-pressed')==='true'")
        grab('测试记录/'+target+str(size)+'.png')
click('convertTools')
task('await dropInputs('+json.dumps([str(out/'demo.pdf')])+')')
click('scanTools')
assert not js("!!$('fmt0')")
click('convertTools')
assert js("$('fmt0').value==='docx'")
task('await lock()')
assert js("!!$('fmt0')&&currentTool==='convertTools'")
click('startConvert')
until("!!$('againOffice')")
assert (out/'已转换'/'demo.docx').exists()
click('stampTools')
assert js("doc===heldDoc&&!modal.open")
print('PASS navigation, retained state, drag, lock, conversion')
win.allowed=True
win.close()
app.quit()
