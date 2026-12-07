# Click-to-preview research and release gate — 2026-12-07

## Verified host contract
Google docs https://antigravity.google/docs/mcp-apps/ and announcement https://antigravity.google/blog/mcp-apps-in-antigravity/ describe file entrypoints in App >=2.34.0, artifact/side-panel file opening, first enabled extension handler wins, opaque URI reads/writes capped at 10 MiB, 1 MiB persisted tool result, 4 concurrent calls, no close teardown notification, default-deny CSP. CLI and IDE do not mount MCP App views. Do not infer a path from an opaque URI or change host binaries. Standard protocol: https://github.com/modelcontextprotocol/ext-apps/tree/main/specification/2026-01-26.

## External project research (reference only)
- https://github.com/el0808/antigravity-office-preview — community project documents a native file entrypoint and locally bundled docx-preview, JSZip, xlsx, OMML. Its listing reports ~877 KiB HTML (not our measurement). https://glama.ai/mcp/servers/el0808/antigravity-office-preview
- https://github.com/1058772968-dotcom/antigravity-office-preview — community listing describes Agent post-generation preview tool and app-only file retrieval (claimed 25 MB). Do not reproduce arbitrary-path access. https://glama.ai/mcp/servers/1058772968-dotcom/antigravity-office-preview
- https://github.com/VolodymyrBaydalka/docxjs — docx-preview renders browser HTML with styles and embedded images, page breaks but imperfect Word pagination. Candidate for optional read-only fidelity mode, separate from mapped editing.
- https://github.com/recon-vcs/docx-renderer — fork focusing on paginated fidelity, nested/merged tables, headers/footers, floating images. Published benchmark is upstream's claim, not our acceptance result. Benchmark against representative Word PDFs before selecting it.
- https://github.com/office-kit/docx — explicitly separates read-only docx-preview wrapper from document editing. Supports the existing separate render/patch architecture.
- https://github.com/mwilliamson/mammoth.js — semantic HTML conversion for AI context, not exact layout. Upstream warns output is unsanitized; https://github.com/advisories/GHSA-89qm-22qm-xf5h describes affected versions before 1.12.2. Do not enable externalFileAccess or inject untrusted HTML.
- Existing ONLYOFFICE and Slide Studio research remains in their own docs.

No third-party renderer has been bundled in RC2. Community claims are not independently tested. The next optional fidelity module must pin versions/lockfile, review licenses/security, bundle offline, preflight ZIP expansion, isolate markup/styles, block external requests, test image/font CSP and compare rendered pages. Keep native mapped editor separate from visual renderer: never infer save targets from arbitrary third-party HTML. Keep lightweight fallback.

## Definition of done
P0: generated-file link opens native viewer on actual Mac, no manual HTML export, single active handler; early/duplicate input, no wrong file, correct read-only state, clear large-file fallback.
P1: continuous Word scrolling with images, headings, tables; keyboard save, revision conflict protection and refresh; source and unrelated Office parts preserved.
P2: optional high-fidelity pagination, headers/footers, complex tables, SVG/EMF/WMF via safe conversion, OMML, Excel and PPTX fidelity improvements. Measured visual benchmark across Vietnamese administrative documents, SRS, images, 50-page files and large workbooks.
P3: durable drafts with explicit retention and secure deletion; full editing via verified engine if required; native host 10 MiB limit remains.
Actual Mac acceptance is required before claiming stable/100%. Mock browser and CI do not prove artifact routing or keyboard interception by host.
