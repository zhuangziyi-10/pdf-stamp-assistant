![SealDesk for Windows](docs/banner.png)

# SealDesk · PDF Stamp Assistant

[简体中文](README.md) · Windows x64 · v1.2 · [AGPL-3.0](LICENSE)

Place a stamp on a PDF, check it against the original text, and export multiple files locally. The desktop interface is in Simplified Chinese.

![Background removal, positioning and batch preview with sample data and a mock backend](docs/demo.gif)

## Try it

Extract the full Windows package and run `SealDesk.exe`, or use the source instructions below.

1. Open a PDF (**打开 PDF**) and import a stamp (**导入印章**). Preview the result over the original page.
2. Drag the stamp into place, set its width in millimetres and choose the target pages. For mixed page sizes, anchor it to the right and bottom edges.
3. Export the current PDF (**导出 PDF**) or open batch preview (**批量预览**) to inspect each file before export.

Image stamps add a visible mark. For a verifiable digital signature, use **数字签章** with an authorized P12/PFX certificate. Self-signed test certificates do not establish organizational authority.

**Privacy.** The local activity log is enabled by default. It stores up to 500 unencrypted records, which may include document and stamp names. Disable logging and clear existing entries separately under **操作记录**.

## Run from source

Use Python 3.12 on Windows x64. Run these commands in PowerShell from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app\main.py
```

Run `.\build.ps1` to build the desktop application. See the [Chinese build notes](源码说明.md). Use fictional documents in issue reports and never attach private keys.

New application code is licensed under [AGPL-3.0](LICENSE). The original [SignPDF](https://github.com/philippebaque/SignPDF) code by philippebaque retains its [MIT license](SignPDF/LICENSE). See [third-party notices](PDF盖章助手V1.2/第三方许可/).
