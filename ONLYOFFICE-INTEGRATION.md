# ONLYOFFICE integration: second-pass architecture decision (2026-12-07)

Status: research verified against upstream source and official APIs; local component inventory improved. No embedded editor, background converter or service has been enabled.

## Decision

Use a capability-based adapter, not a second mandatory Office stack.
- Default: current lightweight continuous viewer and Slide Studio generation.
- First deliverable for full editing: official Desktop Editors integration / explicit local-file handoff, with optional companion plugin using official Office JavaScript API. Native editor window is separate, not embedded. This reuses the installed app and requires no duplicate engine. An opaque host resource URI is not a filesystem path. Require an explicitly resolved, user-approved local path; alternatively edit an isolated copy with explicit import and revision validation. Do not claim current repo implements this.
- Preferred experimental embedded engine: reuse native x2t in place and matching installed compiled SDK/web-apps/font/theme assets IF verified. Start only for a document session; keep one engine service, idle stop, isolated document sessions. If installed assets are incompatible, do not patch the signed app or silently install a second suite.
- Browser WASM is optional, not the default: onlyoffice-local documents about 700 MB of vendor assets, with x2t.wasm about 62 MB uncompressed. It removes native conversion process requirements, not disk/RAM costs. A full self-hosted Docs server is an explicitly opted-in alternative, not a dependency.

## Evidence from oo-editors

Upstream openinterpreter/oo-editors README describes native x2t -> Editor.bin -> browser SDK -> x2t -> Office file. Inspecting server.js, package.json and release.yml shows compiled sdkjs assets, separate macOS arm64/x64 packages, required FONT_DATA_DIR/AllFonts.js and slide themes. It is not an unmodified bridge to arbitrary installed Desktop Editors. Its absolute-file-path endpoint pattern is not suitable for Antigravity's opaque resource URIs; do not reuse it. Do not copy vendor code/binaries. Review AGPL obligations and vendor branding if redistributing any derivative.

## Host boundary and document lifecycle

Antigravity MCP Apps document 10 MiB HTML/file read/write limit, four concurrent tool calls per view, default-deny CSP, no persistent browser storage and no teardown notification on close. The MCP Apps standard describes frameDomains/resourceDomains/connectDomains; this does not prove Antigravity accepts loopback nested editors. Verify real host first. Do not weaken CSP, patch binaries, or use a wildcard origin.

1. Host provides opaque file URI and original bytes; compute source digest.
2. Session adapter stages bounded input in private temporary storage. No arbitrary file path HTTP endpoint.
3. If native SDK is viable, use an authenticated per-session loopback bridge with fixed origin and validated message source, no LAN listener, and no document egress. Use official editor APIs for selection and structured operations; no arbitrary eval/agent macros. Keep font table and theme IDs consistent with converter.
4. Persist recoverable drafts eagerly to plugin-private storage, with user-visible dirty state and explicit retention/deletion policy; iframe state alone is insufficient. Do not depend on teardown.
5. Stage edited bytes and validate package/format. Review, check original digest immediately before permitted host save, read back and verify. Host has no documented atomic compare-and-swap: concurrent writes can still race. Keep backup and fail closed on uncertain outcome.
6. For larger files or denied host write, use explicit desktop workflow with a known local path, not an invented URI bypass.
7. AI and manual editing must not race. Use revision-scoped structured operations, explicit review and a single writer; original file never becomes a background agent scratchpad.

## Local acceptance order

A. Inventory only:
    python3 scripts/onlyoffice-doctor.py
    python3 scripts/onlyoffice-doctor.py --app /Applications/ONLYOFFICE.app

The script reports bundle version/build, known resource markers, compiled editor SDK candidates, and Mach-O converter architecture (including universal binaries); no vendor executable is run. Presence is not compatibility. Default macOS converter location observed in upstream issue reports: Contents/Resources/converter/x2t.

B. On a disposable fixture, verify native converter can run in-place and round-trip DOCX/XLSX/PPTX with matching SDK/fonts. Record conversion exit status, time, RSS, size, text/styles/formula/chart fidelity. Never use business files for first test. No runtime test run on user's Mac yet.

C. Run a minimal nested iframe/loopback CSP capability test on the real Antigravity App, without document contents or write permission. If this fails, stop embedded integration and prefer the official desktop companion route.

D. Only after B and C pass, build the optional embedded editor adapter and tests for keyboard, scrolling, permissions, draft recovery, file sizes, save cancellation, revision conflict, concurrent Agent edits, package validation and idle shutdown. Benchmark cold/warm latency and peak RSS on actual Mac before choosing the default. The existing inline Word editor is not a full Office engine.

## References verified in this audit

- https://github.com/openinterpreter/oo-editors (README, server.js, package.json, release workflow)
- https://github.com/zuoanCo/onlyoffice-local (offline vendor assets and WASM sizes)
- https://github.com/ONLYOFFICE/DesktopEditors (component architecture)
- https://api.onlyoffice.com/docs/desktop-editors/usage-api/adding-plugins (official plugin installation; do not modify signed bundle)
- https://api.onlyoffice.com/docs/plugins/interacting-with-editors/overview (editor API)
- https://api.onlyoffice.com/docs/desktop-editors/usage-api/connecting-mcp-servers (ONLYOFFICE can consume MCP tools; does not by itself expose an editor-control MCP server)
- https://antigravity.google/docs/mcp-apps/ (host capabilities and limits)
- https://apps.extensions.modelcontextprotocol.io/api/interfaces/app.McpUiResourceCsp.html (standard CSP fields)

The installed Desktop app is not a Document Server. Official Docs Automation API is a Developer-edition capability, not a free Desktop embedding API. This plan does not rely on it.
