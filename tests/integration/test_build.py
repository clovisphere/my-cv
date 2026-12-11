import re
import shutil
from collections import Counter
from pathlib import Path

import pypdfium2
import pytest
import yaml
from pydantic import BaseModel
from pypdf import PdfReader

from my_cv import render as render_module
from my_cv.render import build, render
from my_cv.schema import CV, CVError, load

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs" / "cv.yaml"

MINIMAL = {"name": "Jane Doe", "headline": "Tester", "contact": {"email": "jane@example.test"}}


def write(path, data):
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def pdf_text(path):
    return " ".join(PdfReader(path).pages[0].extract_text().split())


def pdf_links(path):
    return {a.get_object()["/A"]["/URI"].rstrip("/") for a in PdfReader(path).pages[0].get("/Annots", [])}


def markdown_links(markdown):
    return {u.rstrip("/") for u in re.findall(r"\]\(([^)]*)\)", markdown)}


def words(s):
    return Counter(re.findall(r"[a-z0-9]+", s.lower()))


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    source = tmp_path_factory.mktemp("base") / "cv.yaml"
    shutil.copy(BASE, source)
    return build(source)


@pytest.fixture(scope="module")
def pdf(base):
    return PdfReader(base)


# Every field the schema has, two of each list item, each value distinct (but for one company, held twice in a row),
# so a value that goes missing can't be found elsewhere.
EVERY_FIELD = {
    "name": "Quinn Fieldwright",
    "headline": "Headline harrier",
    "summary": "Summary sparrow.",
    "tagline": "Tagline toucan.",
    "contact": {"email": "quinn@example.test", "website": "quinn.example", "github": "github.example/quinn"},
    "experience": [
        {
            "title": "Title tern",
            "company": "Company crane",
            "start": "Feb 2021",
            "end": "Present",
            "highlights": ["Highlight heron.", "Highlight hawk."],
        },
        {
            "title": "Title teal",
            "company": "Company crane",
            "start": "Apr 2018",
            "end": "Mar 2020",
            "highlights": ["Highlight hoopoe.", "Highlight hobby."],
        },
    ],
    "projects": [
        {
            "name": "Project puffin",
            "url": "https://puffin.example",
            "description": "Brief dove.",
            "stack": ["Stork", "Stilt"],
        },
        {
            "name": "Project plover",
            "url": "https://plover.example",
            "description": "Brief dunlin.",
            "stack": ["Shag", "Scoter"],
        },
    ],
    "strengths": ["Strength swift", "Strength swallow"],
    "skills": {"Label lark": ["Skill skua", "Skill smew"], "Label linnet": ["Skill siskin", "Skill serin"]},
    "side_projects": [
        {
            "name": "Side snipe",
            "url": "https://snipe.example",
            "description": "Note shrike.",
            "stack": ["Swan goose", "Smew duck"],
        },
        {
            "name": "Side scaup",
            "url": "https://scaup.example",
            "description": "Note nuthatch.",
            "stack": ["Sora", "Sanderling"],
        },
    ],
    "talks": [
        {"name": "Talk tit", "description": "Workshop wren."},
        {"name": "Talk tui", "description": "Meetup moa."},
    ],
    "education": [
        {"qualification": "Degree quail", "school": "School swan", "start": "2001", "end": "2004"},
        {"qualification": "Degree dipper", "school": "School skylark", "start": "1997", "end": "2000"},
    ],
    "headings": {
        "experience": "Heading one",
        "projects": "Heading two",
        "contact": "Heading three",
        "strengths": "Heading four",
        "skills": "Heading five",
        "side_projects": "Heading six",
        "talks": "Heading seven",
        "education": "Heading eight",
    },
}


@pytest.fixture(scope="module")
def every_field(tmp_path_factory):
    # The input must set every field the schema has, or a field the template drops could go unnoticed.
    assert list(unset_fields(CV.model_validate(EVERY_FIELD))) == []
    return build(write(tmp_path_factory.mktemp("every") / "cv.yaml", EVERY_FIELD))


def unset_fields(model, path="cv"):
    for name in type(model).model_fields:
        if name not in model.model_fields_set:
            yield f"{path}.{name}"
        value = getattr(model, name)
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, BaseModel):
                yield from unset_fields(item, f"{path}.{name}")


