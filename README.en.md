# Office Assistant V2.0 · PDF Stamp Assistant

[简体中文](README.md) · Windows x64 · [AGPL-3.0](LICENSE)

> V2.0 beta public source release. V1.2 history is preserved. No standalone Windows binary is distributed in this release; all feature source remains. See [publication scope](PUBLICATION.md) and [third-party notices](THIRD_PARTY.md).

Five desktop workspaces: PDF stamping and certificate signatures; supported document/image/OFD/CSV conversions; XLSX image extraction/insertion by identifier; PDF page, image, watermark and numbering tools; local OCR. No PPT conversion or promise of arbitrary format pairs. Some office conversions require locally installed WPS or optional Microsoft Office; external applications may connect to the Internet and can be disabled in permissions.

![Actual V2.0 Qt desktop screenshot with no business documents](docs/v2-conversion.png)

## Run

Download the source archive and follow the Python 3.12 instructions below. No standalone EXE/installer is provided: exact Qt/Chromium corresponding-source and bundled-resource obligations have not been cleared for the internal binary. The private verification bundle is not a public download. No feature code has been removed.

Image stamping adds visible artwork; it is not a cryptographic signature. Certificate signing requires an authorized private-key P12/PFX certificate. A self-signed demo certificate does not prove organizational authorization or recipient trust.

Review OCR, numbers, dates, amounts, fonts and layout against originals. Local activity logs can contain unencrypted file/stamp names and can be disabled or cleared. See the [Chinese user guide](使用说明.md).

## Measured limits

Two runs on one Windows computer with synthetic PDFs, measuring process-tree Private Bytes: post-browsing stable usage decreased 33.3%, sampled batch peak decreased 25.6%, and idle usage was essentially unchanged. These are not universal savings or external Office-process measurements. Simulated DPI checks are not tests on multiple physical displays. The old mock-backend GIF is not current measured evidence.

## Source and licenses

Windows x64 / Python 3.12: create a virtual environment, install `requirements.txt`, then run `python app/main.py`. Initial dependency installation needs Internet access. See the [build notes](源码说明.md).

Project code is provided under [AGPL-3.0](LICENSE), with MIT-licensed [SignPDF](https://github.com/philippebaque/SignPDF) ancestry. Third-party components retain their own licenses; see the fixed-version inventory and original notices in [THIRD_PARTY.md](THIRD_PARTY.md). Distribution requires corresponding license notices and available corresponding source. No warranty.
