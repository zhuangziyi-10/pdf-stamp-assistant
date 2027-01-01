# Public source release

The V2.0 beta release is a **source release**, not a standalone Windows installer.
No binary download is implied. Application features have not been removed.

## Source allowlist

- Application code and assets under `app/`, synthetic-input test source under
  `tests/`, original SignPDF source baseline, pinned requirements, build script.
- README translations, user/build instructions, a public validation summary,
  reviewed empty-workspace screenshot and explicitly selected public docs.
- Project/third-party license text, original attribution and fixed dependency /
  model provenance metadata (no model data or fonts).
- Public source packaging code and the checked manifest in
  `public-source-files.txt`. The manifest includes inherited public source files.

## Never included

Internal HANDOFF/STATUS/MEMORY and local review notes; original measurement CSVs,
process IDs/inventories/settings, raw benchmark inputs/outputs, business PDFs,
real stamps or keys, local delivery/rollback ZIPs, EXEs/DLLs/PYDs, environments,
build caches, fonts and OCR weights. Generic Windows system-font lookup paths in
code are not redistributed font files or personal user paths.

The old mock-backend images/GIF remain identifiable legacy repository material;
the V2.0 README uses only the reviewed real Qt screenshot.

## Reproduce a source archive

After committing reviewed files, from the repository root:

```powershell
python 发布.py --ref HEAD --output public-source.zip
```

The script checks the committed manifest, rejects sensitive/runtime artifacts,
then archives that commit with Git. It never walks parent verification folders.
Do not use the old internal verification ZIP as a GitHub asset.

## Validation scope

Existing V2.0 functional, display and output-quality acceptance is reused; this
publication does not rerun the full suite or claim a fresh Windows-machine test.
The exported public source is checked through its documented `app/main.py`
entry point with isolated settings and five workspaces. No business data or
external WPS/Office automation is used in this publication check.

Performance figures remain the earlier two-run, same-machine synthetic-PDF
process-tree Private Bytes results: post-browsing stable use -33.3%, sampled batch
peak -25.6%, idle essentially unchanged. Simulated DPI and a mock GIF are not
evidence of physical multi-monitor/multi-machine acceptance.
