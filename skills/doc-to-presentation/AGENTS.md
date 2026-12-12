# AGENTS.md — doc-to-presentation skill

## Skill conventions

- `SKILL.md` is the canonical definition; all workflow rules live there.
- `references/` — example HTML/JS templates for agents to adapt, not executable.
- `scripts/` — reusable Python utilities (e.g. image dimension calculator).
- `assets/` — static files (currently empty, reserved for future use).

## Critical pptxgenjs gotchas (JS)

- **Color values must NOT include `#` prefix** — `"7A1A1A"` not `"#7A1A1A"`. A `#` will silently corrupt the output file.
- **PptxGenJS mutates the options object in place.** Every `addText`/`addShape` call must receive a freshly-constructed object. Use factory functions like `const makeShadow = () => ({…})` to avoid shared-mutation bugs.
- **Chinese curly quotes (`\u201C` `\u201D`) inside JS string delimiters** must use single-quote strings or Unicode escapes, otherwise the parser breaks.

## Image sizing (prevent distortion)

- Always use `sizing: { type: "contain", w, h }` — never `cover` (may distort in some renderers).
- Use `scripts\calc_image_dims.py` to compute correct display dimensions from any image URL:
  ```
  python scripts\calc_image_dims.py "<image-url>" --area-width 4.8 --area-height 5.625
  ```

## Pexels API

- Set your Pexels API key via the `PEXELS_API_KEY` environment variable (SKILL.md shows `YOUR_PEXELS_API_KEY` as a placeholder, not a real key). If 429 rate-limited, wait or use local images.
- Always include photographer credit (`Photo by X on Pexels`) in slides and HTML preview.

## Output validation

- Verify PPTX with `python-pptx` — check slide count, text elements, and image aspect ratios (should match original, typically 1.68:1 for Pexels landscape).