def text_values(data, path=()):
    """Each text value in loaded YAML, with where it sits; a skill label counts as a value."""
    if isinstance(data, dict):
        for key, value in data.items():
            if path == ("skills",):
                yield (*path, key), key
            yield from text_values(value, (*path, key))
    elif isinstance(data, list):
        for item in data:
            yield from text_values(item, path)
    elif data is not None:
        yield path, str(data)


def squash(s):
    # Without whitespace, so a line break in the PDF can't hide a value; in any case, as headings are upper-cased.
    return "".join(s.split()).casefold()


@pytest.mark.parametrize("source", ["base", "every_field"])
def test_no_text_is_dropped(request, source):
    built = request.getfixturevalue(source)
    markdown = built.with_suffix(".md").read_text(encoding="utf-8")
    shown = {"PDF": squash(pdf_text(built)), "Markdown": squash(re.sub(r"\\(.)", r"\1", markdown))}
    links = {"PDF": pdf_links(built), "Markdown": markdown_links(markdown)}
    values = list(text_values(yaml.safe_load(built.with_suffix(".yaml").read_text(encoding="utf-8"))))
    # Counted, so a value written twice (one company for two roles) must be shown twice.
    times = Counter(squash(value) for _, value in values)
    missing = []
    for path, value in values:
        for output in shown:
            if path[-1] == "url":
                found = value.rstrip("/") in links[output]
            elif path == ("headings", "contact"):
                continue  # contacts sit in the page header and under the name in Markdown, with no heading
            elif path == ("tagline",):
                continue  # only the bento design shows it
            else:
                found = shown[output].count(squash(value)) >= times[squash(value)]
            if not found:
                missing.append((output, ".".join(path), value))
    assert missing == []


def test_base_cv_exists_and_builds(base):
    assert BASE.is_file()
    assert base.is_file()


def test_outputs_beside_source(tmp_path):
    source = write(tmp_path / "jane.yaml", MINIMAL)
    assert build(source) == tmp_path / "jane.pdf"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["jane.html", "jane.md", "jane.pdf", "jane.yaml"]


def test_preview_only_when_requested(tmp_path):
    source = write(tmp_path / "jane.yaml", MINIMAL)
    preview = tmp_path / "shots" / "look.png"
    preview.parent.mkdir()
    build(source, preview)
    assert preview.read_bytes().startswith(b"\x89PNG")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["jane.html", "jane.md", "jane.pdf", "jane.yaml", "shots"]


def test_one_a4_page(pdf):
    assert len(pdf.pages) == 1
    box = pdf.pages[0].mediabox
    assert (round(float(box.width)), round(float(box.height))) == (595, 842)


def test_minimum_font_size(pdf):
    sizes = []

    def visit(t, cm, tm, font, size):
        if t.strip():
            # effective size = font size scaled by the text and page matrices
            sizes.append(size * abs(tm[3] * cm[3] + tm[2] * cm[1]))

    pdf.pages[0].extract_text(visitor_text=visit)
    assert min(sizes) >= 8.4


def test_markdown_matches_pdf(base):
    markdown = base.with_suffix(".md").read_text(encoding="utf-8")
    text = pdf_text(base)
    visible = re.sub(r"\]\([^)]*\)", "]", markdown)  # drop link targets, keep link text
    assert words(text) == words(visible)
    assert markdown_links(markdown) == pdf_links(base)


def test_minimal_cv(tmp_path):
    built = build(write(tmp_path / "cv.yaml", MINIMAL))
    assert pdf_text(built).lower() == "jane doe tester jane@example.test"
    markdown = built.with_suffix(".md").read_text(encoding="utf-8")
    assert "jane@example.test" in markdown
    assert "## Experience" not in markdown


def test_optional_parts_render(tmp_path):
    data = {
        **MINIMAL,
        "contact": {"email": "jane@example.test", "website": "jane.example"},
        "experience": [{"title": "Tester", "start": "Jan 2020", "end": "Present"}],
        "projects": [{"name": "Plain", "description": "No link."}],
        "talks": [{"name": "A talk"}],
        "education": [{"qualification": "BSc", "school": "Uni", "end": 2011}],
    }
    built = build(write(tmp_path / "cv.yaml", data))
    text = pdf_text(built)
    assert "Tester Jan 2020 – Present" in text
    assert "Plain · No link." in text
    assert "Technology:" not in text
    assert "BSc Uni 2011" in text
    assert pdf_links(built) == {"mailto:jane@example.test", "https://jane.example"}


