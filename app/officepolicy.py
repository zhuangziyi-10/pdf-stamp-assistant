"""Permission to launch an external desktop office suite, per Windows user."""
import os
from pathlib import Path

def location():
    return Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'SignPDF-Local-CN'/'office-permission.txt'

def policy():
    try:
        value=location().read_text(encoding='utf8').strip()
    except FileNotFoundError:
        return 'ask'
    except (OSError,UnicodeError):
        return 'deny'
    return value if value in ('allow','deny') else 'ask'

def check_request(request,explicit=False):
    ext=Path(request['file']).suffix.lower()
    if ext not in ('.doc','.docx','.xls','.xlsx') or (ext=='.xlsx' and request['fmt']=='csv'):
        return
    mode=policy()
    if mode=='deny':
        raise PermissionError('已禁用外部办公软件，请在格式转换的“联网与权限”中调整')
    if mode!='allow' and not explicit:
        raise PermissionError('首次使用前，请在格式转换的“联网与权限”中确认是否允许调用 WPS 或 Office')
