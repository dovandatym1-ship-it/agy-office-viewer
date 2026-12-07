# Stable v1.0 release gate

Scope: read-only Office viewer extension, not Office editor.

- [ ] Core and optional real document conversion CI pass.
- [ ] Chromium mock bridge passes.
- [ ] Benchmark indexed/legacy cell-window parity.
- [ ] Real Antigravity macOS: strict validation, install, native file tab, side pane, global panel, Ask Selection, restart and uninstall.
- [ ] Real Vietnamese DOCX, multi-sheet XLSX, PPTX with pictures, PDF and legacy formats; measure cold/warm opens and memory, eight tabs and cleanup.
- [ ] Confirm host sandbox allows data images and file selection.
- [ ] Review optional external engines: not sandboxed by plugin; trusted files only.
- [ ] Publish stable tag/release only after acceptance.

Advanced Office fidelity, PDF without Poppler, editing and background refresh are not certified features.

## Editing gate (experimental)
- [ ] Real host permission detection and successful write/readback on disposable DOCX/PPTX.
- [ ] Concurrent change, cancellation, denied write, unsupported format and failed readback tests.
- [ ] Open edited package in MS Office/LibreOffice and compare unrelated parts; make backup before use.
- [ ] Confirm agent planning request never writes until separate approval.

CI includes a mock host editing smoke test; real host write and crash/concurrency behavior remain separate acceptance gates.

RC4: real host scroll, native inline edit, duplicate paragraph targeting, mixed-style read-only, table cells, save conflict, tab closure/draft handling and protected packages must be accepted before stable release.

RC5: real host large picker and configured workspace snapshot, image CSP and image attachment support, viewport memory, 250 MiB file limits, invalid ZIP and symlink rejection, image-heavy DOCX review. Large workspace snapshots remain read-only. ONLYOFFICE integration still pending.

HTML Studio independent candidate: verify plugin registration/conflict with old handler; actual HTML export and import roundtrip with images, protected docs, revision conflicts, Save copy in configured workspace, native original save, and large file performance. XLSX/PPTX full roundtrip and embedded ONLYOFFICE are outside this release candidate.

HTML roundtrip real-file fixtures and mock host HTML review/save are CI gates. XLSX/PPTX mapped text/value copy save implemented; full layout/structure editing and recalculation remain out of scope. Real host not certified.

RC2: click actual generated DOCX/XLSX/PPTX links from agent chat, artifacts and workspace on Antigravity App >=2.34.0, with exactly one handler per extension. Confirm early tool-input, duplicate clicks, Ctrl/Cmd+S, focus checks and stale drafts; do not count mock bridge tests as actual host results.

RC3 draw.io: actual Antigravity click from agent-generated link, compressed/uncompressed diagrams, multiple pages, swimlanes, hidden layers, malformed input, large pages, zoom/search and source changes. Quick preview is approximate; no exact BPMN/AWS stencil fidelity claim.
