# Third-party attribution and source-distribution boundary

This release distributes the application source, its existing MIT SignPDF source
baseline, text license notices, tests that generate synthetic inputs, and a reviewed
empty-workspace screenshot. It does **not** redistribute Python/Qt/Chromium/MuPDF
runtime binaries, OCR weights, system fonts, business documents, test certificates,
or local verification outputs. Installing dependencies fetches their original
distributions separately; their licenses remain applicable.

## Application and incorporated material

- Application additions: GNU AGPL-3.0, [LICENSE](LICENSE). Corresponding application
  source and build instructions are present in this repository and source release.
- [SignPDF](https://github.com/philippebaque/SignPDF), baseline
  `7f68576e8c2c7123477dd378f5c7cb62875fd2be`, copyright 2026 philippebaque, MIT.
  Original baseline source remains under `SignPDF/`; notice is preserved in
  [app/SignPDF-LICENSE.txt](app/SignPDF-LICENSE.txt). `app/signpdf.js` adapts the
  image-cutout/coordinate helpers by removing TypeScript/module wrappers; this
  application replaces the host and coordinate handling with Qt/PyMuPDF.
- Lucide 0.468.0 SVG subset in `app/theme.js` and `app/index.html`: ISC, with
  Feather/MIT ancestry. SVG wrapper sizes, classes and accessibility attributes
  were adapted. Original notices: [Lucide](licenses/Lucide-LICENSE.txt),
  [Feather](licenses/third_party/Feather-MIT.txt), [asset provenance](docs/图标来源.csv).
- The Fluent-inspired styling is application CSS, not a copy of Microsoft's
  component implementation. Microsoft fonts are not shipped. UI font selection
  uses the recipient's system fonts.

## Fixed dependencies

[dependencies.csv](docs/dependencies.csv) records all 58 exact versions in
`requirements.txt`, original PyPI version pages, available source-archive URLs
and their publisher-provided SHA-256, plus original license snapshot paths.
Metadata labels are an index, not a replacement for the actual licenses in
[licenses/third_party](licenses/third_party). A missing sdist URL is not a claim
that a binary's complete corresponding source has been supplied.

Important cases:

- easyofd **20260427**: the original fixed PyPI wheel contains an Apache-2.0
  `licenses/LICENSE`, despite a missing metadata license label. The copied license
  was byte-compared with the installed original; artifact URL and hashes are in
  [VERIFIED_ARTIFACT.json](licenses/third_party/easyofd/VERIFIED_ARTIFACT.json).
  No EasyOFD runtime or third-party font is vendored here. The OFD adapter uses its
  public Python API and runtime patches; unsupported JBIG2 is explicitly rejected.
- RapidOCR **1.4.4** code: Apache-2.0. Upstream OCR weights belong to Baidu and/or
  the respective PaddleOCR rights holders, not this application. The publisher's
  [model notice](https://github.com/RapidAI/RapidOCR/blob/main/python/MODEL_LICENSES.md)
  explicitly covers legacy v2 classifiers and PP-OCRv4 under Apache-2.0.
  [Snapshot](licenses/third_party/RapidOCR-MODEL_LICENSES.md),
  [RapidOCR license](licenses/third_party/RapidOCR-Apache-2.0.txt),
  [PaddleOCR license](licenses/third_party/PaddleOCR-Apache-2.0.txt), and
  [three model hashes](docs/ocr-models.json) are included. Hashes were checked
  against the original fixed wheel; **no weights are distributed in this source**.
- PyMuPDF **1.28.2** is offered under AGPL/commercial alternatives. This project
  uses the AGPL-compatible path; publishing this application does not grant a
  commercial license to PyMuPDF/MuPDF.
- PySide6 / Shiboken **6.10.2** and Qt have their own LGPL/GPL/commercial terms.
  This source release does not redistribute the libraries. See
  [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html),
  [Qt WebEngine/Chromium licensing](https://doc.qt.io/qtforpython-6/overviews/qtwebengine-licensing.html),
  and the [pyside source repository](https://code.qt.io/cgit/pyside/pyside-setup.git/).
  Commercial license-reference files from the installed wheels are not copied
  or presented as an open-source grant.

## Why no bundled Windows binary is published

The internal verification bundle is **not a public distribution**. It contains
private verification records and has not completed the exact Qt/Chromium build
source, complete third-party notices, and bundled native-resource/font audit.
Generic LGPL/GPL text or a link to an unrelated source revision is insufficient
evidence for that bundle. It is neither uploaded nor stripped of features to make
it appear cleared. A future binary release requires an exact artifact inventory,
applicable notices, replaceability/relinking compliance where required, and the
corresponding source/access obligations for every redistributed component.

No proprietary fonts, P12/PFX keys or model weights are included here. These
notices are factual attribution records, not a legal warranty or a license to
third-party content beyond the original rights holders' terms.
