"""What a person runs: `uv run cv` and `make build`, each as its own process."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs" / "cv.yaml"
# What a build of another CV must leave alone.
THEMED = [
    f"cv{theme}.{kind}"
    for theme in ("", ".terminal", ".poster", ".bento", ".neo-brutalist")
    for kind in ("html", "pdf", "png")
]
TRACKED = [ROOT / "docs" / name for name in ("cv.yaml", "cv.md", "cv.ats.pdf", *THEMED)]
# Settings an outer `make` passes down (`make test LEVEL=e2e` passes LEVEL), which would change the inner one.
MAKE_SETTINGS = ["MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES", "CV", "PREVIEW", "ATS", "LEVEL", "ARGS", "THEMES"]


def tool(name):
    path = shutil.which(name)
    assert path, f"{name} is not on PATH; these tests run it as a person would"
    return path


def run(*args, env=None):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, env=env)


def cv(*args):
    return run(tool("uv"), "run", "--locked", "cv", *args)


def assert_fails_with(result, message):
    assert result.returncode != 0, result.stdout
    assert message in result.stderr
    assert "Traceback" not in result.stderr


def new_cv(folder):
    """`cv init` into `folder`, then the email edited as a person would; returns the file."""
    created = cv("init", "Jane Doe", "--dir", str(folder))
    assert created.returncode == 0, created.stderr
    source = folder / "jane-doe-cv.yaml"
    assert str(source) in created.stdout
    text = source.read_text(encoding="utf-8")
    email = yaml.safe_load(text)["contact"]["email"]
    source.write_text(text.replace(email, "jane@example.test"), encoding="utf-8")
    return source


def digests():
    return {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in TRACKED}


@pytest.fixture
def folder(tmp_path):
    # A space in the path, which must stay one argument all the way through.
    folder = tmp_path / "my cvs"
    folder.mkdir()
    return folder


def test_init_edit_build(folder):
    source = new_cv(folder)
    built = cv("build", str(source))
    assert built.returncode == 0, built.stderr
    assert str(source.with_suffix(".pdf")) in built.stdout
    for suffix in (".html", ".pdf", ".md"):
        assert source.with_suffix(suffix).stat().st_size > 0, suffix
    assert len(PdfReader(source.with_suffix(".pdf")).pages) == 1
    assert "jane@example.test" in source.with_suffix(".md").read_text(encoding="utf-8")


def test_build_with_ats_adds_a_one_column_pdf(folder):
    source = new_cv(folder)
    built = cv("build", str(source), "--ats")
    assert built.returncode == 0, built.stderr
    assert len(PdfReader(source.with_suffix(".ats.pdf")).pages) == 1


def test_build_with_a_theme_writes_that_design(folder):
    source = new_cv(folder)
    built = cv("build", str(source), "--theme", "terminal")
    assert built.returncode == 0, built.stderr
    assert len(PdfReader(source.with_suffix(".terminal.pdf")).pages) == 1


def test_build_of_the_unedited_starter_fails(folder):
    created = cv("init", "Jane Doe", "--dir", str(folder))
    assert created.returncode == 0, created.stderr
    assert_fails_with(cv("build", str(folder / "jane-doe-cv.yaml")), "placeholder")
    assert [p.name for p in folder.iterdir()] == ["jane-doe-cv.yaml"]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (None, "not found"),
        ("name: [", "invalid YAML"),
        (
            "name: Jane Doe\nheadline: Tester\ncontact: {email: jane@example.test}\nstrengths:\n"
            + "".join(f"  - Strength {i}\n" for i in range(150)),
            "Cut or shorten content in: sidebar",
        ),
    ],
    ids=["missing file", "invalid YAML", "overflowing content"],
)
def test_build_failure_is_a_message(folder, text, message):
    source = folder / "jane.yaml"
    if text is not None:
        source.write_text(text, encoding="utf-8")
    result = cv("build", str(source))
    assert_fails_with(result, message)
    assert result.stderr.startswith("Error: ")
    assert sorted(p.name for p in folder.iterdir()) == ([] if text is None else ["jane.yaml"])


def test_make_build_of_another_cv_leaves_the_base_alone(folder):
    source = new_cv(folder)
    preview = folder / "look here.png"
    env = {key: value for key, value in os.environ.items() if key not in MAKE_SETTINGS}
    before = digests()
    result = run(tool("make"), "build", f"CV={source}", f"PREVIEW={preview}", env=env)
    assert result.returncode == 0, result.stderr
    assert digests() == before
    assert preview.read_bytes().startswith(b"\x89PNG")
    assert len(PdfReader(source.with_suffix(".pdf")).pages) == 1
    assert sorted(p.name for p in folder.iterdir()) == [
        "jane-doe-cv.html",
        "jane-doe-cv.md",
        "jane-doe-cv.pdf",
        "jane-doe-cv.yaml",
        "look here.png",
    ]


def test_make_build_of_several_themes_names_each_preview(folder):
    source = new_cv(folder)
    preview = folder / "look.png"
    env = {key: value for key, value in os.environ.items() if key not in MAKE_SETTINGS}
    before = digests()
    result = run(tool("make"), "build", f"CV={source}", f"PREVIEW={preview}", "THEMES=base terminal", env=env)
    assert result.returncode == 0, result.stderr
    assert digests() == before
    assert source.with_suffix(".pdf").is_file()
    assert source.with_suffix(".terminal.pdf").is_file()
    assert preview.read_bytes().startswith(b"\x89PNG")
    assert (folder / "look.terminal.png").read_bytes() != preview.read_bytes()
