"""
Threshold-gated string similarity (Sprint 815).

The fuzzy loops in AP vendor-variation, payroll address matching and the
three-way-match fallback compare every pair of names — quadratic — and only
use ``SequenceMatcher.ratio()`` when it clears a threshold. ``ratio()`` is the
expensive call. ``real_quick_ratio()`` and ``quick_ratio()`` are documented
upper bounds on it, so a pair that fails either bound cannot pass; checking
them first changes no result. Measured on 2,000 vendors: 88.1s → 14.2s, the
same 670 hits.

Argument order is preserved deliberately: ``ratio()`` is not symmetric, and
swapping ``a`` and ``b`` changed the hit count (668 vs 670) in that measurement.
"""

import bisect
import math
from collections import Counter
from collections.abc import Iterator
from difflib import SequenceMatcher
from typing import Optional

import numpy as np


def similarity_at_least(a: str, b: str, threshold: float) -> Optional[float]:
    """Return ``SequenceMatcher(None, a, b).ratio()`` if it is >= ``threshold``, else None."""
    matcher = SequenceMatcher(None, a, b)
    if matcher.real_quick_ratio() < threshold or matcher.quick_ratio() < threshold:
        return None
    ratio = matcher.ratio()
    return ratio if ratio >= threshold else None


# ---------------------------------------------------------------------------
# Lossless candidate index (pre-launch order 15)
# ---------------------------------------------------------------------------
#
# ``similarity_at_least(a, b, t)`` returns None unless BOTH of its guards pass:
#
#   real_quick_ratio:  2.0 * min(len(a), len(b)) / (len(a) + len(b)) >= t
#   quick_ratio:       2.0 * I / (len(a) + len(b)) >= t
#
# where I is the size of the multiset intersection of the two strings'
# characters (difflib computes exactly that). Both guards are symmetric in a
# and b. So a pair that fails either guard, in either argument order, can never
# be returned, and an index may skip it without changing any result. The index
# below proposes a superset of the pairs that pass both guards and nothing it
# skips could pass them; callers still call ``similarity_at_least`` with their
# own argument order on every proposed pair, so the directional ratio, the
# threshold and the result are exactly as before.
#
# How the superset is found (the "prefix filter" of set-similarity joins):
# write each string as the set of tokens (c, k) for its k-th occurrence of the
# character c; the multiset intersection I is then the size of the token-set
# intersection. Order all tokens by one fixed global order. If two token sets
# X and Y share at least alpha tokens, then the first |X| - alpha + 1 tokens of
# X and the first |Y| - alpha + 1 tokens of Y have a token in common (otherwise
# X would hold at least |X| - alpha + 1 tokens outside Y, leaving at most
# alpha - 1 shared). For a string of length l, every partner that passes the
# length guard has length >= l_min(l), so the quick_ratio guard needs
# I >= t * (l + l_min) / 2; ``_min_overlap`` takes the ceiling of that bound
# lowered by 1e-6, which is below the float rounding of the guard itself, so
# the bound it uses is never above the true minimum. A shorter required
# overlap only lengthens the prefix, which can only add candidates.


def _length_guard(la: int, lb: int, threshold: float) -> bool:
    """difflib's ``real_quick_ratio`` guard, computed exactly as difflib computes it."""
    length = la + lb
    ratio = 2.0 * min(la, lb) / length if length else 1.0
    return not ratio < threshold


# Characters beyond this many distinct ones share one count column. Summing
# counts in a shared column can only raise min(count_a, count_b) totals, so the
# overlap the index computes stays an upper bound on difflib's (pruning stays
# lossless); it only keeps the count matrix small for unusual alphabets.
_MAX_COLUMNS = 160


