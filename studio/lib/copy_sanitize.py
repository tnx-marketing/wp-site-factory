"""Normalize studio copy: hyphens only, no emojis."""

from __future__ import annotations

import re

_EN_EM_DASH = str.maketrans(
    {
        "\u2013": "-",  # en dash
        "\u2014": "-",  # em dash
        "\u2212": "-",  # minus sign
    }
)

_EMOJI_RE = re.compile(
    "["
    "\U0001F1E0-\U0001F1FF"  # flags
    "\U0001F300-\U0001FAFF"  # symbols and pictographs
    "\U00002700-\U000027BF"  # dingbats
    "\U00002600-\U000026FF"  # misc symbols
    "\U0001F900-\U0001F9FF"  # supplemental symbols
    "]+",
    flags=re.UNICODE,
)


def sanitize_copy_string(text: str) -> str:
    """Replace en/em dashes with hyphens and strip emojis from copy."""
    if not text:
        return text
    text = text.translate(_EN_EM_DASH)
    text = text.replace("&ndash;", "-").replace("&mdash;", "-")
    text = _EMOJI_RE.sub("", text)
    text = re.sub(r"  +", " ", text)

    def fix_partial_quote(match: re.Match[str]) -> str:
        open_q, phrase, punct, close_q = match.groups()
        if punct == "." and len(phrase.split()) >= 8:
            return match.group(0)
        return f"{open_q}{phrase}{close_q}{punct}"

    return re.sub(r'([\u201c"])([^"\u201d\u201c]+?)([,.])([\u201d"])', fix_partial_quote, text)


def sanitize_html(html: str) -> str:
    """Apply copy rules to generated preview HTML."""
    return sanitize_copy_string(html)
