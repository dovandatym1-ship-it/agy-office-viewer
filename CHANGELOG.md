# Changelog

## HTML Studio 1.0.0-rc.3
- Native .drawio/.dio file registration and offline bounded semantic diagram viewer.
- Multipage, compressed XML, basic shapes/connectors, zoom/fit, label selection/search, no remote assets or active HTML.

## HTML Studio 1.0.0-rc.2
- Native artifact-first workflow, initialization buffering, duplicate URI reuse and optional confirmed workspace preview.
- Word keyboard save, focus-based source change checks, staged refresh and dirty-conflict preservation.
- Upstream research and host acceptance matrix.

## HTML Studio 1.0.0-rc.1 (independent plugin)
- Separate identity/MCP server; inherit Office Bridge RC5.
- Editable DOCX HTML projection, asset package and revision-bound strict HTML-to-DOCX text patches.
- Streamed DOCX copy save into opted-in workspace; no overwrite.
- Retain native DOCX save, existing preview engines and optional Slide Studio. XLSX/PPTX full HTML roundtrip not implemented.

## 1.0.0-rc.5
- Opt-in scoped read-only workspace snapshot backend, no symlinks, no raw path writes.
- Raise picker/backend input to 250 MiB/file and 512 MiB/session; retain native host 10 MiB cap.
- Chunked raster transport, automatic viewport loading, Word image order/table cells, zoom and consent-based image message.
- Search exact flow offsets; tests for workspace isolation and large image chunk parity.

## 1.0.0-rc.4
- Continuous DOCX scrolling with bounded progressive batches and search navigation.
- Inline edits for uniform-style paragraphs and simple table cells, staged multi-change save, stale-source checks and explicit discard.
- Retains optional print-layout rendering and Slide Studio.

## 1.0.0-rc.3
- Agent edit-plan action with explicit consent and no automatic writes.
- Experimental host write for unique complete DOCX/PPTX text runs, staged candidate and revision/readback checks.
- Fail closed on unsupported package/text/permissions. No atomic compare-and-swap guarantee.

## 1.0.0-rc.2
- Explicit spreadsheet styles with index/fallback parity and format-code inspection.
- Explicit SQLite connection cleanup and native Word browser smoke coverage.

## 1.0.0-rc.1
- Direct DOCX inline formatting and lazy raster assets; positioned PPTX pictures.
- Bounded Office search, aggregate input budget and stdio line limit.
- Browser smoke in CI and stable release acceptance gate.

## 0.3.0 (candidate)
- Sparse active-sheet SQLite index with bounded input and large-sheet fallback.
- Approximate PPTX slide canvas using explicit OOXML geometry, text and RGB colors.
- Added indexing and geometry regression tests; real-host acceptance pending.

## 0.2.0 (candidate)
- Direct bounded OOXML semantic preview for DOCX and PPTX; text, headings, tables and slide navigation.
- Optional LibreOffice/Poppler page layout; no mandatory external engines for core installation.
- Cache quick preview, last spreadsheet window, PDF metadata and last rasterized page.
- Slice local file uploads rather than reading the entire file into one JS buffer.
- Add direct-preview and cache regression tests. Real host and performance acceptance pending.

## 0.1.0
- MCP Apps plugin with separate native file-viewer entrypoint and Office panel.
- Local document picker, multiple tabs, worksheet inspection, print-layout and PDF page preview, text extraction/search and explicitly approved Ask selection.
- Chunked upload, bounded temp storage and read-only original files.
- Core and renderer integration tests, browser mock smoke test, macOS installer and acceptance checklist.
- Actual Antigravity host validation pending.

## Optional Slide Studio 0.1.0 (experimental)
- Schema-first editable PowerPoint generator, 12 layouts, five themes, native chart/table/notes, local image support and geometry/text preflight.
- Separate Node dependency and CI with package inspection and optional render.

- Extend bounded HTML export/import and new-copy save to existing XLSX numeric/inline cells and PPTX explicit text runs, preserving formulas/masters. Dependent Excel caches are not recalculated.
