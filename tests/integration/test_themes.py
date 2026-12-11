"""What every design must do. Each test runs once per theme."""

import shutil

import pytest
from pypdf import PdfReader
from test_build import BASE, EVERY_FIELD, MINIMAL, pdf_links, pdf_text, role, squash, text_values, write

from my_cv.render import THEMES, build
from my_cv.schema import CVError, load


@pytest.fixture(scope="module", params=sorted(THEMES))
def theme(request):
    return request.param


@pytest.fixture(scope="module")
def clovis(theme, tmp_path_factory):
    source = tmp_path_factory.mktemp("clovis") / "cv.yaml"
    shutil.copy(BASE, source)
    return build(source, themes=(theme,))


def test_one_a4_page(clovis):
    pages = PdfReader(clovis).pages
    assert len(pages) == 1
    assert (round(float(pages[0].mediabox.width)), round(float(pages[0].mediabox.height))) == (595, 842)


def test_minimum_font_size(clovis):
    sizes = []

    def visit(t, cm, tm, font, size):
        if t.strip():
            sizes.append((round(size * abs(tm[3] * cm[3] + tm[2] * cm[1]), 2), t.strip()))

    PdfReader(clovis).pages[0].extract_text(visitor_text=visit)
    assert [s for s in sizes if s[0] < 8.4] == []


def test_headings_and_work_history_extract_as_words_in_order(clovis):
    # What an applicant tracking system reads: whole words, every role before the sidebar's skills.
    text = " ".join(pdf_text(clovis).casefold().split())
    cv = load(BASE)
    for heading in [cv.headings.experience, cv.headings.projects, cv.headings.skills]:
        assert heading.casefold() in text, heading
    order = [cv.experience[0].title, cv.experience[-1].start, cv.headings.skills]
    positions = [text.index(value.casefold()) for value in order]
    assert positions == sorted(positions)


def test_no_text_is_dropped(theme, tmp_path):
    built = build(write(tmp_path / "cv.yaml", EVERY_FIELD), themes=(theme,))
    shown = squash(pdf_text(built))
    missing = []
    for path, value in text_values(EVERY_FIELD):
        if path == ("headings", "contact"):
            continue  # contacts sit in the header, with no heading
        if path == ("tagline",) and theme != "bento":
            continue
        if path[-1] == "url":
            found = value.rstrip("/") in pdf_links(built)
        else:
            found = squash(value) in shown
        if not found:
            missing.append((".".join(path), value))
    assert missing == []


def test_minimal_cv_has_no_headings(theme, tmp_path):
    built = build(write(tmp_path / "cv.yaml", MINIMAL), themes=(theme,))
    text = squash(pdf_text(built))
    for value in ["Jane Doe", "Tester", "jane@example.test"]:
        assert squash(value) in text, value
    for heading in ["experience", "projects", "skills", "education", "talks", "strengths", "sideprojects", "contact"]:
        assert heading not in text, heading


def test_role_without_company_leaves_no_separator(theme, tmp_path):
    solo = {"title": "Solo", "start": "Jan 2020", "end": "Present", "highlights": ["Did it."]}
    quiet = {"title": "Quiet", "start": "Jan 2018", "end": "Dec 2019"}
    built = build(write(tmp_path / "cv.yaml", {**MINIMAL, "experience": [solo, quiet]}), themes=(theme,))
    text = squash(pdf_text(built))
    for dangling in ["Solo·", "Solo@", "Solo—", "Quiet·", "Quiet@", "Quiet—"]:
        assert squash(dangling) not in text, dangling


def test_markup_is_literal(theme, tmp_path):
    summary = "<b>x</b> *y* _z_ [a](http://b.test)"
    built = build(write(tmp_path / "cv.yaml", {**MINIMAL, "summary": summary}), themes=(theme,))
    assert squash(summary) in squash(pdf_text(built))
    assert not any("b.test" in uri for uri in pdf_links(built))


@pytest.mark.parametrize(
    ("extra", "area"),
    [
        ({"name": "Wolfeschlegelsteinhausen" * 3}, "header"),
        ({"experience": [role(i) for i in range(60)]}, "main column"),
        ({"strengths": [f"Strength {i}" for i in range(150)]}, "sidebar"),
        ({"contact": {"email": "a" * 77 + "@example.test"}}, "email"),
        ({"contact": {"email": "jane@example.test", "website": "w" * 86 + ".com"}}, "website"),
        ({"contact": {"email": "jane@example.test", "github": "g" * 86 + ".com"}}, "github"),
        ({"projects": [{"name": "P", "description": "D", "stack": ["x" * 150]}]}, "project stack"),
    ],
)
def test_overflow_names_area(theme, tmp_path, extra, area):
    with pytest.raises(CVError, match=area):
        build(write(tmp_path / "cv.yaml", {**MINIMAL, **extra}), themes=(theme,))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cv.yaml"]


@pytest.mark.parametrize("email", ["alex@example.test", "alexandra.papadopoulou@example.test"])
def test_a_longer_name_wraps_instead_of_failing(theme, tmp_path, email):
    extra = {"name": "Alexandra Papadopoulou", "contact": {"email": email}}
    built = build(write(tmp_path / "cv.yaml", {**MINIMAL, **extra}), themes=(theme,))
    text = squash(pdf_text(built))
    assert squash("Alexandra Papadopoulou") in text
    assert squash(email) in text
