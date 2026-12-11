"""Print a CV page to PDF with an optional preview image, and write a page out as Markdown."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pypdfium2
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright

from my_cv.schema import CVError

# Elements marked data-fit must not clip or overflow their own box.
OVERFLOWING = r"""() => [...document.querySelectorAll('[data-fit]')]
    .filter(e => e.scrollHeight > e.clientHeight || e.scrollWidth > e.clientWidth)
    .map(e => [e.dataset.fit, `${e.scrollWidth}x${e.scrollHeight} in ${e.clientWidth}x${e.clientHeight}`])"""

# Turns the page into Markdown, escaping the text. Contacts move under the profile intro, ahead of the main sections.
MARKDOWN = r"""() => {
    // One pass, so an & that starts an entity is checked before its # gets a backslash.
    const escape = s => s.replace(/[\\`*_[\]<#]|&(?=#?\w+;)/g, '\\$&');
    // Text at the start of a block, list item or line would otherwise read as a list, quote, rule or table.
    const lead = s => s.replace(/(^|  \n)(?:([-+>=|~])|(\d+)([.)]))/g,
        (_, start, mark, digits, dot) => (mark ? `${start}\\${mark}` : `${start}${digits}\\${dot}`));
    const target = href => href.replace(/[\s()<>]/g,
        c => '%' + c.charCodeAt(0).toString(16).toUpperCase().padStart(2, '0'));
    const inline = node => {
        if (node.nodeType === Node.TEXT_NODE) return escape(node.textContent.replace(/\s+/g, ' '));
        const inner = [...node.childNodes].map(inline).join('');
        if (node.tagName === 'A') return `[${inner}](${target(node.getAttribute('href'))})`;
        if (node.tagName === 'B') {
            const bold = `**${inner}**`;
            return node.parentElement.classList.contains('group') ? bold + '  \n' : bold;
        }
        if (node.tagName === 'BR') return '  \n';
        if (node.classList.contains('stack')) return `  \n_${inner}_`;
        return inner;
    };
    const text = node => lead(inline(node).replace(/ {2,}(?!\n)/g, ' ').replace(/  \n +/g, '  \n').trim());
    const list = ul => [...ul.children].map(li => `- ${text(li)}`).join('\n');
    const block = el => {
        if (el.tagName === 'H1') return `# ${text(el)}`;
        if (el.tagName === 'H2') return `## ${text(el)}`;
        if (el.tagName === 'UL') return list(el);
        if (el.tagName === 'SECTION') {
            const parts = [`### ${text(el.querySelector('h3'))}`, `_${text(el.querySelector('.dates'))}_`];
            const bullets = el.querySelector('ul');
            if (bullets) parts.push(list(bullets));
            return parts.join('\n\n');
        }
        return text(el);
    };
    const contacts = [...document.querySelectorAll('aside .contact')];
    const main = [...document.querySelector('main').children];
    // The heading right before the contact lines is dropped with them, whatever its text.
    const aside = [...document.querySelector('aside').children]
        .filter(el => !contacts.includes(el) && !(el.tagName === 'H2' && el.nextElementSibling === contacts[0]));
    const found = main.findIndex(el => el.tagName === 'H2');
    const intro = found === -1 ? main.length : found;
    return [
        ...main.slice(0, intro).map(block),
        ...(contacts.length ? [contacts.map(text).join(' · ')] : []),
        ...main.slice(intro).map(block),
        ...aside.map(block),
    ].join('\n\n') + '\n';
}"""

INSTALL = "uv run playwright install chromium"


def _overflow_message(overflowing: list[list[str]]) -> str:
    areas = ", ".join(dict.fromkeys(area for area, _ in overflowing))
    details = "; ".join(f"{area}: {size}" for area, size in overflowing)
    return (
        f"Content does not fit on one A4 page. Cut or shorten content in: {areas}. "
        f"Type size and spacing never shrink to make room. ({details})"
    )


@contextmanager
def _open(html: Path) -> Iterator[Page]:
    """`html` open in the print browser."""
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except PlaywrightError as error:
            if "Executable doesn't exist" in str(error):
                raise CVError(f"The print browser is not installed. Run: {INSTALL}") from error
            raise
        # A4 at 96 dpi, in print mode, so the overflow check measures the printed layout.
        page = browser.new_page(viewport={"width": 794, "height": 1123})
        page.emulate_media(media="print")
        page.goto(html.resolve().as_uri())
        page.evaluate("document.fonts.ready.then(() => true)")
        yield page
        browser.close()


def print_page(html: Path, pdf: Path, preview: Path | None = None) -> None:
    """Write `pdf` from `html`, and a preview image if asked; fail if content overflows."""
    with _open(html) as page:
        overflowing = page.evaluate(OVERFLOWING)
        if overflowing:
            raise CVError(_overflow_message(overflowing))
        page.pdf(path=str(pdf), format="A4", print_background=True, prefer_css_page_size=True)

    if not preview:
        return
    document = pypdfium2.PdfDocument(pdf)
    # 120 dpi: sharp enough to review, and small enough to commit.
    document[0].render(scale=120 / 72).to_pil().save(preview)
    document.close()


def write_markdown(html: Path, target: Path) -> None:
    """Write the page's text to `target` as Markdown."""
    with _open(html) as page:
        target.write_text(page.evaluate(MARKDOWN), encoding="utf-8")