class SimilarityCandidateIndex:
    """Proposes every indexed string that could reach ``threshold`` against a query.

    ``candidates(query)`` returns ascending ids (positions in ``strings``) of a
    superset of the strings ``s`` for which ``similarity_at_least(query, s, t)``
    or ``similarity_at_least(s, query, t)`` can return a value: every string it
    leaves out fails one of the two guards above in both argument orders.
    Callers must still call ``similarity_at_least`` on each proposed string.

    Two ways to gather the pool that the guards are then checked on, both
    supersets of the strings that can pass: every string whose length passes
    the length guard (strings are stored sorted by length, so that is one
    slice), or, when it is smaller, the strings sharing a prefix token with the
    query (the prefix filter described above).
    """

    def __init__(self, strings: list[str], threshold: float) -> None:
        self.strings = list(strings)
        self.threshold = threshold
        # threshold <= 0 (or NaN): the guards prune nothing, so propose everything.
        self._unpruned = not (threshold > 0)
        n = len(self.strings)
        self._empty_ids = [i for i in range(n) if not self.strings[i]]
        self._min_len_cache: dict[int, Optional[int]] = {}
        self._max_len_cache: dict[int, int] = {}
        if self._unpruned or n == 0:
            return
        counts = [Counter(s) for s in self.strings]
        # Stored order: by length, then id. ``_ids[pos]`` is the caller's id.
        order = sorted(range(n), key=lambda i: (len(self.strings[i]), i))
        self._ids = np.asarray(order, dtype=np.int64)
        self._pos_of = np.empty(n, dtype=np.int64)
        self._pos_of[self._ids] = np.arange(n, dtype=np.int64)
        self._lengths = np.asarray([len(self.strings[i]) for i in order], dtype=np.int64)
        self._max_length = int(self._lengths[-1])
        char_freq: Counter = Counter()
        for c in counts:
            char_freq.update(c.keys())
        ordered_chars = sorted(char_freq, key=lambda ch: (-char_freq[ch], ch))
        self._column = {ch: min(k, _MAX_COLUMNS) for k, ch in enumerate(ordered_chars)}
        width = min(len(ordered_chars), _MAX_COLUMNS + 1) or 1
        matrix = np.zeros((n, width), dtype=np.int64)
        for pos, i in enumerate(order):
            row = matrix[pos]
            for ch, m in counts[i].items():
                row[self._column[ch]] += m
        # One contiguous count array per character column, so a query only
        # touches the columns of its own characters (a column the query lacks
        # adds min(count, 0) = 0 to the overlap).
        self._columns = np.ascontiguousarray(matrix.T.astype(np.int32))
        # Global token order for the prefix filter: rarest first (any fixed
        # order is correct; rare first keeps the prefixes short and selective).
        freq: Counter = Counter()
        for c in counts:
            for ch, m in c.items():
                for k in range(1, m + 1):
                    freq[(ch, k)] += 1
        self._freq = freq
        postings: dict[tuple[str, int], list[int]] = {}
        always: list[int] = []  # positions whose prefix is every token (required overlap <= 0)
        for pos, i in enumerate(order):
            prefix = self._prefix(counts[i], len(self.strings[i]))
            if prefix is None:
                always.append(pos)
                continue
            for token in prefix:
                postings.setdefault(token, []).append(pos)
        self._postings = {tok: np.asarray(p, dtype=np.int64) for tok, p in postings.items()}
        self._always = np.asarray(always, dtype=np.int64)

    def _min_partner_length(self, length: int) -> Optional[int]:
        """Smallest partner length (<= ``length``) that passes the length guard; None if none can."""
        if length not in self._min_len_cache:
            found: Optional[int] = None
            # The guard's ratio grows with the partner length up to ``length``.
            lo, hi = 0, length
            if _length_guard(length, hi, self.threshold):
                while lo < hi:
                    mid = (lo + hi) // 2
                    if _length_guard(length, mid, self.threshold):
                        hi = mid
                    else:
                        lo = mid + 1
                found = lo
            self._min_len_cache[length] = found
        return self._min_len_cache[length]

    def _max_partner_length(self, length: int) -> int:
        """Largest stored partner length (>= ``length``) that passes the length guard."""
        if length not in self._max_len_cache:
            # Above ``length`` the guard's ratio falls as the partner grows.
            lo, hi = length, max(length, self._max_length)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if _length_guard(length, mid, self.threshold):
                    lo = mid
                else:
                    hi = mid - 1
            self._max_len_cache[length] = lo
        return self._max_len_cache[length]

    def _min_overlap(self, length: int) -> Optional[int]:
        partner = self._min_partner_length(length)
        if partner is None:
            return None
        return math.ceil(self.threshold * (length + partner) / 2.0 - 1e-6)

    def _prefix(self, counts: Counter, length: int) -> Optional[list[tuple[str, int]]]:
        """The first ``length - alpha + 1`` tokens; [] if nothing can pass; None if every string must be tried."""
        alpha = self._min_overlap(length)
        if alpha is None:
            return []
        if alpha <= 0:
            return None
        tokens = [(ch, k) for ch, n in counts.items() for k in range(1, n + 1)]
        tokens.sort(key=lambda tok: (self._freq.get(tok, 0), tok))
        return tokens[: length - alpha + 1]

    def candidates(self, query: str) -> list[int]:
        """Ascending ids of every indexed string that could pass both guards against ``query``."""
        return sorted(i for i, _ in self.candidates_with_bounds(query))

    def candidates_with_bounds(self, query: str) -> list[tuple[int, float]]:
        """``candidates`` with an upper bound on ``SequenceMatcher.ratio()`` for each, in either order.

        The bound is the smaller of the two guard values, computed as difflib
        computes them (exact, or larger when characters share the overflow
        column). ``ratio()`` counts matched characters, which are a common
        subsequence and so never more than the multiset intersection, so it is
        never above the bound. Order: as stored (by length), not by id.
        """
        q_len = len(query)
        n = len(self.strings)
        if self._unpruned:
            return [(i, 1.0) for i in range(n)]
        if q_len == 0 or n == 0:
            # Only an empty partner passes the length guard (2*0/(0+n) = 0 < t);
            # two empty strings score 1.0.
            if q_len == 0 and _length_guard(0, 0, self.threshold):
                return [(i, 1.0) for i in self._empty_ids]
            return []
        min_len = self._min_partner_length(q_len)
        if min_len is None:
            return []
        max_len = self._max_partner_length(q_len)
        lo = int(np.searchsorted(self._lengths, min_len, side="left"))
        hi = int(np.searchsorted(self._lengths, max_len, side="right"))
        if lo >= hi:
            return []
        q_counts = Counter(query)
        prefix = self._prefix(q_counts, q_len)
        pool: Optional[np.ndarray] = None
        if prefix is not None:
            parts = [self._postings[tok] for tok in prefix if tok in self._postings]
            if self._always.size:
                parts.append(self._always)
            if not parts:
                return []
            if sum(len(p) for p in parts) * 4 < hi - lo:
                pool = np.unique(np.concatenate(parts))
                pool = pool[(pool >= lo) & (pool < hi)]
                if pool.size == 0:
                    return []
        if pool is None:
            lengths = self._lengths[lo:hi]
        else:
            lengths = self._lengths[pool]
        total = (lengths + q_len).astype(np.float64)
        # Length guard, exactly as difflib computes it (the slice bounds came
        # from the same guard; this re-check costs little and keeps it exact).
        length_ratio = 2.0 * np.minimum(lengths, q_len) / total
        keep = ~(length_ratio < self.threshold)
        # quick_ratio guard on an overlap that is exact, or an upper bound when
        # characters share the overflow column.
        q_cols: Counter = Counter()
        for ch, m in q_counts.items():
            col = self._column.get(ch)
            if col is not None:
                q_cols[col] += m
        overlap = np.zeros(lengths.shape[0], dtype=np.int64)
        for col, m in q_cols.items():
            column = self._columns[col, lo:hi] if pool is None else self._columns[col, pool]
            overlap += np.minimum(column, m)
        quick = 2.0 * overlap / total
        keep &= ~(quick < self.threshold)
        hits = np.flatnonzero(keep)
        positions = hits + lo if pool is None else pool[hits]
        bounds = np.minimum(length_ratio, quick)[hits]
        return list(zip(self._ids[positions].tolist(), bounds.tolist()))


