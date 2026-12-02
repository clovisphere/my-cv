import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import unquote

import pytest

from my_cv.render import render
from my_cv.schema import CV

MINIMAL = {"name": "Jane Doe", "headline": "Tester", "contact": {"email": "jane@example.test"}}


class Icons(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_head = False
        self.icons = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "head":
            self.in_head = True
        if tag == "link" and attrs.get("rel") == "icon":
            self.icons.append((self.in_head, attrs))

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False


@pytest.mark.parametrize(
    ("name", "initials"),
    [
        ("Jane Mary Doe", "JD"),
        ("prince", "P"),
        ("éva o'brien", "ÉO"),
        ('<Bob> & "Co"', "BC"),
        ("2Pac Shakur", "2S"),
        ("!!! ...", ""),
    ],
)
def test_favicon(name, initials):
    parser = Icons()
    parser.feed(render(CV.model_validate({**MINIMAL, "name": name})))
    assert len(parser.icons) == 1
    in_head, attrs = parser.icons[0]
    assert in_head
    assert attrs["type"] == "image/svg+xml"
    href = attrs["href"]
    assert href.startswith("data:image/svg+xml,")
    svg = ET.fromstring(unquote(href.removeprefix("data:image/svg+xml,")))
    assert "".join(svg.itertext()) == initials


def test_title_is_name():
    html = render(CV.model_validate({**MINIMAL, "name": "Ann & Bo"}))
    assert "<title>Ann &amp; Bo · CV</title>" in html
