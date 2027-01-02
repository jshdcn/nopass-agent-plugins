"""JSON-shaped adapter around the apt python3-readability package."""

from __future__ import annotations


def simple_json_from_html_string(
    html: str, use_readability: bool = False, content_type=None
) -> dict:
    if use_readability:
        raise NotImplementedError(
            "readability_js is handled by mcp_server_fetch.readability_js; "
            "the apt-backed adapter only implements the pure-Python path"
        )
    from readability import Document

    try:
        content = Document(html).summary(html_partial=True) or ""
    except Exception:
        content = ""
    return {
        "title": None,
        "byline": None,
        "content": content,
        "textContent": None,
        "length": len(content),
        "excerpt": None,
        "siteName": None,
    }
