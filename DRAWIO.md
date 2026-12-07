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
