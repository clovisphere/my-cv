import unicodedata

import pytest

from my_cv.cli import _file_prefix


@pytest.mark.parametrize(
    ("name", "prefix"),
    [
        ("  José  O'Brien ", "josé-o-brien"),
        (unicodedata.normalize("NFD", "José"), "josé"),
        ("snake_case Name 2", "snake-case-name-2"),
        ("../../etc/x", "etc-x"),
        ("प्रिया", "प्रिया"),
        ("İlker", "İlker".lower()),
        ("a -\u0301b\u2764\ufe0f", "a-b"),
    ],
)
def test_file_prefix(name, prefix):
    # `cv init` names the new file `<prefix>-cv.yaml`.
    assert _file_prefix(name) == prefix
