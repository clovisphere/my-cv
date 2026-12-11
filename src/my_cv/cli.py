"""The `cv` command: start a new CV from a starter file, and build a CV file."""

import argparse
import sys
import unicodedata
from pathlib import Path

import yaml

from my_cv.render import THEMES, build, output_paths, same_file_key
from my_cv.schema import CVError, load

# The base CV: what `build` builds by default, and where `init` puts a new file unless told otherwise.
EXAMPLE = Path(__file__).resolve().parents[2] / "docs" / "cv.yaml"
# What `init` writes, with the person's name in place of `NAME`. Its email is a placeholder, which `build` refuses.
STARTER = Path(__file__).parent / "starter.yaml"
PLACEHOLDER_EMAIL = "you@example.com"


def _file_prefix(name: str) -> str:
    """`name` in lower case, keeping letters and digits and joining the rest with single hyphens."""
    prefix = ""
    for char in unicodedata.normalize("NFC", name).lower():
        in_word = prefix[-1:] not in ("", "-")
        # Combining marks (category M), such as Devanagari vowel signs, are part of the letter before them.
        if char.isalnum() or (in_word and unicodedata.category(char).startswith("M")):
            prefix += char
        elif in_word:
            prefix += "-"
    return prefix.removesuffix("-")


def _init(name: str, folder: Path | None) -> None:
    try:
        name.encode()
    except UnicodeEncodeError as error:
        raise CVError("NAME is not valid UTF-8 text") from error
    prefix = _file_prefix(name)
    if not prefix:
        raise CVError("NAME needs at least one letter or digit")
    # PyYAML does the quoting, so any name reads back exactly; the width stops it wrapping onto a second line.
    quoted = yaml.safe_dump(name.strip(), default_style='"', allow_unicode=True, width=float("inf")).strip()
    text = STARTER.read_text(encoding="utf-8").replace("name: NAME\n", f"name: {quoted}\n", 1)

    target = (folder or EXAMPLE.parent) / f"{prefix}-cv.yaml"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("x", encoding="utf-8") as file:
            file.write(text)
    except FileExistsError as error:
        raise CVError(f"{target} already exists, and is left as it is") from error
    print(f"Created {target}")
    print(f"Fill in the placeholders, then run: uv run cv build {target}")


def _is_base(source: Path) -> bool:
    # `samefile`, because other spellings, such as docs/CV.yaml on macOS, can name the same file.
    return source.exists() and EXAMPLE.exists() and source.samefile(EXAMPLE)


def _check_spares_base_outputs(source: Path, ats: bool, themes: tuple[str, ...]) -> None:
    base_outputs = {same_file_key(path) for path in output_paths(EXAMPLE, True, tuple(THEMES))}
    if any(same_file_key(path) in base_outputs for path in output_paths(source, ats, themes)):
        raise CVError(f"Building {source} would write over the base CV's HTML, PDF or Markdown. Rename the file.")


def _check_not_example_details(source: Path) -> None:
    email = load(source).contact.email.casefold()
    if email == PLACEHOLDER_EMAIL:
        raise CVError(f"contact.email in {source} is still the placeholder from `cv init`. Replace it with your own.")
    if EXAMPLE.is_file() and email == load(EXAMPLE).contact.email.casefold():
        raise CVError(f"contact.email in {source} is still the example's. Replace the example details with your own.")


def _build(source: Path, preview: Path | None, ats: bool, theme: str) -> None:
    themes = tuple(THEMES) if theme == "all" else (theme,)
    if preview and len(themes) > 1:
        raise CVError("--preview saves one picture, so choose one theme with --theme")
    if source.suffix.lower() not in (".yaml", ".yml"):
        raise CVError(f"{source} must end in .yaml or .yml, so that building never overwrites it")
    if _is_base(source):
        # Built by its own path, so the outputs keep their names however it was typed.
        source = EXAMPLE
    else:
        _check_spares_base_outputs(source, ats, themes)
        _check_not_example_details(source)
    print(f"Built {build(source, preview, ats, themes)}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cv", description="Build a one-page CV from a YAML file.")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="start a new CV from a starter file")
    init.add_argument("name", metavar="NAME", help="your name, as the CV should show it")
    init.add_argument("--dir", type=Path, help="where to put the file (default: the project's docs folder)")

    builder = commands.add_parser("build", help="make the HTML, PDF and Markdown beside a CV file")
    builder.add_argument("path", metavar="PATH", type=Path, nargs="?", help="the CV file (default: the base CV)")
    builder.add_argument("--preview", metavar="PNG", type=Path, help="also save a picture of the page here")
    builder.add_argument("--ats", action="store_true", help="also make a one-column PDF for job portals")
    builder.add_argument("--theme", choices=[*THEMES, "all"], default="base", help="the design (default: base)")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command and return its exit status."""
    args = _parser().parse_args(argv)
    try:
        if args.command == "init":
            _init(args.name, args.dir)
        else:
            _build(args.path or EXAMPLE, args.preview, args.ats, args.theme)
    except (CVError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0
