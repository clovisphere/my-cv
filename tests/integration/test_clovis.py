"""Clovis's content rules for docs/cv.yaml. Another user may delete this file."""

import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

import pypdfium2
import pytest
from pypdf import PdfReader

from my_cv.render import build
from my_cv.schema import load

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    source = tmp_path_factory.mktemp("cv") / "cv.yaml"
    shutil.copy(ROOT / "docs" / "cv.yaml", source)
    return build(source)


@pytest.fixture(scope="module")
def pdf(built):
    return PdfReader(built)


@pytest.fixture(scope="module")
def text(pdf):
    return " ".join(pdf.pages[0].extract_text().split()).lower()


def test_main_column_reads_in_order_before_sidebar(text):
    # Name, first and last role, then the client work, all before the sidebar's first heading.
    order = ["clovis mugaruka", "jan 2025", "nov 2011", "selected client work", "alice", "skills"]
    positions = [text.index(s) for s in order]
    assert positions == sorted(positions)


def test_there_is_no_strengths_section(text):
    assert "strengths" not in text


CLIENT_WORK = ["onelynk", "chezacash", "alice"]


def client_work(text):
    return text[text.index("selected client work") : text.index("skills")]


def test_client_work_in_order(text):
    positions = [client_work(text).index(name) for name in CLIENT_WORK]
    assert positions == sorted(positions)


def test_every_client_project_has_a_stack(text):
    block = client_work(text)
    starts = [block.index(name) for name in CLIENT_WORK]
    for name, start, end in zip(CLIENT_WORK, starts, [*starts[1:], len(block)], strict=True):
        assert "project stack: " in block[start:end], name


def is_profile(uri):
    """Any LinkedIn or GitHub link but one to a repository, github.com/clovisphere/<repo>."""
    url = urlsplit(uri)
    host = (url.hostname or "").removeprefix("www.")
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        return True
    if host == "github.com" or host.endswith(".github.com"):
        return not (host == "github.com" and re.fullmatch(r"/clovisphere/[^/]+(/.*)?", url.path, re.IGNORECASE))
    return False


def test_contacts_are_email_and_website_without_profiles(pdf, built):
    uris = {a.get_object()["/A"]["/URI"].rstrip("/") for a in pdf.pages[0].get("/Annots", [])}
    assert {"mailto:clovis.mugaruka@gmail.com", "https://www.clovisphere.com"} <= uris
    # The Markdown keeps each link as written, in its own letter case.
    uris |= set(re.findall(r"\]\(([^)]*)\)", built.with_suffix(".md").read_text(encoding="utf-8")))
    # Project repositories may link to GitHub; a profile or LinkedIn may not.
    assert [u for u in uris if is_profile(u)] == []


def test_client_work_is_undated(text):
    assert not re.search(r"\b20\d\d\b", client_work(text))


def test_work_history_dates_align(pdf):
    page = pypdfium2.PdfDocument(pdf.stream.getvalue())[0].get_textpage()
    text = page.get_text_range()
    columns = {"start": [], "dash": [], "end": []}
    for role in load(ROOT / "docs" / "cv.yaml").experience:
        match = re.search(rf"({role.start})\s+(–)\s+({role.end})", text)
        assert match, (role.start, role.end)
        for group, name in enumerate(columns, 1):
            columns[name].append(page.get_charbox(match.start(group))[0])
    for name, xs in columns.items():
        # 1.2pt allows for the different side spacing of J, M, N, A, D and P
        assert max(xs) - min(xs) <= 1.2, (name, [round(x, 1) for x in xs])


@pytest.mark.parametrize("employer", ["upwork", "tala", "jumo.world", "cellulant"])
def test_employer_names_are_exact(text, employer):
    assert f"· {employer} " in text
