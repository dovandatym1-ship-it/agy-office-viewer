# ONLYOFFICE local engine exploration

Status: research and read-only macOS inventory, not an integrated editor.

Goal: reuse the user's existing ONLYOFFICE Desktop Editors rather than shipping a second full Office suite. Keep the lightweight continuous DOCX viewer as fallback; retain optional Slide Studio for generation.

## Candidate modes

1. Desktop app handoff: open an explicitly selected local workspace file in installed ONLYOFFICE; a separate window, not an embedded editor. Antigravity's opaque resource URI cannot be treated as a filesystem path. Never infer the local path from a filename.
2. Desktop SDK reuse (experimental, preferred investigation): identify matching x2t, sdkjs and web-apps assets, build a local bridge with isolated per-document temp storage, convert Office to internal editor format and back. Confirm binary architecture, matching versions, macOS signing/loader dependencies and licensing before use. No copying or redistributing vendor assets by default.
3. ONLYOFFICE Docs local server: official Docs API, document URL and authenticated save callback. Optional heavier backend; Docker on Mac and resource usage need explicit opt-in. Never publish storage endpoints to LAN by default.
4. Document Builder: official headless automation SDK is separately installable on macOS according to current documentation. Free generated files are watermarked per vendor documentation; not a substitute for unrestricted editable PPTX generation.

## Read-only diagnosis

Run from repository root:

    python3 scripts/onlyoffice-doctor.py

Or supply an explicit app bundle with --app. The tool inventories installed paths only; it does not execute or copy vendor binaries and cannot certify an editor.

## Acceptance gates

- Use disposable DOCX/XLSX/PPTX fixtures; confirm native x2t round trips, images, styles, formulas, charts and Vietnamese fonts.
- Establish MCP Apps CSP/iframe restrictions, including local origins and nested frames. The host documents a 10 MiB HTML/file limit, default-deny CSP and opaque file URIs. Do not weaken host security or patch host binaries.
- If embedded editor is supported, use per-session tokens, private loopback service, fixed origin allowlists, explicit user approval before saving, original revision comparison and post-save digest. No raw arbitrary-path HTTP endpoint, no remote document uploads.
- Detect concurrent source changes; current host file write is not atomic compare-and-swap. Preserve recoverable drafts; no silent overwrite.
- Measure process RAM/disk/cold launch and shut down conversion workers when idle. Do not claim that existing Desktop Editors automatically exposes a background server.
- Review AGPL/commercial licensing for any SDK redistribution or derivative work; do not strip vendor branding or restrictions.

## References

- https://github.com/openinterpreter/oo-editors — local SDK + x2t example, AGPL-3.0.
- https://github.com/ONLYOFFICE/DesktopEditors — desktop components.
- https://api.onlyoffice.com/docs/docs-api/get-started/installation/self-hosted — official server integration.
- https://api.onlyoffice.com/docs/document-builder/get-started/installing — SDK installation and licensing.
- https://antigravity.google/docs/mcp-apps/ — host isolation and file APIs.

No ONLYOFFICE code or binaries are bundled in this exploratory update.
