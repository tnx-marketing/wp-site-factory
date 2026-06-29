"""Factory content rules for Design Studio: regular hyphens only, no emojis."""

from __future__ import annotations

import re

# En dash, em dash, figure dash, horizontal bar, Unicode minus (marketing copy only).
_DASH_REPLACEMENTS = (
    ("\u2013", "-"),  # en dash
    ("\u2014", "-"),  # em dash
    ("\u2012", "-"),  # figure dash
    ("\u2015", "-"),  # horizontal bar
    ("\u2212", "-"),  # minus sign
    ("&ndash;", "-"),
    ("&mdash;", "-"),
)

_EMOJI_RE = re.compile(
    "["
    "\U0001F600-\U0001F64F"
    "\U0001F300-\U0001F5FF"
    "\U0001F680-\U0001F6FF"
    "\U0001F1E0-\U0001F1FF"
    "\U00002702-\U000027B0"
    "\U000024C2-\U0001F251"
    "\u2600-\u26FF"
    "\u2700-\u27BF"
    "]+",
    flags=re.UNICODE,
)

CONTENT_RULES_SUMMARY = """
Content rules (mandatory for all studio copy):
- Never use en dashes or em dashes. Use a regular hyphen `-` only.
  Example: `Bangkok-to-USA` not `Bangkok–USA` or `Bangkok—USA`.
- Never use emojis in headings, body copy, buttons, or labels.
- Use custom icons instead: Font Awesome (`<i class="fas fa-*" aria-hidden="true"></i>`) or site SVG assets from Site DNA.
- Quotation punctuation: do not put a comma or period inside closing quotes for a partial phrase.
  Wrong: `"word,"` or `"word."`  Right: `"word",` or `"word".`
"""


def normalize_dashes(text: str) -> str:
    for old, new in _DASH_REPLACEMENTS:
        text = text.replace(old, new)
    return text


def strip_emojis(text: str) -> str:
    return _EMOJI_RE.sub("", text)


def fix_quote_punctuation(text: str) -> str:
    def fix_partial_quote(match: re.Match[str]) -> str:
        open_q, phrase, punct, close_q = match.groups()
        if punct == "." and len(phrase.split()) >= 8:
            return match.group(0)
        return f"{open_q}{phrase}{close_q}{punct}"

    return re.sub(r'([\u201c"])([^"\u201d\u201c]+?)([,.])([\u201d"])', fix_partial_quote, text)


def sanitize_copy_string(text: str) -> str:
    text = normalize_dashes(text)
    text = strip_emojis(text)
    return fix_quote_punctuation(text)


def sanitize_html_copy(html: str) -> str:
    """Apply copy rules to full HTML documents (agent output, preview.html)."""
    return sanitize_copy_string(html)


def sanitize_copy_in_tree(node: dict | list | str) -> None:
    """In-place sanitization for Elementor JSON trees before MCP import."""
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(value, str):
                node[key] = sanitize_copy_string(value)
            else:
                sanitize_copy_in_tree(value)
    elif isinstance(node, list):
        for item in node:
            sanitize_copy_in_tree(item)


def _self_test() -> None:
    assert normalize_dashes("Mon–Fri — done") == "Mon-Fri - done"
    assert strip_emojis("Ship fast 🚀 today") == "Ship fast  today"
    assert fix_quote_punctuation('"word," next') == '"word", next'
    assert sanitize_copy_string("Bangkok–USA — no 🎉") == "Bangkok-USA - no "
    print("copy_rules: ok")


if __name__ == "__main__":
    _self_test()
