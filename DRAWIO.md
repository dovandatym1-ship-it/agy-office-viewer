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
