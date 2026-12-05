# Release acceptance checklist

## Automated
- Core: stdio handshake, tool/resource manifest, byte chunking, invalid file types and size, malformed ZIP, worksheet and CSV parsing, token lifecycle.
- Optional: generate DOCX/PPTX/XLSX, convert with LibreOffice, rasterize and extract PDF with Poppler; search and PDF upload round-trip.
- `node --check` inline UI script.

## Real Antigravity App (pending)
1. Run `agy plugin validate --strict .`, install, confirm enabled and MCP server healthy.
2. Launch from Plugins, open local DOCX, XLSX, PPTX, PDF. Verify tab close, page navigation, zoom, search and cell selection.
3. Open DOCX/XLSX/PPTX from workspace tree; confirm custom file tab loads actual host bytes. If another enabled plugin claims extension, disable its viewer first.
4. Test host file 10 MiB limit and picker 50 MiB limit; no original file changes; verify temporary directory cleanup.
5. Verify Vietnamese fonts, tables, images, formulas, merged cells, slide layouts, legacy `.doc/.xls/.ppt`, OpenDocument files and malformed/password-protected files.
6. Verify Ask selection from side panel with confirmation, and graceful error in unsupported global/file views. Check host privacy settings.
7. Refresh modified workspace document; restart app, update/uninstall plugin. Verify no stale file claim remains.
8. Test macOS Intel and Apple Silicon, Windows/Linux separately before declaring cross-platform support.

## Not release-certified
Actual app protocol, host file picker permissions, OS-specific executable paths and fidelity versus MS Office require local acceptance. Do not label production-ready before these pass.

## Browser mock (optional)
Install `playwright` in your development environment and Chromium (`playwright install chromium` if not already installed). Run `python tests/browser_smoke.py` to exercise iframe handshake, picker upload, grid, Ask selection, host resource read and tab close against the actual Python server methods. It simulates the bridge, not Antigravity itself.

## v0.2.0 additions
- Install with only Python/agy; verify missing optional renderer commands do not block installation.
- Open DOCX/PPTX with no LibreOffice or Poppler. Verify headings, tables, slide order, text selection and chunk navigation.
- Test malformed relationships, oversized XML and document limits; ensure optional layout remains accessible after quick-preview errors.
- Compare cold/warm open, repeated sheet window and PDF page, memory on eight tabs, and native-host file picker behavior. Record actual timing and RSS on macOS; no speed target is certified yet.

## v0.3.0 additions
- Verify repeated distinct worksheet windows use one index, switching sheets deletes previous index, large-sheet fallback remains correct.
- Compare actual slide geometry with explicit shape coordinates; check omitted objects and fallback layout.
- Measure cold build versus warm range queries; no measured performance claim until benchmarks run.
