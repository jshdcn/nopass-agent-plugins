"""Compatibility facade for the upstream markdownify API, backed by APT's
python3-html2text package.

The upstream fetch server only imports ``ATX`` and constructs
``MarkdownConverter(heading_style=ATX).convert_soup(soup)``. This module keeps
that call site unchanged while using the system-packaged HTML-to-Markdown
engine instead of a vendored PyPI wheel.
"""

from __future__ import annotations

import html2text

ATX = "atx"


class MarkdownConverter:
    def __init__(self, heading_style: str = ATX, **kwargs):
        self.heading_style = heading_style
        self._converter = html2text.HTML2Text(bodywidth=0)
        self._converter.ignore_links = False
        self._converter.ignore_images = False
        self._converter.unicode_snob = True
        self._converter.protect_links = False
        self._converter.mark_code = False

    def convert_soup(self, soup) -> str:
        return self._converter.handle(str(soup))


def markdownify(html: str, **kwargs) -> str:
    return MarkdownConverter(**kwargs).convert_soup(html)
