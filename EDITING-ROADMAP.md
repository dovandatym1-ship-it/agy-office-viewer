# Agent-assisted Office editing

Official reference: https://antigravity.google/docs/mcp-apps/ (Custom file viewers and editors).

## Two modes
1. Manual exact-run replacement: experimental RC3. Host write capability, source digest, staged patch, explicit review, re-read before write, re-read afterward. No CAS; backups and exclusive editing recommended.
2. Agent edit plan: select an excerpt/cell range/slide, describe a change, send context after consent. Agent proposes target path, anchors, expected old values, operations and verification. User approves separately. Agent must not infer a filesystem path from an opaque URI or a filename.

## Next stages
- Versioned document patch plan: source SHA-256, operation IDs, exact targets and old values, explicit review, unsupported-operation rejection.
- DOCX: paragraph/run edits, table cells, tracked changes, preserve styles and relationships.
- XLSX: sheet ID + cell coordinates, explicit value/formula operations; preserve validation, style and macros; recalculate with a trusted engine where needed.
- PPTX: slide ID + shape ID, text and geometry operations; preserve slide masters and relations.
- Preview side-by-side semantic diff; undo through a verified original backup or version history.
- Batch changes across documents only after per-file review; no automatic remote or picker-file writes.
- Prefer audited libraries and round-trip fidelity tests over broad regex replacement. Do not claim that full Word/Excel/PowerPoint editing is implemented.