def test_markup_is_literal(tmp_path):
    summary = "<b>x</b> *y* _z_ [a](http://b.test)"
    built = build(write(tmp_path / "cv.yaml", {**MINIMAL, "headline": r"back\slash `tick`", "summary": summary}))
    assert summary in pdf_text(built)
    assert not any("b.test" in uri for uri in pdf_links(built))
    markdown = built.with_suffix(".md").read_text(encoding="utf-8")
    assert r"\<b>x\</b> \*y\* \_z\_ \[a\](http://b.test)" in markdown
    assert r"back\\slash \`tick\`" in markdown


def test_markdown_block_syntax_is_literal(tmp_path):
    data = {
        "name": "Jane Doe #",
        "headline": "---",
        "summary": "# x &amp; &copy; &#169; & y",
        "contact": {"email": "jane@example.test"},
        "experience": [
            {
                "title": "Tester",
                "start": "Jan 2020",
                "end": "Present",
                "highlights": ["- dash", "1. one", "2) two", "# hash", "+ plus", "> quote", "= equals", "| pipe"],
            }
        ],
        "skills": {"Label": ["- a", "b"]},
        "talks": [{"name": "Talk", "description": "1. first"}],
        "education": [{"qualification": "BSc", "school": "# Uni", "end": 2011}],
    }
    built = build(write(tmp_path / "cv.yaml", data))
    text = pdf_text(built)
    for value in ["Jane Doe #", "---", "# x &amp; &copy; &#169; & y", "- dash", "1. one", "| pipe"]:
        assert value in text
    lines = built.with_suffix(".md").read_text(encoding="utf-8").splitlines()
    for line in [
        r"# Jane Doe \#",
        r"\---",
        r"\# x \&amp; \&copy; \&\#169; & y",
        r"- \- dash",
        r"- 1\. one",
        r"- 2\) two",
        r"- \# hash",
        r"- \+ plus",
        r"- \> quote",
        r"- \= equals",
        r"- \| pipe",
        r"\- a, b",
        r"1\. first",
        r"\# Uni  ",
    ]:
        assert line in lines, line


def test_markdown_structure(every_field):
    markdown = every_field.with_suffix(".md").read_text(encoding="utf-8")
    lines = markdown.splitlines()
    assert lines[0] == "# Quinn Fieldwright"
    # Every section heading but the contacts', which sit under the name, in page order.
    headings = ["one", "two", "four", "five", "six", "seven", "eight"]
    assert [line for line in lines if line.startswith("## ")] == [f"## Heading {h}" for h in headings]
    for line in ["### Title tern · Company crane", "_Feb 2021 – Present_", "- Highlight heron."]:
        assert line in lines, line
    assert markdown.index("mailto:") < markdown.index("## Heading one")


def test_lists_and_years_are_joined(every_field):
    text = pdf_text(every_field)
    markdown = every_field.with_suffix(".md").read_text(encoding="utf-8")
    for shown in ["Stork · Stilt", "Swan goose · Smew duck", "Skill skua, Skill smew", "2001 – 2004"]:
        assert shown in text, shown
        assert shown in markdown, shown


def test_markdown_link_targets_are_encoded(tmp_path):
    project = {"name": "P", "url": "https://x.test/a b(c)<d>", "description": "D"}
    built = build(write(tmp_path / "cv.yaml", {**MINIMAL, "projects": [project]}))
    markdown = built.with_suffix(".md").read_text(encoding="utf-8")
    assert "[P](https://x.test/a%20b%28c%29%3Cd%3E)" in markdown


def role(i):
    return {"title": f"Role {i}", "company": "Co", "start": "Jan 2020", "end": "Present", "highlights": ["Did it."]}


@pytest.mark.parametrize(
    ("extra", "area"),
    [
        ({"experience": [role(i) for i in range(60)]}, "main column"),
        ({"strengths": [f"Strength {i}" for i in range(150)]}, "sidebar"),
        ({"contact": {"email": "a" * (90 - len("@example.test")) + "@example.test"}}, "email"),
        ({"contact": {"email": "jane@example.test", "website": "w" * 86 + ".com"}}, "website"),
        ({"contact": {"email": "jane@example.test", "github": "g" * 86 + ".com"}}, "github"),
        ({"projects": [{"name": "P", "description": "D", "stack": ["x" * 150]}]}, "project stack"),
    ],
)
def test_overflow_names_area(tmp_path, extra, area):
    source = write(tmp_path / "cv.yaml", {**MINIMAL, **extra})
    with pytest.raises(CVError) as error:
        build(source)
    message = str(error.value)
    assert area in message
    assert re.search(r"\b(cut|shorten)", message, re.IGNORECASE)


