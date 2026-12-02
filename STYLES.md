# Style

This project's code should be simple, clean, and concise. Ruff enforces the mechanical rules (line length 120, double
quotes); `make lint` runs it with the other pre-commit checks. This file covers the judgement calls.

## Python

- Prefer plain, idiomatic Python over clever Python.
- Type-hint every function signature (`str | None`, `list[int]`). Tests and fixtures are exempt.
- Keep functions small and focused; use guard clauses and early returns.
- Give every module and public function or class a short docstring saying what it's for. Tests are exempt.
- Add other comments only to explain *why*, never *what*.
- Use `pathlib` for paths and f-strings for formatting.
- Keep dependencies to a minimum; manage them with `uv`.

Prefer:

```python
def preview_path(pdf: Path, preview: Path | None = None) -> Path:
    """Where to save the preview image."""
    if preview:
        return preview

    return pdf.parent / "preview.png"
```

over clever or deeply nested alternatives.

## HTML and CSS

The CV's HTML and CSS live in one Jinja template, `src/my_cv/template.html.j2`. Edit that: the `.html` file beside a
CV is generated, and each build replaces it.

- Use semantic elements (`main`, `aside`, `section`, lists); the Markdown output depends on the structure.
- The Markdown converter in `src/my_cv/pdf.py` also relies on some class names, so change the two together.
- Keep the document order the same as the reading order.
- Leave Jinja's autoescaping on, so text from the YAML always appears literally.
- Define colours as CSS variables in `:root`.
- Use `mm` for page layout and `pt` for type.
- Use no external fonts, scripts or images.
- When content doesn't fit, adjust spacing or content before type size.

## CV writing

- Use plain, specific language: what was built or done, and the result when it's known.
- Don't add claims or numbers that the person can't back up.
- In experience entries, use past tense for past roles and one tense throughout the current role.
- Write dates as `Jan 2025 – Present`, with a spaced en dash.
- Spell product and company names the way their owners do.

## Makefile

- Give every command a `## name: emoji description` line; `make help` is built from these.
- Group commands under emoji section headers.
- Keep recipes short. If one needs logic, move it into Python.

## Tests

The testing rules are in `AGENTS.md`.

- Use pytest; test behaviour, not implementation.
- Check the generated files (PDF and Markdown), not only the source.
- Keep tests small and setup minimal; share expensive builds through fixtures.
- Avoid mocks unless there's no simpler option.
- Name test files `test_*.py`.
