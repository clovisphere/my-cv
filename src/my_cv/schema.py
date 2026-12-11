"""What a CV file may contain, and how to load one."""

import re
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

MONTH_YEAR = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}"


class CVError(Exception):
    """An expected problem; its message is shown to the user."""


def _check_start(value: str) -> str:
    if not re.fullmatch(MONTH_YEAR, value):
        raise ValueError("write the date as Mon YYYY, such as Jan 2025")
    return value


def _check_end(value: str) -> str:
    if value != "Present" and not re.fullmatch(MONTH_YEAR, value):
        raise ValueError("write the date as Mon YYYY, such as Jan 2025, or Present")
    return value


def _year_to_text(value: object) -> object:
    # YAML reads an unquoted year as a number. `type` rather than `isinstance`, so true and false stay invalid.
    return str(value) if type(value) is int else value


def _check_year(value: str) -> str:
    if not re.fullmatch(r"\d{4}", value):
        raise ValueError(f"write the year as YYYY, such as 2011, not '{value}'")
    return value


def _check_url(value: str) -> str:
    if not value.startswith(("http://", "https://")):
        raise ValueError("start the URL with http:// or https://")
    return value


def _check_website(value: str) -> str:
    if "://" in value:
        raise ValueError("write the address without http:// or https://")
    return value


