import re
from pathlib import Path

import pytest

from my_cv.schema import CVError, Headings, load

MINIMAL = """\
name: Ada Example
headline: Engineer
contact:
  email: ada@example.com
"""

ROLE = """\
experience:
  - title: Engineer
    start: {start}
    end: {end}
"""

EDUCATION = """\
education:
  - qualification: BSc
    school: Example University
    start: {start}
"""


@pytest.fixture(autouse=True)
def in_tmp_path(tmp_path, monkeypatch):
    # Relative paths keep tmp_path, which holds the test's name, out of the error messages being matched.
    monkeypatch.chdir(tmp_path)


def load_text(text):
    path = Path("cv.yaml")
    path.write_text(text, encoding="utf-8")
    return load(path)


def test_only_name_headline_and_email_are_required():
    cv = load_text(MINIMAL)
    for section in [cv.experience, cv.projects, cv.strengths, cv.side_projects, cv.talks, cv.education]:
        assert section == []
    assert cv.skills == {}


def test_lists_and_labels_keep_file_order_and_headings_keep_defaults():
    cv = load_text(
        MINIMAL
        + """\
experience:
  - {title: Engineer, start: Jan 2025, end: Present}
  - {title: Intern, start: May 2011, end: Jul 2011}
skills:
  Languages: [Python, Go]
  CI/CD: [Jenkins]
headings:
  talks: Talks · 2019
"""
    )
    assert [role.title for role in cv.experience] == ["Engineer", "Intern"]
    assert list(cv.skills.items()) == [("Languages", ["Python", "Go"]), ("CI/CD", ["Jenkins"])]
    assert (cv.headings.talks, cv.headings.experience) == ("Talks · 2019", "Experience")


def test_missing_file():
    with pytest.raises(CVError, match="not found"):
        load(Path("absent.yaml"))


def test_unreadable_path():
    Path("folder.yaml").mkdir()
    with pytest.raises(CVError, match="Cannot read folder.yaml"):
        load(Path("folder.yaml"))


def test_not_utf8():
    Path("cv.yaml").write_bytes(b"name: \xff\n")
    with pytest.raises(CVError, match="UTF-8"):
        load(Path("cv.yaml"))


@pytest.mark.parametrize(
    ("text", "pattern"),
    [
        ("name: [", "line 1"),
        ("", "mapping"),
        ("- name: Ada\n", "mapping"),
        (MINIMAL + "  email: bob@example.com\n", "(?s)line 5.*duplicate key 'email'"),
        (MINIMAL + "summary: 2025-02-30\n", "invalid YAML"),
        (MINIMAL + "? [a]\n: b\n", "line 5"),
    ],
    ids=["syntax", "empty", "list", "duplicate", "impossible-date", "unhashable-key"],
)
def test_bad_yaml(text, pattern):
    with pytest.raises(CVError, match=pattern):
        load_text(text)


@pytest.mark.parametrize(
    ("text", "pattern"),
    [
        (MINIMAL + "experiance: []\n", "(?m)^experiance: "),
        (MINIMAL + ROLE.format(start="Jan 2025", end="Soon"), re.escape("experience[0].end: ") + ".*Present"),
        (MINIMAL + ROLE.format(start="January 2025", end="Present"), "Mon YYYY"),
        (MINIMAL + ROLE.format(start="Present", end="Present"), re.escape("experience[0].start: ")),
        (MINIMAL + "strengths: [no]\n", r"strengths\[0\].*quote"),
        (MINIMAL + "skills:\n  Languages: [on]\n", r"skills\.Languages\[0\].*quote"),
        (MINIMAL + "skills: {2024: [Go]}\n", "(?m)^skills: .*label.*quote"),
        (MINIMAL.replace("Ada Example", '"  "'), "(?m)^name: "),
        (MINIMAL.replace("headline: Engineer\n", ""), "(?m)^headline: "),
        (MINIMAL + "projects:\n  - {name: A, description: B, url: 'javascript:x'}\n", r"projects\[0\]\.url: .*http"),
        (MINIMAL + "side_projects:\n  - {name: A, description: B, url: a.com}\n", r"side_projects\[0\]\.url: .*http"),
        (MINIMAL + "  website: https://a.com\n", r"contact\.website: .*without"),
        (MINIMAL + EDUCATION.format(start="07"), r"education\[0\]\.start: .*YYYY"),
        (MINIMAL + EDUCATION.format(start="Present"), r"education\[0\]\.start: "),
        (MINIMAL + EDUCATION.format(start="yes"), r"education\[0\]\.start: .*quote"),
    ],
    ids=[
        "unknown-key",
        "end",
        "month-name",
        "present-start",
        "non-text",
        "non-text-skill",
        "non-text-label",
        "blank",
        "missing",
        "script-url",
        "bare-url",
        "website-scheme",
        "short-year",
        "present-year",
        "boolean-year",
    ],
)
def test_invalid_content(text, pattern):
    with pytest.raises(CVError, match=pattern):
        load_text(text)


def test_every_problem_gets_its_own_line():
    with pytest.raises(CVError) as error:
        load_text(MINIMAL + "experiance: []\nstrengths: [no]\n")
    fields = [line.split(":")[0] for line in str(error.value).splitlines()[1:]]
    assert sorted(fields) == ["experiance", "strengths[0]"]


def test_integer_education_year_is_stored_as_text():
    assert load_text(MINIMAL + EDUCATION.format(start=2007)).education[0].start == "2007"


