"""The `cv` command: start a new CV from the base one, and build a CV file."""

import argparse
import sys
import unicodedata
from pathlib import Path

import yaml

from my_cv.render import build, output_paths, same_file_key
from my_cv.schema import CVError, load, parse

# The base CV: what `init` copies and `build` builds by default.
EXAMPLE = Path(__file__).resolve().parents[2] / "docs" / "cv.yaml"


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


def _renamed_base(name: str) -> str:
    """The base CV's text with its name changed to `name`, and nothing else."""
    base = load(EXAMPLE)
    text = EXAMPLE.read_text(encoding="utf-8")
    problem = CVError(
        f"Cannot change only the name in the base CV, {EXAMPLE}. Write it there as one line, such as `name: Your Name`."
    )
    entries = yaml.compose(text, Loader=yaml.SafeLoader).value
    value = next((value for key, value in entries if key.value == "name"), None)
    if value is None:
        raise problem

    # PyYAML does the quoting, so any name reads back exactly; the width stops it wrapping onto a second line.
    quoted = yaml.safe_dump(name, default_style='"', allow_unicode=True, width=float("inf")).strip()
    start, end = value.start_mark.index, value.end_mark.index
    # A block value (`>-` or `|`) ends after its line breaks, which must stay.
    old = text[start:end]
    renamed = text[:start] + quoted + old[len(old.rstrip()) :] + text[end:]
    try:
        copy = parse(renamed, EXAMPLE)
    except CVError as error:
        raise problem from error
    # Anchors and aliases can tie the name to other values, so check what the copy really says.
    if copy.model_dump() != {**base.model_dump(), "name": name}:
        raise problem
    return renamed


def _init(name: str, folder: Path | None) -> None:
    try:
        name.encode()
    except UnicodeEncodeError as error:
        raise CVError("NAME is not valid UTF-8 text") from error
    prefix = _file_prefix(name)
    if not prefix:
        raise CVError("NAME needs at least one letter or digit")
    if not EXAMPLE.is_file():
        raise CVError(f"The base CV, {EXAMPLE}, is missing. Restore it, then run this again.")
    text = _renamed_base(name.strip())

    target = (folder or EXAMPLE.parent) / f"{prefix}-cv.yaml"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("x", encoding="utf-8") as file:
            file.write(text)
    except FileExistsError as error:
        raise CVError(f"{target} already exists, and is left as it is") from error
    print(f"Created {target}")
    print("Only the name is yours so far: replace every other detail before you build.")


def _is_base(source: Path) -> bool:
    # `samefile`, because other spellings, such as docs/CV.yaml on macOS, can name the same file.
    return source.exists() and EXAMPLE.exists() and source.samefile(EXAMPLE)


def _check_spares_base_outputs(source: Path) -> None:
    base_outputs = {same_file_key(path) for path in output_paths(EXAMPLE)}
    if any(same_file_key(path) in base_outputs for path in output_paths(source)):
        raise CVError(f"Building {source} would write over the base CV's HTML, PDF or Markdown. Rename the file.")


def _check_not_example_details(source: Path) -> None:
    if not EXAMPLE.is_file():
        return
    if load(source).contact.email.casefold() == load(EXAMPLE).contact.email.casefold():
        raise CVError(f"contact.email in {source} is still the example's. Replace the example details with your own.")


def _build(source: Path, preview: Path | None) -> None:
    if source.suffix.lower() not in (".yaml", ".yml"):
        raise CVError(f"{source} must end in .yaml or .yml, so that building never overwrites it")
    if _is_base(source):
        # Built by its own path, so the outputs keep their names however it was typed.
        source = EXAMPLE
    else:
        _check_spares_base_outputs(source)
        _check_not_example_details(source)
    print(f"Built {build(source, preview)}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cv", description="Build a one-page CV from a YAML file.")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="start a new CV from the example")
    init.add_argument("name", metavar="NAME", help="your name, as the CV should show it")
    init.add_argument("--dir", type=Path, help="where to put the file (default: the project's docs folder)")

    builder = commands.add_parser("build", help="make the HTML, PDF and Markdown beside a CV file")
    builder.add_argument("path", metavar="PATH", type=Path, nargs="?", help="the CV file (default: the base CV)")
    builder.add_argument("--preview", metavar="PNG", type=Path, help="also save a picture of the page here")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command and return its exit status."""
    args = _parser().parse_args(argv)
    try:
        if args.command == "init":
            _init(args.name, args.dir)
        else:
            _build(args.path or EXAMPLE, args.preview)
    except (CVError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0
