"""Compatibility package for readabilipy, backed by APT's python3-readability.

The upstream fetch server calls readabilipy's pure-Python extractor through
``readabilipy.simple_json.simple_json_from_html_string(html,
use_readability=False)``. The system package provides the equivalent
Readability extractor; this facade only adapts its return shape.
"""
