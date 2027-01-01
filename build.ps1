$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8='1'
$py = '.\.venv\Scripts\python.exe'
if (Test-Path ..\.venv\Scripts\python.exe) { $py = '..\.venv\Scripts\python.exe' }
if (!(Test-Path $py)) {
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}
& $py app/icon.py
& $py -m PyInstaller --noconfirm --windowed --name SealDesk --icon app/seal.ico --add-data "app/seal.ico;." --add-data "app/*.css;." --add-data "app/*.js;." --add-data "app/index.html;." --add-data "app/SignPDF-LICENSE.txt;." --exclude-module tkinter --exclude-module pymupdf4llm --exclude-module pymupdf_layout --collect-data docx --collect-data reportlab --collect-data rapidocr_onnxruntime --collect-binaries onnxruntime --collect-submodules easyofd --hidden-import win32timezone --collect-data pyhanko --collect-data pyhanko_certvalidator --collect-data certifi --copy-metadata pyhanko app/main.py
if ($LASTEXITCODE) {throw '打包失败'}

