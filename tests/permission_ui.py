"""Real desktop bridge; no user settings or actual office host required."""
from pathlib import Path
exec(Path('tests/release.py').read_text(encoding='utf8').split('paths=[]')[0])
import xlsxwriter
source=out/'sample.xlsx'
with xlsxwriter.Workbook(source) as book:book.add_worksheet().write(0,0,'00101')
until('window.ready===true')
js('converter('+json.dumps([str(source)])+')')
click('startConvert');until("!!$('policyDeny')")
assert '公网' in js('document.body.innerText')
assert not (out/'已转换').exists()
click('policyBack');until("!!$('startConvert')")
click('startConvert');until("!!$('policyDeny')")
click('policyDeny');until("!!$('officePrivacy')")
policy=out/'SignPDF-Local-CN'/'office-permission.txt'
assert policy.read_text()=='deny'
click('startConvert');until("!!$('policyBack')")
assert not (out/'已转换').exists()
click('policyBack');until("!!$('startConvert')")
js("$('fmt0').value='csv';$('fmt0').dispatchEvent(new Event('change'))")
click('startConvert');until("!!$('againOffice')")
assert '00101' in next((out/'已转换').glob('*.csv')).read_text(encoding='utf-8-sig')
click('againOffice');until("!!$('officePrivacy')")
click('officePrivacy');until("!!$('policyAllow')")
click('policyAllow');until("!!$('officePrivacy')")
assert policy.read_text()=='allow'
js('converter([])');click('officePrivacy');until("!!$('policyDeny')")
click('policyDeny');until("!!$('officePrivacy')")
assert policy.read_text()=='deny'
print('PASS ask, cancel, deny, CSV independent, allow, disable again')
win.allowed=True
win.close()
app.quit()