def _check_labels(value: object) -> object:
    # Stripping happens as the dict is built, so labels that then match would overwrite each other.
    if not isinstance(value, dict):
        return value
    seen = set()
    for label in (key.strip() for key in value if isinstance(key, str)):
        if label in seen:
            raise ValueError(f"the label '{label}' appears more than once")
        seen.add(label)
    return value


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
StartDate = Annotated[Text, AfterValidator(_check_start)]
EndDate = Annotated[Text, AfterValidator(_check_end)]
Year = Annotated[Text, BeforeValidator(_year_to_text), AfterValidator(_check_year)]
Url = Annotated[Text, AfterValidator(_check_url)]
Website = Annotated[Text, AfterValidator(_check_website)]
Skills = Annotated[dict[Text, list[Text]], BeforeValidator(_check_labels)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    @model_validator(mode="before")
    @classmethod
    def _ignore_empty_optional_keys(cls, data: object) -> object:
        # An optional key with no value (say, every entry under it commented out) means the same as no key.
        if not isinstance(data, dict):
            return data
        optional = {name for name, field in cls.model_fields.items() if not field.is_required()}
        return {key: value for key, value in data.items() if value is not None or key not in optional}


class Contact(_Model):
    """How to reach the person; the website and GitHub address have no scheme."""

    email: Text
    website: Website | None = None
    github: Website | None = None


class Role(_Model):
    """One entry in the work history."""

    title: Text
    company: Text | None = None
    start: StartDate
    end: EndDate
    highlights: list[Text] = []


class Project(_Model):
    """A project shown in the main column."""

    name: Text
    url: Url | None = None
    description: Text
    stack: list[Text] = []


class SideProject(_Model):
    """A project shown in the sidebar."""

    name: Text
    url: Url | None = None
    description: Text
    stack: list[Text] = []


class Talk(_Model):
    """A talk or workshop."""

    name: Text
    description: Text | None = None


class Education(_Model):
    """A qualification and where it was earned."""

    qualification: Text
    school: Text
    start: Year | None = None
    end: Year | None = None


class Headings(_Model):
    """The text of each section heading."""

    experience: Text = "Experience"
    projects: Text = "Selected projects"
    contact: Text = "Contact"
    strengths: Text = "Strengths"
    skills: Text = "Skills"
    side_projects: Text = "Side projects"
    talks: Text = "Talks"
    education: Text = "Education"


class CV(_Model):
    """A whole CV; lists keep the order they have in the file."""

    name: Text
    headline: Text
    summary: Text | None = None
    tagline: Text | None = None
    contact: Contact
    experience: list[Role] = []
    projects: list[Project] = []
    strengths: list[Text] = []
    skills: Skills = {}
    side_projects: list[SideProject] = []
    talks: list[Talk] = []
    education: list[Education] = []
    headings: Headings = Field(default_factory=Headings)


class _CVLoader(yaml.SafeLoader):
    """A safe loader that never silently drops a repeated key or rewrites a number."""

    def __init__(self, stream: str) -> None:
        super().__init__(stream)
        self._checked: set[yaml.MappingNode] = set()

    def flatten_mapping(self, node: yaml.MappingNode) -> None:
        # PyYAML calls this for every mapping, including inline merge (<<) sources, and rewrites the node to add
        # merged keys. So check each node once, before that: overriding a merged key is allowed.
        if node not in self._checked:
            self._checked.add(node)
            _reject_duplicate_keys(node)
        super().flatten_mapping(node)


def _is_plain_decimal(text: str) -> bool:
    return re.fullmatch(r"0|[1-9][0-9]*", text) is not None


def _reject_duplicate_keys(node: yaml.MappingNode) -> None:
    seen = set()
    for key, _ in node.value:
        if not isinstance(key, yaml.ScalarNode):
            continue
        # _construct_int turns any other "int" into its source text, which makes it the same key as that string.
        kept_as_text = key.tag == "tag:yaml.org,2002:int" and not _is_plain_decimal(key.value)
        identity = ("tag:yaml.org,2002:str" if kept_as_text else key.tag, key.value)
        if identity in seen:
            raise yaml.constructor.ConstructorError(None, None, f"duplicate key '{key.value}'", key.start_mark)
        seen.add(identity)


def _construct_int(loader: _CVLoader, node: yaml.ScalarNode) -> int | str:
    # YAML 1.1 also reads 02007, 0x7d7, 33:27 and 2_007 as numbers; keep anything but plain decimals as typed.
    text = loader.construct_scalar(node)
    return int(text) if _is_plain_decimal(text) else text


_CVLoader.add_constructor("tag:yaml.org,2002:int", _construct_int)


def _yaml_problem(error: Exception) -> str:
    if isinstance(error, RecursionError):
        return "it is nested too deeply"
    if mark := getattr(error, "problem_mark", None):
        return f"line {mark.line + 1}, column {mark.column + 1}: {error.problem}"
    if isinstance(error, (yaml.YAMLError, ValueError)):
        return str(error)
    return "a value doesn't match its !! tag"


def _field_problem(error: dict) -> str:
    if error["loc"][-1] == "[key]":
        # Pydantic gives a numeric or true/false key as if it were a list position, so don't show it.
        return f"{error['loc'][0]}: every label must be text (put quotes around it)"
    field = ""
    for part in error["loc"]:
        if isinstance(part, int):
            field += f"[{part}]"
        else:
            field += f".{part}" if field else part
    message = error["msg"].removeprefix("Value error, ")
    if error["type"] == "string_type":
        message += " (put quotes around it)"
    return f"{field}: {message}"


def load(path: Path) -> CV:
    """Read and check a CV file; raise CVError saying what to fix."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise CVError(f"{path} not found") from error
    except OSError as error:
        raise CVError(f"Cannot read {path}: {error.strerror}") from error
    except UnicodeDecodeError as error:
        raise CVError(f"{path} is not UTF-8 text") from error
    return parse(text, path)


def parse(text: str, path: Path) -> CV:
    """Check a CV file's text, naming `path` in any CVError."""
    try:
        data = yaml.load(text, Loader=_CVLoader)
    # Everything, because PyYAML lets KeyError, IndexError, AttributeError and others escape on malformed values.
    except Exception as error:
        raise CVError(f"{path} has invalid YAML: {_yaml_problem(error)}") from error

    if not isinstance(data, dict):
        raise CVError(f"{path} must contain a mapping of keys to values, such as `name: Your Name`")
    try:
        return CV.model_validate(data)
    except ValidationError as error:
        problems = "\n".join(_field_problem(problem) for problem in error.errors())
        raise CVError(f"{path} needs fixing:\n{problems}") from error