def test_failed_build_keeps_outputs(tmp_path):
    source = write(tmp_path / "cv.yaml", MINIMAL)
    preview = tmp_path / "preview.png"
    build(source, preview)
    outputs = [tmp_path / name for name in ["cv.html", "cv.pdf", "cv.md", "preview.png"]]
    before = {p: p.read_bytes() for p in outputs}
    write(source, {**MINIMAL, "strengths": [f"Strength {i}" for i in range(150)]})
    with pytest.raises(CVError, match="Cut or shorten content in: sidebar"):
        build(source, preview)
    assert {p: p.read_bytes() for p in outputs} == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cv.html", "cv.md", "cv.pdf", "cv.yaml", "preview.png"]


def built_with_preview(tmp_path):
    source = write(tmp_path / "cv.yaml", MINIMAL)
    build(source, tmp_path / "preview.png")
    write(source, {**MINIMAL, "headline": "Changed"})
    return source


@pytest.mark.parametrize("folder", ["cv.pdf", "cv.md", "cv.html", "preview.png"])
def test_output_that_is_a_folder_changes_nothing(tmp_path, folder):
    source = built_with_preview(tmp_path)
    (tmp_path / folder).unlink()
    (tmp_path / folder).mkdir()
    (tmp_path / folder / "keep.txt").write_text("keep")
    outputs = [p for p in tmp_path.iterdir() if p.is_file()]
    before = {p: p.read_bytes() for p in outputs}
    with pytest.raises(CVError, match=re.escape(f"{tmp_path / folder} is a folder, but the CV needs that path")):
        build(source, tmp_path / "preview.png")
    assert {p: p.read_bytes() for p in outputs} == before
    assert (tmp_path / folder / "keep.txt").read_text() == "keep"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cv.html", "cv.md", "cv.pdf", "cv.yaml", "preview.png"]


def test_failed_move_restores_outputs(tmp_path):
    source = built_with_preview(tmp_path)
    outputs = [tmp_path / name for name in ["cv.html", "cv.pdf", "cv.md", "preview.png"]]
    before = {p: p.read_bytes() for p in outputs}
    with pytest.raises(CVError, match=r"Cannot write the CV files: .*No such file or directory: .*/missing/"):
        build(source, tmp_path / "missing" / "preview.png")
    assert {p: p.read_bytes() for p in outputs} == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cv.html", "cv.md", "cv.pdf", "cv.yaml", "preview.png"]


def test_missing_browser_names_install_command(tmp_path, monkeypatch):
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "no-browsers"))
    source = write(tmp_path / "cv.yaml", MINIMAL)
    with pytest.raises(CVError, match="uv run playwright install chromium"):
        build(source)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cv.yaml"]


def ats_of(pdf):
    return pdf.with_suffix(".ats.pdf")


@pytest.fixture(scope="module")
def base_ats(tmp_path_factory):
    source = tmp_path_factory.mktemp("ats") / "cv.yaml"
    shutil.copy(BASE, source)
    return ats_of(build(source, ats=True))


def lines_of(path):
    """The PDF's text row by row as it sits on the page, so side-by-side columns would share a row."""
    page = pypdfium2.PdfDocument(path)[0].get_textpage()
    rows = {}
    for index, char in enumerate(page.get_text_range()):
        if not char.isspace():
            left, bottom, _, _ = page.get_charbox(index, loose=True)
            rows.setdefault(round(bottom / 3), []).append((left, char))
    return ["".join(char for _, char in sorted(row)) for _, row in sorted(rows.items(), reverse=True)]


def test_ats_copy_is_one_a4_page_beside_the_usual_outputs(tmp_path):
    source = write(tmp_path / "jane.yaml", MINIMAL)
    build(source, ats=True)
    names = ["jane.ats.pdf", "jane.html", "jane.md", "jane.pdf", "jane.yaml"]
    assert sorted(p.name for p in tmp_path.iterdir()) == names
    assert len(PdfReader(tmp_path / "jane.ats.pdf").pages) == 1


