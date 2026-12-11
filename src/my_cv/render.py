"""Turn a CV into HTML, and a CV file into HTML, PDF and Markdown beside it."""

import base64
import shutil
import tempfile
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from my_cv.pdf import print_page, write_markdown
from my_cv.schema import CV, CVError, load

ACCENT = "#0A7D4F"

# Theme name to template; the first is the default.
THEMES = {
    "base": "themes/base.html.j2",
    "terminal": "themes/terminal.html.j2",
    "poster": "themes/poster.html.j2",
    "bento": "themes/bento.html.j2",
    "neo-brutalist": "themes/neo-brutalist.html.j2",
}

FONTS = Path(__file__).parent / "fonts"
# The characters each bundled subset covers, as Google Fonts splits them. Anything else uses a system font.
_SUBSETS = {
    "latin": "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, "
    "U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD",
    "latin-ext": "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, "
    "U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF",
}
_WEIGHTS = {"Inter": "400 700", "Space Grotesk": "500 700", "JetBrains Mono": "400 700"}

_environment = Environment(
    loader=FileSystemLoader(Path(__file__).parent),
    autoescape=True,
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)


def initials(name: str) -> str:
    """The first letter or digit of the first and last words that have one, in upper case."""
    firsts = [next((c for c in word if c.isalpha() or c.isdigit()), "") for word in name.split()]
    firsts = [c for c in firsts if c]
    if not firsts:
        return ""
    return (firsts[0] + "".join(firsts[1:][-1:])).upper()


def favicon(name: str) -> str:
    """A data URL for a green rounded square with the name's initials in white."""
    letters = initials(name)
    label = (
        '<text x="32" y="42" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" '
        f'font-size="28" font-weight="700" fill="#fff">{escape(letters)}</text>'
        if letters
        else ""
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<rect width="64" height="64" rx="12" fill="{ACCENT}"/>{label}</svg>'
    )
    return "data:image/svg+xml," + quote(svg, safe="")


def font_css(*families: str) -> str:
    """`@font-face` rules carrying the bundled fonts inside the page, so it needs no network."""
    rules = []
    for family in families:
        for subset, characters in _SUBSETS.items():
            data = base64.b64encode((FONTS / f"{family.replace(' ', '')}-{subset}.woff2").read_bytes()).decode()
            rules.append(
                f"@font-face {{ font-family: '{family}'; font-weight: {_WEIGHTS[family]}; "
                f"src: url(data:font/woff2;base64,{data}) format('woff2'); unicode-range: {characters}; }}"
            )
    return "\n".join(rules)


def render(cv: CV, template: str = THEMES["base"]) -> str:
    """The CV as a complete HTML page."""
    # `font_css` is called by each template, for the families it uses.
    return _environment.get_template(template).render(cv=cv, favicon=favicon(cv.name), font_css=font_css)


def _swap_in(moves: list[tuple[Path, Path]], backup: Path) -> None:
    """Move each new file onto its target, all or nothing: on failure, put the earlier files back."""
    saved, placed = [], []
    try:
        for number, (_, target) in enumerate(moves):
            if target.exists():
                kept = backup / str(number)
                shutil.move(target, kept)
                saved.append((kept, target))
        for made, target in moves:
            shutil.move(made, target)
            placed.append(target)
    except OSError:
        for target in placed:
            target.unlink(missing_ok=True)
        for kept, target in saved:
            shutil.move(kept, target)
        raise


def _tag(theme: str) -> str:
    """What a theme adds to a file name: nothing for the default, else `.<theme>`."""
    return "" if theme == "base" else f".{theme}"


def output_paths(source: Path, ats: bool = False, themes: tuple[str, ...] = ("base",)) -> list[Path]:
    """The files that building `source` writes: each theme's HTML and PDF, one Markdown file, and the ATS copy."""
    suffixes = [f"{_tag(theme)}{kind}" for theme in themes for kind in (".html", ".pdf")]
    suffixes += [".md"] + ([".ats.pdf"] if ats else [])
    return [source.with_suffix(suffix) for suffix in suffixes]


def same_file_key(path: Path) -> str:
    """Equal for two paths to one file, including spellings that differ only in a way macOS ignores."""
    return unicodedata.normalize("NFC", str(path.resolve())).casefold()


def _check_preview(preview: Path, source: Path, outputs: list[Path]) -> None:
    """Refuse a preview that isn't a .png, or that would put the picture over the CV file or an output."""
    # Only .png, so the picture can't replace another CV or document.
    if preview.suffix.lower() != ".png":
        raise CVError(f"The preview must be a .png file, not {preview}. Choose another name.")
    key = same_file_key(preview)
    refused = f"The preview cannot be saved to {preview}"
    if key == same_file_key(source):
        raise CVError(f"{refused}: that is the CV file itself. Choose another path.")
    for output in outputs:
        if key == same_file_key(output):
            raise CVError(f"{refused}: this build writes {output.name} there. Choose another path.")


def build(source: Path, preview: Path | None = None, ats: bool = False, themes: tuple[str, ...] = ("base",)) -> Path:
    """Write HTML, PDF and Markdown beside `source`; return the first theme's PDF path.

    `preview` also saves a picture of the first theme's page, and `ats` a one-column PDF for applicant tracking systems.

    Earlier outputs stay as they were unless every file is made.
    """
    cv = load(source)
    targets = output_paths(source, ats, themes)
    for target in targets:
        # A source that is a link, say j.yaml to j.md, can be one of its own outputs.
        if same_file_key(target) == same_file_key(source):
            raise CVError(
                f"{source} is the same file as {target.name}, which this build would write over. "
                "Rename the CV file or the link."
            )
    if preview:
        _check_preview(preview, source, targets)
        targets.append(preview)
    for target in targets:
        if target.is_dir():
            raise CVError(f"{target} is a folder, but the CV needs that path for a file. Move it or choose another.")
    try:
        with tempfile.TemporaryDirectory(dir=source.parent, prefix=f".{source.stem}-build-") as folder:
            work = Path(folder)
            made = []
            image = work / "preview.png" if preview else None
            for theme in themes:
                page = work / f"{source.stem}{_tag(theme)}.html"
                page.write_text(render(cv, THEMES[theme]), encoding="utf-8")
                pdf = work / f"{source.stem}{_tag(theme)}.pdf"
                print_page(page, pdf, image if theme == themes[0] else None)
                made += [page, pdf]
            text = work / "markdown.html"
            text.write_text(render(cv, "markdown.html.j2"), encoding="utf-8")
            made.append(work / "text.md")
            write_markdown(text, made[-1])
            if ats:
                column = work / "one-column.html"
                column.write_text(render(cv, "ats.html.j2"), encoding="utf-8")
                made.append(work / "one-column.pdf")
                print_page(column, made[-1])
            if image:
                made.append(image)
            backup = work / "earlier"
            backup.mkdir()
            _swap_in(list(zip(made, targets, strict=True)), backup)
    except OSError as error:
        raise CVError(f"Cannot write the CV files: {error}") from error
    return targets[1]
