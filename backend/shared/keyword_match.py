"""Match a keyword as a word, not as letters inside another word.

``"contra" in "maintenance contract"`` and ``"ask" in "basket"`` are both true. A keyword here
matches only when no letter or digit touches it, so "contra" matches "Contra-Revenue" and not
"Contract". Common endings are allowed (return, returns, returned), as is a name written without
spaces (SalesReturns).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache

_ENDINGS = r"(?:'s|s|es|d|ed|ing)?"
_SEPARATOR = r"[\s_-]+"
_CAMEL_RE = re.compile(r"(?<=[a-z])(?=[A-Z])")


@lru_cache(maxsize=256)
def _pattern(keywords: tuple[str, ...]) -> re.Pattern[str]:
    phrases = []
    for keyword in sorted(set(keywords), key=lambda k: (-len(k), k)):
        parts = [re.escape(part) for part in re.split(_SEPARATOR, keyword.strip().lower()) if part]
        if parts:
            phrases.append(_SEPARATOR.join(parts))
    if not phrases:
        return re.compile(r"(?!)")
    return re.compile(rf"(?<![a-z0-9])(?:{'|'.join(phrases)}){_ENDINGS}(?![a-z0-9])")


def contains_keyword(text: str | None, keywords: Iterable[str]) -> bool:
    """Whether any keyword or phrase appears in ``text`` as whole words, in any letter case."""
    if not text:
        return False
    return _pattern(tuple(keywords)).search(_CAMEL_RE.sub(" ", text).lower()) is not None
