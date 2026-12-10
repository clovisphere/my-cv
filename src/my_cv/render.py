"""Turn a CV into HTML, and a CV file into HTML, PDF and Markdown beside it."""

import shutil
import tempfile
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from my_cv.pdf import print_page
from my_cv.schema import CV, CVError, load

ACCENT = "#0f766e"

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
    """A data URL for a teal rounded square with the name's initials in white."""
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


def render(cv: CV, template: str = "template.html.j2") -> str:
    """The CV as a complete HTML page."""
    return _environment.get_template(template).render(cv=cv, favicon=favicon(cv.name))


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


def output_paths(source: Path, ats: bool = False) -> list[Path]:
    """The HTML, PDF and Markdown files that building `source` writes, and the one-column PDF if asked."""
    suffixes = [".html", ".pdf", ".md"] + ([".ats.pdf"] if ats else [])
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


def build(source: Path, preview: Path | None = None, ats: bool = False) -> Path:
    """Write HTML, PDF and Markdown beside `source`; return the PDF path.

    `preview` also saves a picture of the page, and `ats` a one-column PDF for applicant tracking systems.

    Earlier outputs stay as they were unless every file is made.
    """
    cv = load(source)
    targets = output_paths(source, ats)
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
    html = render(cv)
    try:
        with tempfile.TemporaryDirectory(dir=source.parent, prefix=f".{source.stem}-build-") as folder:
            work = Path(folder)
            page = work / f"{source.stem}.html"
            page.write_text(html, encoding="utf-8")
            pdf = page.with_suffix(".pdf")
            image = work / "preview.png" if preview else None
            print_page(page, pdf, image)
            made = [page, pdf, pdf.with_suffix(".md")]
            if ats:
                column = work / "one-column.html"
                column.write_text(render(cv, "ats.html.j2"), encoding="utf-8")
                made.append(column.with_suffix(".pdf"))
                print_page(column, made[-1], markdown=False)
            if image:
                made.append(image)
            backup = work / "earlier"
            backup.mkdir()
            _swap_in(list(zip(made, targets, strict=True)), backup)
    except OSError as error:
        raise CVError(f"Cannot write the CV files: {error}") from error
    return targets[1]
