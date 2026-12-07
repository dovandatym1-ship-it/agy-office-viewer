# AGY Office Viewer · 1.0.0-rc.5

Independent, read-only document viewer for Google Antigravity App 2.34+. It uses the documented MCP Apps `file`, `aux_pane`, and `global` entrypoints, not a BYOM modification. No HTTP listener, no remote rendering, no API keys, and no arbitrary file-path reads. Core runtime is Python standard library only. LibreOffice and Poppler are optional page-layout engines. The UI is self-contained HTML.

## macOS installation

Prerequisites: Antigravity App 2.34+, its `agy` CLI, Python 3.10+, Homebrew (for the commands below). Optional: install the local renderers for PDF and faithful page-layout mode:

```sh
brew install python poppler
brew install --cask libreoffice
```

Unzip the source and enter its directory, then:

```sh
bash scripts/install-mac.sh
```

Or manually:

```sh
python3 -m unittest discover -s tests -v
agy plugin validate --strict .
agy plugin install .
agy plugin list
```

If an updated build is not visible, restart the MCP server in Customizations > Installed > Office Viewer > MCP. Verify plugin enabled. Open Office Viewer in the Plugins menu or invoke `/office-viewer` in chat (the skill instructs the agent to call `open_office`). Try opening an Office file directly in the workspace. The first enabled file viewer claiming an extension wins. PDFs retain Antigravity's built-in viewer; use Office Viewer's Open files to view PDFs in this plugin. For hosts older than 2.34, UI rendering is not supported. Do not patch host binaries as a workaround.

## Supported functions

| Type | Preview |
|---|---|
| DOCX | Direct quick preview of headings, paragraphs and tables; optional page layout via LibreOffice + Poppler |
| DOC, ODT | Optional page layout via LibreOffice + Poppler |
| XLSX | Read-only worksheet grid, tabs, cell address navigation, cached values and formula inspection, in-window merged cells, filter visible rows; optional print-layout preview |
| CSV | UTF-8 grid, delimiter detection, navigation and visible-row filter |
| PPTX | Direct slide-order text/table preview; optional page layout |
| PPT, ODP | Optional page layout via LibreOffice + Poppler |
| XLS, ODS | Print-layout preview (not an interactive grid) |
| PDF | Page image and text, zoom, search in batches of 50 pages |
| TXT, MD | Plain text (not rendered Markdown) |

Multiple tabs (up to eight), manual refresh for host files, zoom, page navigation, text selection and Ctrl/Cmd-click cell selection. Ask selection is an explicit action with confirmation; global/file view hosts may not support sending messages, so use the conversation side pane if needed. Native host file reads have a 10 MiB cap; picker uploads up to 50 MiB if the host permits file selection and tool payloads. No editing, comments, OCR, full workbook recalculation, semantic diff, background indexing, or automatic refresh in this version. Spreadsheet grid does not reproduce number formatting, charts, conditional formatting, or all merged-cell clipping cases. Office page fidelity depends on fonts and LibreOffice; it is not guaranteed identical to Microsoft Office. Large documents or dense cell ranges may be rejected by limits. Encrypted and malformed documents are unsupported.

## Security / privacy

Only explicit host-selected or picker-selected bytes are read. Temporary files are stored in an OS-created private directory, cleaned on normal process exit or closing a tab; idle document handles expire after an hour on the next operation. Hard crashes can leave temporary directories. Original files are never written. Archive expansion and chunk sizes are bounded, XML DTD/entity declarations are rejected for worksheet parsing, and UI uses textContent instead of inserting document HTML. No server-side network calls. Office conversion is explicit (trusted files only), uses a dedicated LibreOffice profile with maximum macro security, and a subprocess timeout. **LibreOffice and Poppler are external parsers, not sandboxed by this plugin**; their behavior (including external links, vulnerabilities, or network access) depends on local configuration. For confidential/untrusted files, use OS sandbox/network restrictions and keep the renderers patched. Selecting Ask selection deliberately sends text to your chosen AI host; the host's data policy applies.

## Tests