@pytest.mark.parametrize(
    ("skills", "pattern"),
    [
        ("{Tools: [Docker], 'Tools ': [Git]}", "(?m)^skills: .*'Tools'.*more than once"),
        ("{<<: {Tools: [Docker]}, ' Tools': [Git]}", "(?m)^skills: .*'Tools'.*more than once"),
        ("{<<: {Lang: [Python], Lang: [Go]}}", "duplicate key 'Lang'"),
        ("{<<: [{Other: [C]}, {Lang: [Python], Lang: [Go]}]}", "duplicate key 'Lang'"),
        ("{<<: {<<: {Lang: [Python], Lang: [Go]}}}", "duplicate key 'Lang'"),
    ],
    ids=["same-after-stripping", "same-after-merging", "inline-merge", "merge-list", "nested-merge"],
)
def test_no_entry_is_silently_dropped(skills, pattern):
    with pytest.raises(CVError, match=pattern):
        load_text(MINIMAL + f"skills: {skills}\n")


def test_merge_chains_are_not_duplicates():
    cv = load_text(
        MINIMAL
        + """\
projects: [&a {name: n, description: d}]
side_projects: [&c {<<: &b {<<: *a, name: m}}, *b]
"""
    )
    assert cv.projects[0].name == "n"
    assert [(project.name, project.description) for project in cv.side_projects] == [("m", "d"), ("m", "d")]


@pytest.mark.parametrize("year", ["02007", "0x7d7", "0b11111010111", "33:27", "2_007", "+2007"])
def test_year_is_never_rewritten(year):
    # The message must show what was typed, not the number YAML would make of it.
    with pytest.raises(CVError, match=rf"education\[0\]\.start: .*YYYY.*'{re.escape(year)}'"):
        load_text(MINIMAL + EDUCATION.format(start=year))


def test_plain_number_still_needs_quotes_where_text_is_expected():
    with pytest.raises(CVError, match=r"strengths\[0\].*quote"):
        load_text(MINIMAL + "strengths: [2007]\n")


@pytest.mark.parametrize(
    ("value", "why"),
    [
        ("!!bool maybe", "doesn't match its !! tag"),
        ("!!float ''", "doesn't match its !! tag"),
        ("!!timestamp nope", "doesn't match its !! tag"),
        ("[" * 5000, "nested too deeply"),
    ],
    ids=["bool-tag", "empty-float", "timestamp-tag", "deep-nesting"],
)
def test_unreadable_value_is_a_cv_error(value, why):
    with pytest.raises(CVError, match=f"invalid YAML: .*{why}"):
        load_text(MINIMAL + f"summary: {value}\n")


def test_optional_keys_without_a_value_are_absent():
    keys = ["summary", "experience", "projects", "strengths", "skills", "side_projects", "talks", "education"]
    empty = "".join(f"{key}:\n  # nothing yet\n" for key in [*keys, "headings"])
    assert load_text(MINIMAL + "  website:\n" + empty) == load_text(MINIMAL)


def test_nested_optional_keys_without_a_value_are_absent():
    cv = load_text(
        MINIMAL
        + """\
experience: [{title: T, start: Jan 2025, end: Present, company: , highlights: }]
projects: [{name: N, description: D, url: , stack: }]
side_projects: [{name: N, description: D, url: }]
talks: [{name: N, description: }]
education: [{qualification: Q, school: S, start: , end: }]
headings: {talks: , education: }
"""
    )
    assert (cv.experience[0].company, cv.experience[0].highlights) == (None, [])
    assert (cv.projects[0].url, cv.projects[0].stack) == (None, [])
    assert (cv.side_projects[0].url, cv.talks[0].description) == (None, None)
    assert (cv.education[0].start, cv.education[0].end) == (None, None)
    assert cv.headings == Headings()


@pytest.mark.parametrize(
    ("text", "pattern"),
    [
        (MINIMAL.replace("Ada Example", ""), "(?m)^name: "),
        (MINIMAL.replace("ada@example.com", ""), r"(?m)^contact\.email: "),
        (MINIMAL + ROLE.format(start="Jan 2025", end=""), r"experience\[0\]\.end: "),
        (MINIMAL + "experiance:\n", "(?m)^experiance: "),
        (MINIMAL + "strengths: [Testing, ~]\n", r"strengths\[1\]: "),
        (MINIMAL + "experience:\n  -\n", r"experience\[0\]: "),
        (MINIMAL + "skills:\n  Languages:\n", r"skills\.Languages: "),
    ],
    ids=["name", "email", "end", "unknown-key", "null-text-item", "null-entry", "label-without-list"],
)
def test_missing_values_that_still_fail(text, pattern):
    with pytest.raises(CVError, match=pattern):
        load_text(text)


@pytest.mark.parametrize(
    ("skills", "label"),
    [
        ("{02007: [A], '02007': [B]}", "02007"),
        ('{0x10: [A], "0x10": [B]}', "0x10"),
        ("{33:27 : [A], '33:27': [B]}", "33:27"),
        ("{!!int Lang: [A], Lang: [B]}", "Lang"),
    ],
    ids=["octal", "hex", "sexagesimal", "int-tag"],
)
def test_numbers_kept_as_text_still_count_as_duplicates(skills, label):
    with pytest.raises(CVError, match=f"duplicate key '{label}'"):
        load_text(MINIMAL + f"skills: {skills}\n")
