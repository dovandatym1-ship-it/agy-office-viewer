# AGY Office HTML Studio 1.0.0-rc.5

Independent Antigravity plugin derived from Office Bridge RC5, with a separate plugin ID and MCP server. Do not enable both file handlers at once until host behavior is verified.

## Workflow
Open DOCX -> continuous HTML view -> edit supported text -> save original DOCX through the permission-checked native host API (10 MiB). If opened by picker/scoped workspace or host write is unavailable, configure AGY_OFFICE_WORKSPACE and use Save changes to create a new DOCX copy (up to 250 MiB). Original is never overwritten in the backend copy workflow. The HTML is a projection, not the source format. Existing Word text patches preserve unrelated package members and XML bytes; unsupported mixed styles, complex tables, fields, protected/signed/macro packages remain read-only. PPTX retains exact-run editing on host files; XLSX has indexed inspection and styles. Both support bounded HTML projection edits and new-copy saves, described below. Full Office editing is not implemented. Slide Studio remains an optional native PPTX creation engine. ONLYOFFICE integration remains an investigation; no embedded engine or new service.

## HTML workspace
Configure MCP server env AGY_OFFICE_WORKSPACE to one explicit absolute project directory, restart. Native file API still 10 MiB. Picker/workspace read 250 MiB/file, 512 MiB/session, supported images 16 MiB/32 MP; bounded ZIP/XML/model limits apply. Open a Word file and choose Export HTML package to write a new ZIP in configured workspace (index.html, mapping.json, assets). Extract it, edit only text in mapped anchors, then paste edited index.html into Review edited HTML (up to 500k characters) and validate; save as DOCX. Larger HTML projections use CLI:

    python3 html_studio.py export source.docx new-html-folder
    # edit new-html-folder/index.html, preserving all markup and noneditable text
    python3 html_studio.py apply source.docx new-html-folder/index.html edited.docx

CLI writes a NEW file only, validates exact source SHA-256 through generated projection, rejects all structural/attribute/nonmapped text edits. It reuses original DOCX package, not a generic HTML converter. HTML image assets are local; PNG/JPEG only. No scripts or external resources. No HTML import of arbitrary designs. Preserve original source for roundtrip. Actual print layout is approximate. Edit the HTML source file with an editor or agent; browser contenteditable changes alone do not persist to disk.

## Install macOS

    bash scripts/install-mac.sh

Requires Python and agy CLI. Disable old Office Viewer file handler if host conflicts. Optional LibreOffice/Poppler for layout and legacy file support, optional Node/PptxGenJS for Slide Studio. See slides/README.md, ONLYOFFICE-INTEGRATION.md and RELEASE-GATE.md.

## Safety and limitations
No unrestricted filesystem write capability, no arbitrary path/URL endpoints. Backend publishes only new basename outputs to explicitly configured root, no symlink traversal or overwrite. Host writes require explicit confirmation, revision check before write and readback; host lacks documented atomic CAS. Browser mock is not real host acceptance. No stable release tag yet. Drafts live in tab and can be lost on host close. Image message support depends on host/model. The plugin is not a full Office editor.

### XLSX/PPTX semantic HTML roundtrip (limited)
The same CLI export/apply accepts .xlsx and .pptx and produces a new file with the same extension. With configured workspace, their viewer toolbar offers HTML roundtrip. XLSX supports existing numeric values (15 significant digits) and simple inline strings, not formulas/shared strings/row insertion. Cached dependent formulas remain stale until recalculation in Office. PPTX supports explicit simple drawing text runs, with local picture export; layouts, charts and masters are preserved in the source package, not editable through this HTML projection. All other fields are read-only. Full direct editing and exact HTML rendering remain unimplemented.

## Click-to-preview (RC2)
Use Antigravity App v2.34.0 or later. Disable competing Office file handlers: Google specifies that the first enabled server claiming an extension wins. Reopen existing file tabs after installing. Clicking a generated .docx/.xlsx/.pptx link should invoke the registered native file entrypoint and render directly, without exporting HTML. A readiness gate buffers early tool-input notifications; repeated identical URIs reuse the open session. Word supports Ctrl/Cmd+S in the iframe. On focus/visibility changes, at most one native source digest check per 15 seconds; clean documents refresh when changed, dirty drafts remain and show conflict. This is focus-based, not a filesystem watcher. Host write remains 10 MiB and non-atomic. Source refresh stages a replacement snapshot before closing the previous one. Optional open_office(relative) is user-confirmed and requires the configured workspace. Real host validation remains mandatory.

## draw.io / diagrams.net (RC3)
Click .drawio or .dio files to open the same native viewer; picker and scoped workspace also work. Read-only offline semantic SVG rendering, multiple pages, zoom/fit, select and find labels, consent-based Ask selection, source refresh. Supports plain mxGraphModel, mxfile with XML or raw-DEFLATE/base64 pages, nested groups, visible layers, basic shapes/swimlanes and explicit connector waypoints. No generic XML handler. No external assets, source HTML, scripts or links executed. Some stencil shapes, exact routing, text wrapping, images, rotations and advanced styles are approximated or omitted. Limits: native host 10 MiB, backend/picker draw.io 32 MiB, 100 pages, 8 MiB decoded compressed page, 3000 cells/page, 650 kB scene response. Not a full diagrams.net renderer/editor; source never rewritten. Official full-fidelity renderer or Desktop CLI remains optional research; see DRAWIO.md.

## Official Draw.io editor (RC4, opt-in)
Set `AGY_DRAWIO_LOCAL=1` in the MCP server environment, run a trusted local self-hosted diagrams.net instance at `http://localhost:8787`, restart MCP, and click **Open official Draw.io**. It uses the official editor via its JSON embed protocol instead of approximating shapes. The offline quick preview remains available without the engine. Native host write requires permission and SHA-256 conflict/readback checks (10 MiB); workspace users can save a new `.drawio` or `.dio` copy without overwriting the original (32 MiB). See [DRAWIO.md](DRAWIO.md) for installation and acceptance gates. Full fidelity depends on engine version, fonts, external resources and host iframe support; actual Antigravity and engine integration must be tested before stable release.

## RC5 — Studio interface
Compact desktop shell, format-aware tabs, contextual action hierarchy, responsive toolbar, document canvas and a dedicated light/dark button (including the local editor overlay). Defaults to system preference; explicit preference persists when host localStorage is available, otherwise stays in the active session. Document pages and diagram paper retain source colors; the official editor iframe has its own theme controls. No new runtime dependency. Browser tests cover theme toggling, persistence, narrow header and paper color preservation.