```sh
python3 -m unittest discover -s tests -v
# Optional real document fixtures:
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Core tests use standard library only; optional renderer integration tests require LibreOffice, Poppler and fixture builders. See `TESTING.md` for the Antigravity acceptance checklist. The real Antigravity host has not been tested in this build environment. Browser host simulation is not a substitute for integration in the app.

## References

- [Antigravity MCP Apps](https://antigravity.google/docs/mcp-apps/)
- [Build plugins](https://antigravity.google/docs/build-plugins/)
- [MCP Apps specification](https://github.com/modelcontextprotocol/ext-apps)
- [LibreOffice](https://www.libreoffice.org/) and [Poppler](https://poppler.freedesktop.org/)

This project is independent, not endorsed by Google or Microsoft. AGY-BYOM is an architectural reference only; no BYOM source code is bundled.

## v0.3.0 quick preview

DOCX and PPTX read OOXML directly; no conversion, network, JS libraries or external executable for quick mode. This is semantic preview, not pixel-accurate rendering: images, charts, headers/footers, advanced styling and animations are not reproduced. Individual text/cell values are clipped to bounded lengths. Large XML, complex tables or excessive text can require optional page layout. PPTX uses presentation relationships for slide order. Quick previews and the last requested sheet range/page are cached per open document; picker uploads use bounded slices. PDF viewer in this plugin still requires Poppler; the host's native PDF viewer is unaffected. Legacy Office/OpenDocument page layout still needs both engines. Caches are released on close/expiry. No runtime benchmark or real Antigravity acceptance claimed for this release candidate.

## Indexed spreadsheets and approximate slides

XLSX builds one disposable SQLite index per open workbook (active sheet only). New cell ranges query the index rather than reparse the XML. Index creation is bounded to 250,000 cells and 24 MiB UTF-8 content; larger sheets fall back to the original bounded window parser. Cold indexing can be slower than a single window; the gain targets repeated navigation. Indexes are deleted when switching sheets or closing documents. PowerPoint additionally previews explicit shape transforms, basic fills and text on a proportional slide canvas. Master/inherited geometry, groups, pictures, charts, rotation, gradients and advanced styling are not rendered; use optional page layout for fidelity. No benchmark or real-host certification yet.

## 1.0.0-rc.1 rich preview

DOCX supports explicit inline bold, italic, underline, strike, RGB color and point sizes. DOCX/PPTX support package-local PNG/JPEG images on demand (384 KiB file limit, 12 megapixels); external relationships, SVG/OLE and larger images are omitted. PPTX picture positions are approximate; crop, rotation and masters remain unsupported. Word images appear after their paragraph, not at exact run anchors. Office search returns bounded results (40 per batch; eight slides per batch). Session input budget is 200 MiB, eight tabs. PDF still uses optional Poppler; legacy formats and fidelity mode use optional LibreOffice. Stable release requires real-host validation; see RELEASE-GATE.md.

RC2 adds explicit XLSX font/fill/alignment styles and format-code inspection (raw cached numbers are not recalculated or reformatted). Indexed and fallback readers preserve the same style IDs. Browser smoke now exercises native Word formatting, image loading and search.

## Experimental editing (RC3)

Agent edit plan sends the selected excerpt, filename, location, request and revision to the conversation after consent, requesting a plan only. No automatic agent file writes. Direct Replace text is available only for host-selected DOCX/PPTX files with advertised host write permission and Web Crypto. It replaces one unique complete text run, preserves untouched XML bytes and package member content, stages a candidate, confirms with the user, re-reads source revision, writes through the host's opaque resource URI and re-reads to verify. No raw filesystem path is exposed. The host API provides no atomic compare-and-swap; a concurrent change between check and write can still be overwritten. Back up before use. No editing of local picker copies, signed/macro packages, formulas, tables as structures, multiple runs, layout or large files; complex edits require agent workflow. Actual host write has not been tested. See EDITING-ROADMAP.md.

RC3 also includes a secure-context simulated host test for successful direct edit, stale source rejection and agent-plan consent. This test is not certification on Antigravity.

## Optional Slide Studio
Generate editable PPTX with 13 structured layouts, five themes, native charts/tables and source notes. Install Node dependencies only for generation. See [slides/README.md](slides/README.md) and the `slide-studio` agent skill. This module is experimental pending its own CI.

## Continuous Word editor (RC4)
DOCX flows vertically in a scroll container with automatic 24-block batch loading. Find jumps to the matching block window. With local host write permission, use Edit document, type in eligible uniform-style paragraphs and simple single-paragraph table cells, then Save changes (up to 100 changes). Drafts remain in the open viewer until saved/discarded; closing the host tab can lose drafts. Word source paragraph IDs are scoped to the opened SHA-256 revision. Mixed style runs, protected packages, fields and complex structure are read-only. The engine preserves unrelated ZIP members and XML bytes, but does not provide exact pagination or a full Word editor. Back up before editing; host has no atomic CAS. Viewer still supports optional print layout. Slide Studio remains optional.

## RC5 — larger files and embedded images

Native Antigravity file reads/writes remain capped at 10 MiB. Explicit picker or configured read-only workspace snapshot: up to 250 MiB per file, 512 MiB total input per server session, eight tabs; ZIP expanded total 512 MiB and 32 MiB per member. XML and preview model limits still apply; not a guarantee every large Office file renders. App-only image requests transfer 192 KiB chunks; supported PNG/JPEG up to 16 MiB, 32 megapixels, max dimension 12000. DOCX flow shows supported images in run order and table cells, includes alt text and approximate display width; not exact page/anchor positioning. Auto-load near viewport, release offscreen DOM image, zoom dialog and explicit Ask AI about image via bounded JPEG attachment (host capability required). External links, unsupported image types, header/footer images, advanced drawing/layout remain limited. No OCR or automatic AI uploads.

### Opt-in workspace backend
Set `AGY_OFFICE_WORKSPACE` to one explicit absolute project directory in the MCP server environment (for example configure the server `env` in its MCP config and restart). No default root, no arbitrary absolute path, no symlink traversal, POSIX only. Open workspace file accepts an explicit relative path and reads a private snapshot; no raw filesystem writes. Native host editing still uses the original permission-checked 10 MiB API. For large-file editing use the external desktop editor; embedded ONLYOFFICE remains unverified. Root configuration is a trust boundary; do not configure your entire home directory. CLI clients may expose app-only tools; the configured root restricts access even then. All CI and real-host acceptance must be checked separately.

Large uploads use 384 KiB requests (image downloads retain 192 KiB). Automatic image jobs run separately from the UI action queue, one raster download at a time, and stop when the document/viewport changes. The tests include a valid >384 KiB PNG and a 12 MiB workspace snapshot; actual 250 MiB end-to-end performance is not certified.
