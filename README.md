![PDF 盖章助手 · SealDesk](docs/banner.png)

<p align="center">
  <img alt="V1.2" src="https://img.shields.io/badge/SealDesk-v1.2-00756a?style=flat-square">
  <img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-2463A1?style=flat-square">
  <img alt="AGPL 3.0" src="https://img.shields.io/badge/License-AGPL_3.0-00756a?style=flat-square">
</p>

<p align="center"><b>把印章放到 PDF 上，先试盖，再批量导出。</b><br>文件在 Windows 本机处理，无需上传。</p>

<p align="center"><a href="#start">快速上手</a>　·　<a href="使用说明.md">使用手册</a>　·　<a href="源码说明.md">构建指南</a>　·　<a href="README.en.md">English</a></p>

![从印章去底到批量预览的操作演示](docs/demo.gif)

*演示使用虚构表单和模拟后端。查看静态图：[去底](docs/cutout.png) · [定位](docs/workspace.png) · [批量预览](docs/batch.png) · [逐页核对](docs/review.png)*

<a id="start"></a>

## 第一次盖章

已有 Windows x64 分发包的用户，解压完整文件夹后运行 `SealDesk.exe`。从 GitHub 下载的源码需按下方步骤启动。

1. **打开 PDF**，点击「导入印章」。白底红章可选「红章净底」，用原 PDF 试盖，检查底下的文字是否清晰。
2. **拖动到盖章处**，在右侧输入实际宽度。比如章宽 40 毫米，就填 `40` 并锁定比例。
3. **选择页码并导出**。单份用「导出 PDF」，多份从「批量预览」进入，点击缩略图逐页核对后再确认。

| 遇到的情况 | 可以这样做 |
| --- | --- |
| 不同文件的纸张大小不一 | 勾选「距右定位」和「距下定位」，让印章与右下角保持相同距离 |
| 只想盖最后一页或指定几页 | 在「盖章范围」选最后一页、倒数第 N 页或指定页码 |
| 经常处理同一版式 | 保存盖章模板，下一次载入后复核位置 |
| 只有一份文件需要挪章 | 在批量预览中对该文件选择「查看与调整」 |

## 图片盖章与数字签章

**图片盖章**只添加可见图案。需要验签时，选择**数字签章**并使用含私钥的 P12/PFX 证书。测试用自签名证书不能证明单位授权。请仅使用已获授权的印章和证书。

> **本地记录**默认开启，最近 500 条记录以未加密形式保存在本机，可能包含文件名和印章名。可在「操作记录」中关闭并清空旧记录。详见[隐私说明](使用说明.md#本地记录与隐私)。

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

