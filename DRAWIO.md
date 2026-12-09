# Diagram preview

Native file extensions: .drawio and .dio only. Existing Office plugin ID retained.

The original diagram is never converted to a new source file or rewritten. A bounded Python parser normalizes the file to a compact scene; the browser constructs SVG using allowlisted primitives and textContent. No source HTML, image URLs, scripts or SVG injected. Compressed page decoding follows base64 -> raw DEFLATE -> percent decode -> XML. Explicit coordinate and hierarchy limits, DTD rejection and bounded results. Quick preview ignores external resources and does not reproduce every diagrams.net stencil. Exact routing/label placement and complex formatting need the official engine.

References:
- https://www.drawio.com/docs/reference/file-format/
- https://www.drawio.com/docs/reference/diagram-generation/
- https://github.com/jgraph/drawio/wiki/Security
- https://github.com/jgraph/drawio/wiki/Desktop-App
- https://github.com/jgraph/drawio/wiki/Self-Hosting
- https://github.com/jgraph/drawio-mcp

Potential high fidelity mode: locally installed draw.io Desktop CLI PNG export (trusted diagrams only) or a pinned, offline official viewer bundle with tested CSP and no external fetches. Not installed or executed by this release. For advanced BPMN, ERD and vendor icons benchmark against official exports before switching default renderer. No new runtime dependencies.

## RC4: official local editor
The same plugin registers both diagram extensions. The lightweight renderer stays the default quick view, while Open official Draw.io launches the self-hosted editor in a dedicated overlay. No remote origin is allowed by this plugin; no local HTTP service is started automatically.

1. Install Docker (or another trusted self-hosted diagrams.net deployment). Select a reviewed official `jgraph/drawio` image tag/digest, not an unreviewed third-party image.
2. Run it on loopback only: `docker run --rm --name agy-drawio -p 127.0.0.1:8787:8080 jgraph/drawio:<reviewed-tag>` (replace the placeholder; record the digest for reproducibility). Verify http://localhost:8787 opens.
3. Add `AGY_DRAWIO_LOCAL=1` to the MCP server env in Antigravity and restart it. For save-as copies also configure `AGY_OFFICE_WORKSPACE` to one explicit project folder.
4. Click a .drawio/.dio file in Antigravity, choose Open official Draw.io and consent to sending the snapshot to your local engine. Edit shapes/pages/connectors, then Save. A host-selected writable file is revision-checked and verified after writing; without native write permission, a new workspace copy is created. Close discards uncommitted changes. Back up source before editing.

The embed protocol accepts messages only from the exact local origin and active iframe. Source and candidate are bounded, chunked, UTF-8 validated, and checked by SHA-256; the raw XML, not the approximate SVG, is round-tripped. Local engine is a trust boundary: offline mode does not constitute network isolation, and external image references may still load. Use trusted diagrams and restrict network access for confidential files. The host write API is not atomic. The official engine may normalize XML on save; exact byte equality is not promised. No arbitrary workspace overwrite.

### Release acceptance
Verify in actual Antigravity on macOS: local frame CSP, init/load/save roundtrip, multi-page BPMN, swimlanes, ERD, imported stencils, Vietnamese labels/fonts, undo/redo, layer/page operations, external asset behavior, permission denial, stale file rejection, save-as collision, malformed candidate, large files, and offline fallback. Compare with the same official engine/version and fonts; no claim of pixel-perfect rendering on every document. The official engine is external and not bundled. Do not mark stable until these checks pass.

### Lightweight macOS deployment (no Docker)
The official draw.io repository ships prebuilt browser assets in `src/main/webapp`. For local diagram editing the server-side Java integrations are optional. Check out a reviewed release tag or commit of https://github.com/jgraph/drawio, then serve only the official webapp directory on loopback:

    python3 -m http.server 8787 --bind 127.0.0.1 --directory /absolute/path/to/drawio/src/main/webapp

Do not point the server at your home or project directory. Leave the terminal running while using the official editor; stop with Ctrl-C. No Docker, Java, or Node required for static hosting. Verify local engine initialization and save roundtrip in Antigravity before relying on this mode. Cloud integrations and server-dependent exports are not part of this static deployment. See https://github.com/jgraph/drawio/wiki/Getting-Started and https://github.com/jgraph/drawio/wiki/Self-Hosting.

When a native file changes during editing, choose **Save new copy** in the editor overlay if a scoped workspace is configured, then click the official editor's Save button again; the original remains unchanged.