def test_ats_section_headings_have_their_line_to_themselves(base_ats):
    headings = load(BASE).headings
    # Software that reads straight across the page loses a heading that shares its row with other text.
    rows = [row.casefold() for row in lines_of(base_ats)]
    for heading in [headings.experience, headings.projects, headings.skills, headings.education]:
        assert squash(heading) in rows, heading
    assert squash(load(BASE).contact.email) in "".join(rows[:5])


def test_ats_project_technology_starts_its_own_line(base_ats):
    rows = [row.casefold() for row in lines_of(base_ats)]
    for project in load(BASE).projects:
        if project.stack:
            start = squash(project.stack[0])
            assert any(row.startswith(start) for row in rows), project.name


def test_ats_copy_drops_no_text(tmp_path):
    source = write(tmp_path / "cv.yaml", EVERY_FIELD)
    built = ats_of(build(source, ats=True))
    shown = squash(pdf_text(built))
    missing = []
    for path, value in text_values(EVERY_FIELD):
        if path[-1] == "url":
            found = value.rstrip("/") in pdf_links(built)
        elif path in [("headings", "contact"), ("tagline",)]:
            continue  # contacts sit under the name, with no heading; only the bento design shows the tagline
        else:
            found = squash(value) in shown
        if not found:
            missing.append((".".join(path), value))
    assert missing == []


def test_ats_overflow_keeps_every_earlier_output(tmp_path):
    source = write(tmp_path / "cv.yaml", MINIMAL)
    build(source, ats=True)
    before = {p: p.read_bytes() for p in tmp_path.iterdir() if p != source}
    # Fits side by side, but not stacked in one column.
    tall = {**role(1), "highlights": [f"Did thing {i}." for i in range(40)]}
    write(source, {**MINIMAL, "experience": [tall], "strengths": [f"Strength {i}" for i in range(40)]})
    build(write(tmp_path / "two-columns.yaml", yaml.safe_load(source.read_text())))
    with pytest.raises(CVError, match="Cut or shorten content in: one-column page"):
        build(source, ats=True)
    assert {p: p.read_bytes() for p in before} == before


def test_page_needs_no_network():
    html = render(load(BASE))
    assert "fonts.googleapis" not in html
    assert "data:font/woff2;base64," in html


def test_pdf_uses_the_bundled_fonts(base):
    # By glyphs, not by file: Chromium may embed a web font without naming it.
    page = PdfReader(base).pages[0]
    names = " ".join(str(f.get_object().get("/BaseFont", "")) for f in page["/Resources"]["/Font"].values())
    assert "Helvetica" not in names and "Arial" not in names, names


def test_name_outside_the_bundled_subsets_is_still_text(tmp_path):
    built = build(write(tmp_path / "cv.yaml", {**MINIMAL, "name": "Жанна Дой"}))
    assert squash("Жанна Дой") in squash(pdf_text(built))


def test_role_without_company_leaves_no_separator(tmp_path):
    solo = {"title": "Solo", "start": "Jan 2020", "end": "Present"}
    built = build(write(tmp_path / "cv.yaml", {**MINIMAL, "experience": [solo]}))
    assert "Solo·" not in squash(pdf_text(built))


def test_a_name_too_long_for_the_header_is_not_clipped(tmp_path):
    with pytest.raises(CVError, match="header"):
        build(write(tmp_path / "cv.yaml", {**MINIMAL, "name": "Wolfeschlegelsteinhausen" * 3}))


def test_theme_writes_beside_base_without_touching_it(tmp_path):
    source = write(tmp_path / "jane.yaml", MINIMAL)
    build(source)
    before = (tmp_path / "jane.pdf").read_bytes()
    assert build(source, themes=("terminal",)) == tmp_path / "jane.terminal.pdf"
    assert (tmp_path / "jane.pdf").read_bytes() == before
    assert (tmp_path / "jane.terminal.html").is_file()


def test_one_failing_theme_writes_nothing(tmp_path, monkeypatch):
    source = write(tmp_path / "jane.yaml", MINIMAL)
    build(source, themes=("base", "terminal"))
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    write(source, {**MINIMAL, "headline": "Changed"})
    before[source] = source.read_bytes()
    real = render_module.print_page

    def fail_on_terminal(html, *args):
        if "terminal" in html.name:
            raise CVError("terminal does not fit")
        real(html, *args)

    monkeypatch.setattr(render_module, "print_page", fail_on_terminal)
    with pytest.raises(CVError, match="terminal does not fit"):
        build(source, themes=("base", "terminal"))
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == before
