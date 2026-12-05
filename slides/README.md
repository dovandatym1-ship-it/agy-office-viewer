# AGY Slide Studio — optional editable PPTX compiler

Requires Node.js 20+ only when creating presentations. Viewer remains Python standard-library only. No CDN, browser service, API key or PowerPoint installation. Install separately:

    npm install --prefix slides --ignore-scripts --no-audit --no-fund
    node slides/build.mjs slides/examples/business.json demo.pptx
    python3 slides/verify.py demo.pptx slides/examples/business.json

Optional: install LibreOffice and Poppler; run verification with --render and inspect every PNG in qa-output. This is intentionally separate from the lightweight viewer. Do not render untrusted files with unsandboxed tools.

## Schema v1
Top-level: version (1), title, optional subtitle, theme (executive, editorial, blueprint, minimal, forest), optional font (Arial/Aptos/Calibri/Noto Sans), slides (1–60).
Every slide: type, title, optional subtitle, notes (speaker notes), sources (array of source strings copied into notes). Unknown fields rejected.

| Type | Additional required fields |
|---|---|
| cover / section | none |
| statement | statement, detail |
| bullets | items: 1–5 strings |
| compare | left/right: {label, items: 1–4 strings} |
| metrics | items: 2–3 {value, detail} |
| timeline / process | items: 2–4 {label, detail} |
| chart | chart: {kind: bar/line/doughnut, labels, series: [{name,values}], unit, insight} |
| table | headers, rows (2–5 columns, 1–6 data rows) |
| image | asset (relative PNG/JPEG path beneath spec directory), caption, detail |
| closing | items: 1–3 strings |

Validation is strict and uses conservative text-fit heuristics; actual fonts and chart/table rendering vary. See design.mjs for length limits. Output is 16:9 and native editable objects, not screenshots of entire slides. Sources and notes remain editable. No factual verification, image generation, template import, arbitrary HTML conversion, automated visual scoring or native Office editor included. Existing output is never overwritten. An Agent can regenerate from source JSON after review.

## Design research and provenance
Original implementation; no third-party skill source copied.
- PptxGenJS (MIT): https://github.com/gitbrent/PptxGenJS — native chart/table/text/shapes and notes; dependency pinned to 4.0.1, transitive dependency lock not yet committed.
- PPTAgent: https://github.com/icip-cas/PPTAgent — staged reference analysis, outline, content/design/coherence evaluation.
- Presenton: https://github.com/presenton/presenton — layout catalog, editable outputs and preview-first approach.
- Baoyu Design: https://github.com/JimLiu/baoyu-design — narrative and visual system before slide composition.
- Baoyu slide deck: https://github.com/JimLiu/baoyu-skills — art direction and layout taxonomy; image-first mode differs from native objects.
- agentic-slides: https://github.com/yashmgupta/agentic-slides — schema-driven deterministic generation.
- html-to-pptx: https://github.com/Ajarchua/html-to-pptx — future HTML-to-native mapping inspiration; not integrated.

Future: approved reference-deck/template ingestion, browser canvas authoring, native diagram/flowchart compiler, source-data binding, local asset library, visual regression and overflow repair loop, SVG-to-native conversion, slide ID-based patch plans. These are roadmap, not current functionality.

### Free canvas and reference inspection
A 13th layout `canvas` supports 1–30 custom native text, rect, ellipse and image objects inside x=0.79..12.54, y=2.08..6.65 inches. Specify x,y,w,h for every object. Text: `text,size` (14–48 pt), optional `color,bold,align`; shapes: optional `fill,background`; image: `asset`. Color tokens: bg, ink, muted, accent, soft, paper, dark. Only background rectangles may intentionally contain other elements; other overlaps fail preflight. Background panels draw first. For reference deck analysis run `python3 slides/inspect_reference.py reference.pptx`; it reports explicit geometry, color/font frequencies and text excerpts, not full theme reconstruction. Actual render review remains required.
