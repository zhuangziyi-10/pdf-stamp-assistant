from pathlib import Path
exec(Path('tests/release.py').read_text(encoding='utf8').split('paths=[]')[0])
demo=root.parent/'交付/V2.0测试版/全能办公助手V2.0/测试样本'
src=out/'工作台.pdf'
src.write_bytes((demo/'测试原件.pdf').read_bytes())
before=src.read_bytes()
until('window.ready===true')
task("await dropInputs("+json.dumps([str(src),str(demo/'白底样章.tiff')])+")")
click('apply')
until("!!m()&&!modal.open")
js("Object.assign(m(),{x:84,y:116,r:15,scope:'all'});sync()")
width(45)
width(38)
assert js("m().w===38&&closeState()==='dirty'")
snapshot="JSON.stringify([pg,sel,marks,undo.length,redo.length,zoom])"
held=js(snapshot)
for repeat in range(3):
    for tool in ['convert','excel','pdf','scan','stamp']:
        click(tool+'Tools')
        assert js(snapshot)==held,tool
        assert js("document.querySelector('.officeNav [aria-current]').id")==tool+'Tools'
    assert js("closeState()==='dirty'&&!modal.open")
    click('undo')
    assert js("m().w===45")
    click('redo')
    assert js("m().w===38")
    assert src.read_bytes()==before and not (out/'已盖章').exists()
print('PASS 15 tab changes, rotation, size, position, undo, redo, original retained')
win.allowed=True
win.close()
app.quit()
