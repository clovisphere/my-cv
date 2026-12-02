import shutil
import unicodedata
from pathlib import Path

import pytest

from my_cv import cli
from my_cv.schema import load

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs" / "cv.yaml"


@pytest.fixture(autouse=True)
def in_tmp_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def built(monkeypatch):
    """Stand in for the real build, so a test can name the base CV without writing into docs/."""
    sources = []

    def stub(source, preview=None):
        sources.append(source)
        return source.with_suffix(".pdf")

    monkeypatch.setattr(cli, "build", stub)
    return sources


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A temporary project whose base CV stands in for the real one."""
    example = tmp_path / "docs" / "cv.yaml"
    example.parent.mkdir()
    shutil.copy(BASE, example)
    monkeypatch.setattr(cli, "EXAMPLE", example)
    return example


def snapshot(folder):
    return {str(p.relative_to(folder)): p.read_bytes() if p.is_file() else None for p in folder.rglob("*")}


def error_from(capsys, argv):
    """Run a command that must fail, and return what the user is told."""
    assert cli.main(argv) == 1
    err = capsys.readouterr().err
    assert err.startswith("Error: ")
    assert err.count("Error: ") == 1
    assert "Traceback" not in err
    return err


def use_own_email(path, email="jane@example.test"):
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(load(BASE).contact.email, email), encoding="utf-8")


def test_init_copies_example_with_new_name(tmp_path, capsys):
    assert cli.main(["init", "Jane Doe", "--dir", "."]) == 0
    assert "replace" in capsys.readouterr().out
    target = tmp_path / "jane-doe-cv.yaml"
    assert list(tmp_path.iterdir()) == [target]
    assert load(target).model_dump() == {**load(BASE).model_dump(), "name": "Jane Doe"}
    before = BASE.read_text(encoding="utf-8").splitlines(keepends=True)
    after = target.read_text(encoding="utf-8").splitlines(keepends=True)
    changed = [old for old, new in zip(before, after, strict=True) if old != new]
    assert len(changed) == 1
    assert changed[0].startswith("name:")


@pytest.mark.parametrize(
    "name",
    [
        'Anne "Al" O\'Neil: #1',
        r"back\slash \1 \g<0>",
        "[Jane] {Doe} & *co",
        "line\u2028separator and\nnewline",
        "Long " * 40 + "Name",
    ],
)
def test_init_writes_any_name_literally(tmp_path, name):
    assert cli.main(["init", name, "--dir", "out"]) == 0
    (target,) = (tmp_path / "out").iterdir()
    assert load(target).model_dump() == {**load(BASE).model_dump(), "name": name}
    assert len(target.read_text(encoding="utf-8").splitlines()) == len(BASE.read_text(encoding="utf-8").splitlines())


def test_init_creates_the_folder(tmp_path):
    assert cli.main(["init", "Jane Doe", "--dir", "me/cvs"]) == 0
    assert (tmp_path / "me" / "cvs" / "jane-doe-cv.yaml").is_file()


def test_init_defaults_to_the_example_folder(tmp_path, monkeypatch):
    docs = tmp_path / "project" / "docs"
    docs.mkdir(parents=True)
    example = Path(shutil.copy(BASE, docs / "cv.yaml"))
    monkeypatch.setattr(cli, "EXAMPLE", example)
    assert cli.main(["init", "Jane Doe"]) == 0
    assert sorted(p.name for p in docs.iterdir()) == ["cv.yaml", "jane-doe-cv.yaml"]
    assert example.read_bytes() == BASE.read_bytes()
    assert [p.name for p in tmp_path.iterdir()] == ["project"]


@pytest.mark.parametrize("name", ["", "  _ - ", "\u0301\u094d", "-\u0301. \u2764\ufe0f"])
def test_init_refuses_name_without_letters_or_digits(tmp_path, capsys, name):
    assert "letter or digit" in error_from(capsys, ["init", name, "--dir", "me"])
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("existing", ["file", "folder", "dangling link"])
def test_init_never_replaces_what_is_there(tmp_path, capsys, existing):
    target = tmp_path / "jane-doe-cv.yaml"
    if existing == "file":
        target.write_bytes(b"my own work\r\n")
    elif existing == "folder":
        target.mkdir()
    else:
        target.symlink_to(tmp_path / "elsewhere.yaml")
    before = snapshot(tmp_path)
    assert "already exists" in error_from(capsys, ["init", "Jane Doe", "--dir", "."])
    assert snapshot(tmp_path) == before
    assert target.is_symlink() == (existing == "dangling link")


def test_init_where_folder_cannot_be_made(tmp_path, capsys):
    (tmp_path / "me").write_text("a file")
    assert "File exists: 'me'" in error_from(capsys, ["init", "Jane Doe", "--dir", "me"])
    assert (tmp_path / "me").read_text() == "a file"


def test_init_without_the_example(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "EXAMPLE", tmp_path / "docs" / "cv.yaml")
    err = error_from(capsys, ["init", "Jane Doe"])
    assert "base CV" in err
    assert "Restore" in err
    assert list(tmp_path.iterdir()) == []


BASE_REST = "\n# about\nheadline: Tester\ncontact:\n  email: base@example.test\n"


@pytest.mark.parametrize(
    "entry",
    [
        "name: >-\n  Base\n  Person\n",
        "name: |-\n  Base Person\n\n",
        "name: Base\n  Person\n",
        'name: "Base\n  Person"\n',
        "name:\n  Base Person\n",
    ],
    ids=["folded block", "literal block", "two-line plain", "two-line quoted", "on the next line"],
)
def test_init_replaces_a_name_written_over_several_lines(tmp_path, project, entry):
    project.write_text("# mine\n" + entry + BASE_REST, encoding="utf-8")
    assert cli.main(["init", "Jane Doe", "--dir", "out"]) == 0
    target = tmp_path / "out" / "jane-doe-cv.yaml"
    assert load(target).model_dump() == {**load(project).model_dump(), "name": "Jane Doe"}
    text = target.read_text(encoding="utf-8")
    assert text.startswith("# mine\nname:")
    assert text.endswith(BASE_REST)


@pytest.mark.parametrize(
    "start",
    [
        "<<: {name: Base Person}\nheadline: Tester\n",
        "headline: &shared Tester\nname: *shared\n",
        "name: &shared Base Person\nheadline: *shared\n",
    ],
    ids=["name merged in", "name is an alias", "name is reused"],
)
def test_init_writes_nothing_when_only_the_name_cannot_change(tmp_path, project, capsys, start):
    project.write_text(start + "contact:\n  email: base@example.test\n", encoding="utf-8")
    load(project)
    before = snapshot(tmp_path)
    assert "Cannot change only the name" in error_from(capsys, ["init", "Jane Doe", "--dir", "out"])
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("quoted", ['"Someone Else"', '"Jane Doe"\nstrengths: [slipped in]'], ids=["name", "other"])
def test_init_writes_nothing_if_the_copy_would_say_something_else(tmp_path, project, capsys, monkeypatch, quoted):
    # No known base or name gets this far, so stand in for the quoting to make the copy come out wrong.
    project.write_text("name: Base Person" + BASE_REST, encoding="utf-8")
    monkeypatch.setattr(cli.yaml, "safe_dump", lambda *args, **kwargs: quoted)
    before = snapshot(tmp_path)
    assert "Cannot change only the name" in error_from(capsys, ["init", "Jane Doe", "--dir", "out"])
    assert snapshot(tmp_path) == before


def test_init_from_a_base_that_is_not_utf8(tmp_path, project, capsys):
    project.write_bytes("name: José\n".encode("latin-1"))
    before = snapshot(tmp_path)
    assert "not UTF-8" in error_from(capsys, ["init", "Jane Doe", "--dir", "out"])
    assert snapshot(tmp_path) == before


def test_init_refuses_a_name_that_is_not_utf8(tmp_path, capsys):
    # What Python makes of an argument holding a byte that is not UTF-8.
    assert "NAME is not valid UTF-8" in error_from(capsys, ["init", "Jane\udce9", "--dir", "out"])
    assert list(tmp_path.iterdir()) == []


def test_build_refuses_unchanged_example_details(tmp_path, capsys):
    assert cli.main(["init", "Jane Doe", "--dir", "."]) == 0
    source = tmp_path / "jane-doe-cv.yaml"
    # In other letter case, which still names the example's inbox.
    use_own_email(source, load(BASE).contact.email.upper())
    before = snapshot(tmp_path)
    capsys.readouterr()
    err = error_from(capsys, ["build", "jane-doe-cv.yaml"])
    assert "contact.email" in err
    assert "replace the example details" in err.lower()
    assert snapshot(tmp_path) == before


def test_build_after_replacing_email(tmp_path, capsys):
    assert cli.main(["init", "Jane Doe", "--dir", "."]) == 0
    use_own_email(tmp_path / "jane-doe-cv.yaml")
    capsys.readouterr()
    assert cli.main(["build", "jane-doe-cv.yaml"]) == 0
    assert "jane-doe-cv.pdf" in capsys.readouterr().out
    outputs = [f"jane-doe-cv.{suffix}" for suffix in ("html", "md", "pdf", "yaml")]
    assert sorted(p.name for p in tmp_path.iterdir()) == outputs
    assert cli.main(["build", "jane-doe-cv.yaml", "--preview", "p.png"]) == 0
    assert (tmp_path / "p.png").read_bytes().startswith(b"\x89PNG")
    assert cli.main(["build", "jane-doe-cv.yaml", "--preview", "q.PNG"]) == 0
    assert (tmp_path / "q.PNG").read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize("filename", ["jane.yml", "jane.YAML"])
def test_build_accepts_either_yaml_suffix_in_any_case(tmp_path, built, filename):
    use_own_email(Path(shutil.copy(BASE, tmp_path / filename)))
    assert cli.main(["build", filename]) == 0
    assert built == [Path(filename)]


# The spellings in other letter case rely on the default macOS file system, where they name the same file.
@pytest.mark.parametrize(
    "path",
    ["docs/../docs/cv.yaml", "docs/CV.yaml", "DOCS/cv.yaml", "link.yaml"],
)
def test_base_cv_however_named_is_built_as_itself(tmp_path, project, built, path):
    (tmp_path / "link.yaml").symlink_to(project)
    assert cli.main(["build", path]) == 0
    assert built == [project]


# With the base's outputs not yet built, so a check that only works on files that exist would fail.
@pytest.mark.parametrize(
    ("filename", "path"),
    [
        ("cv.yml", "docs/cv.yml"),
        ("CV.yml", "docs/CV.yml"),
        ("cv.yml", "DOCS/cv.yml"),
        ("cv.yml", "alias/cv.yml"),
    ],
    ids=[".yml", "other case", "folder in other case", "linked folder"],
)
def test_another_cv_never_writes_the_base_outputs(tmp_path, project, capsys, filename, path):
    use_own_email(Path(shutil.copy(BASE, project.parent / filename)))
    (tmp_path / "alias").symlink_to("docs")
    before = snapshot(tmp_path)
    assert "the base CV's" in error_from(capsys, ["build", path])
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("path", ["docs/jane.yml", "elsewhere/cv.yml"])
def test_other_names_and_folders_are_not_mistaken_for_the_base(tmp_path, project, built, path):
    (tmp_path / "elsewhere").mkdir()
    use_own_email(Path(shutil.copy(BASE, tmp_path / path)))
    assert cli.main(["build", path]) == 0
    assert built == [Path(path)]


def test_build_without_path_builds_the_base_cv(built):
    assert cli.main(["build"]) == 0
    assert built == [BASE]


def test_build_without_the_example_skips_the_safeguard(tmp_path, monkeypatch, built):
    shutil.copy(BASE, tmp_path / "jane.yaml")
    monkeypatch.setattr(cli, "EXAMPLE", tmp_path / "docs" / "cv.yaml")
    assert cli.main(["build", "jane.yaml"]) == 0
    assert built == [Path("jane.yaml")]


@pytest.mark.parametrize(
    ("text", "why"),
    [(None, "not found"), ("name: Jane\n", "contact: Field required")],
    ids=["missing file", "invalid content"],
)
def test_build_reports_expected_problems(tmp_path, capsys, text, why):
    if text is not None:
        (tmp_path / "jane.yaml").write_text(text)
    before = snapshot(tmp_path)
    err = error_from(capsys, ["build", "jane.yaml"])
    assert why in err
    assert "jane.yaml" in err
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("filename", ["jane.html", "jane.md", "jane.pdf", "jane.txt", "jane"])
def test_build_refuses_a_source_that_is_not_yaml(tmp_path, capsys, filename):
    source = Path(shutil.copy(BASE, tmp_path / filename))
    use_own_email(source)
    before = snapshot(tmp_path)
    assert ".yaml or .yml" in error_from(capsys, ["build", filename])
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("target", ["j.md", "j.html", "j.pdf", "J.MD"])
def test_build_never_writes_over_the_file_behind_its_source(tmp_path, capsys, target):
    use_own_email(Path(shutil.copy(BASE, tmp_path / target)))
    (tmp_path / "j.yaml").symlink_to(target)
    before = snapshot(tmp_path)
    assert f"same file as {target.lower()}" in error_from(capsys, ["build", "j.yaml"])
    assert snapshot(tmp_path) == before
    assert (tmp_path / "j.yaml").is_symlink()


@pytest.mark.parametrize("preview", ["other.yaml", "notes.txt", "shot", "shot.png.jpg"])
def test_preview_must_be_a_png(tmp_path, capsys, preview):
    for name in ["jane.yaml", "other.yaml"]:
        use_own_email(Path(shutil.copy(BASE, tmp_path / name)))
    (tmp_path / "notes.txt").write_text("mine")
    before = snapshot(tmp_path)
    assert "must be a .png file" in error_from(capsys, ["build", "jane.yaml", "--preview", preview])
    assert snapshot(tmp_path) == before


SOURCE_ITSELF = "that is the CV file itself"


# Spellings in other letter case or decomposed form rely on the default macOS file system, which ignores both.
@pytest.mark.parametrize(
    ("linked_to", "why"),
    [
        ("JOSÉ.YAML", SOURCE_ITSELF),
        (unicodedata.normalize("NFD", "josé.yaml"), SOURCE_ITSELF),
        ("josé.html", "this build writes josé.html there"),
        ("sub/../josé.pdf", "this build writes josé.pdf there"),
        ("JOSÉ.PDF", "this build writes josé.pdf there"),
        (unicodedata.normalize("NFD", "josé.md"), "this build writes josé.md there"),
    ],
    ids=["source, other case", "source, decomposed", "html", "pdf", "case", "decomposed"],
)
def test_png_link_to_the_source_or_an_output_is_refused(tmp_path, capsys, linked_to, why):
    use_own_email(Path(shutil.copy(BASE, tmp_path / "josé.yaml")))
    (tmp_path / "sub").mkdir()
    (tmp_path / "link.png").symlink_to(linked_to)
    before = snapshot(tmp_path)
    assert why in error_from(capsys, ["build", "josé.yaml", "--preview", "link.png"])
    assert snapshot(tmp_path) == before
    assert (tmp_path / "link.png").is_symlink()


@pytest.mark.parametrize(
    "preview",
    ["sub/../josé.png", "JOSÉ.PNG", unicodedata.normalize("NFD", "josé.png")],
    ids=["through ..", "other case", "decomposed"],
)
def test_png_preview_may_not_be_the_file_behind_the_source(tmp_path, capsys, preview):
    use_own_email(Path(shutil.copy(BASE, tmp_path / "josé.png")))
    (tmp_path / "jane.yaml").symlink_to("josé.png")
    (tmp_path / "sub").mkdir()
    before = snapshot(tmp_path)
    assert SOURCE_ITSELF in error_from(capsys, ["build", "jane.yaml", "--preview", preview])
    assert snapshot(tmp_path) == before
