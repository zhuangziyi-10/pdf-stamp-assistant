# PDF 盖章助手 V1.2

在 Windows 上给 PDF 添加图片印章。可在本机处理印章底色、调整位置和大小，批量盖章后逐页核对。图片印章本身不具备数字签名的验证功能。

## 从源码启动

使用 Windows x64 和 Python 3.12，在仓库根目录打开 PowerShell。首次安装依赖需要联网。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app\main.py
```

运行 `./build.ps1` 打包，启动文件位于 `dist/SealDesk/SealDesk.exe`。分发时请保留整个运行目录并附上相应许可和源码。

## 文档

- [使用说明](使用说明.md)
- [源码结构与测试方法](源码说明.md)
- [V1.2 原交付测试报告](测试报告.md)

报告记录原交付环境中的结果。请使用虚构样本复测，提交问题时不要上传真实印章、合同或证书私钥。

## 来源与许可

本版本新增源码采用 [AGPL-3.0](LICENSE)。感谢 philippebaque 的 [SignPDF](https://github.com/philippebaque/SignPDF)。原始代码保留 [MIT 许可](SignPDF/LICENSE)，基线位于 SignPDF 目录。其他组件沿用各自许可，详见 [第三方许可](PDF盖章助手V1.2/第三方许可/)。