def pairs_that_flag(values: list[str], threshold: float) -> Iterator[tuple[int, int, float]]:
    """The similar pairs a "flag both members' rows" loop acts on, in the order it met them.

    The AP vendor-variation and payroll address tests walked every pair
    ``i < j`` of a sorted list in (i, j) order, called
    ``similarity_at_least(values[i], values[j], threshold)`` and, on a hit,
    flagged every row of both members not yet flagged. A member's rows are
    all flagged at its first hit, so a hit whose two members both had an
    earlier hit flags nothing. This yields ``(i, j, ratio)`` in (i, j) order
    for every hit with at least one member that had no earlier hit, which is
    every hit that flags a row; a caller running the same flag loop on these
    produces the same flags, issues and order as the full walk.

    Pre-launch order 15 (item 15D). Lossless rules:
    - candidates come from ``SimilarityCandidateIndex``: a value it leaves out
      fails one of ``similarity_at_least``'s guards, so the pair is no hit;
    - equal values are grouped and the directional ratio is computed once per
      (value of i, value of j) pair, always as (values[i], values[j]);
    - a member that already had a hit is skipped as the partner of a member
      that also had one (both settled: the hit would flag nothing).
    """
    n = len(values)
    distinct: dict[str, int] = {}
    vid = [distinct.setdefault(v, len(distinct)) for v in values]
    strings = list(distinct)
    members: list[list[int]] = [[] for _ in strings]
    for i, v in enumerate(vid):
        members[v].append(i)  # ascending
    unsettled: list[list[int]] = [list(m) for m in members]
    settled = [False] * n
    open_count = n
    index = SimilarityCandidateIndex(strings, threshold)
    candidates: dict[int, list[int]] = {}
    live: dict[int, list[int]] = {}
    ratios: dict[tuple[int, int], Optional[float]] = {}

    def ratio(v: int, u: int) -> Optional[float]:
        key = (v, u)
        if key not in ratios:
            ratios[key] = similarity_at_least(strings[v], strings[u], threshold)
        return ratios[key]

    def settle(x: int) -> None:
        nonlocal open_count
        if settled[x]:
            return
        settled[x] = True
        open_count -= 1
        lst = unsettled[vid[x]]
        del lst[bisect.bisect_left(lst, x)]

    for i in range(n):
        if open_count == 0:
            return  # every member has had a hit: no later hit can flag anything
        v = vid[i]
        if v not in candidates:
            candidates[v] = index.candidates(strings[v])
            live[v] = list(candidates[v])
        start = i + 1
        if not settled[i]:
            # i's first hit, partner settled or not: the earliest passing j > i.
            heads = []
            for u in candidates[v]:
                k = bisect.bisect_right(members[u], i)
                if k < len(members[u]):
                    heads.append((members[u][k], u))
            heads.sort()
            first: Optional[tuple[int, float]] = None
            for j, u in heads:
                r = ratio(v, u)
                if r is not None:
                    first = (j, r)
                    break
            if first is None:
                continue  # no hit in this row at all
            yield i, first[0], first[1]
            settle(i)
            settle(first[0])
            start = first[0] + 1
        # The rest of the row: only partners without a hit yet can flag rows.
        still_live = [u for u in live[v] if unsettled[u]]
        live[v] = still_live
        row: list[tuple[int, float]] = []
        for u in still_live:
            lst = unsettled[u]
            k = bisect.bisect_left(lst, start)
            if k < len(lst):
                r = ratio(v, u)
                if r is not None:
                    row.extend((j, r) for j in lst[k:])
        row.sort(key=lambda jr: jr[0])
        for j, r in row:
            yield i, j, r
            settle(j)
