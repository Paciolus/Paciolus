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


# No other English word contains these, so they also match in a name written as one run of capitals
# (SUSPENSEACCT), where the ends of the words cannot be seen.
_UNMISTAKABLE = frozenset({"suspense", "intercompany", "writeoff"})


@lru_cache(maxsize=1024)
def _one_word(keyword: str) -> re.Pattern[str]:
    start = r"(?<![a-z])" if keyword[0].isalpha() else ""
    end = r"(?:'s|s|es|d|ed|ings?|ly)?(?![a-z])" if keyword[-1].isalpha() else ""
    return re.compile(f"{start}{re.escape(keyword)}{end}")


def word_in(text: str | None, keyword: str) -> bool:
    """Whether this one keyword is in ``text`` as a word, its separators exactly as written.

    ``contains_keyword`` reads "write-off" and "write off" as one phrase. A list that adds up the
    weight of each keyword found holds both spellings, and must count only the one in the name.
    """
    if not text:
        return False
    lower = text.lower()
    keyword = keyword.strip().lower()
    if not keyword or keyword not in lower:
        return False
    if keyword in _UNMISTAKABLE:
        return True
    pattern = _one_word(keyword)
    return pattern.search(lower) is not None or pattern.search(_CAMEL_RE.sub(" ", text).lower()) is not None


def any_word_in(text: str | None, keywords: Iterable[str]) -> bool:
    """Whether any of ``keywords`` is in ``text`` by the rule of ``word_in``."""
    return any(word_in(text, keyword) for keyword in keywords)
