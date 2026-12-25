"""Bank reconciliation matching as it was before pre-launch order 15 (items 15B and 15C).

Copied verbatim from ``bank_reconciliation.py`` at commit 92c21f23:
``match_transactions`` (renamed ``match_transactions_reference``),
``_find_split_subset`` and ``_split_match_pass``. The reference calls its own
copy of the split pass, so it stays the old behavior after both items.
"""

import math
from datetime import date
from decimal import Decimal
from typing import Optional

from bank_reconciliation import (
    _MAX_SPLIT_SET_SIZE,
    BankRecConfig,
    BankTransaction,
    LedgerTransaction,
    MatchType,
    ReconciliationMatch,
    _cent_key,
)
from shared.parsing_helpers import parse_date


def match_transactions_reference(
    bank_txns: list[BankTransaction],
    ledger_txns: list[LedgerTransaction],
    config: Optional[BankRecConfig] = None,
) -> list[ReconciliationMatch]:
    """Match bank transactions against ledger transactions.

    V1 Algorithm (Exact Matching):
    - Sort both lists by abs(amount) descending (greedy — largest first)
    - For each bank txn, find first unmatched ledger txn where:
      - Amount within tolerance
      - Dates match (within date_tolerance_days)
    - Remaining unmatched → BANK_ONLY / LEDGER_ONLY entries
    """
    if config is None:
        config = BankRecConfig()

    matches: list[ReconciliationMatch] = []
    matched_ledger_indices: set[int] = set()
    matched_bank_indices: set[int] = set()

    # Pre-parse all dates once to avoid repeated parsing in the matching loop
    bank_dates: list[Optional[date]] = [parse_date(txn.date) for txn in bank_txns]
    ledger_dates: list[Optional[date]] = [parse_date(txn.date) for txn in ledger_txns]

    # Build amount-bucketed index of ledger transactions (cent-level keys).
    # Each bucket contains ledger entries in descending abs(amount) order
    # to preserve the greedy largest-first matching behavior.
    tolerance_cents = int(math.ceil(config.amount_tolerance * 100))
    ledger_buckets: dict[int, list[tuple[int, LedgerTransaction]]] = {}
    sorted_ledger = sorted(
        enumerate(ledger_txns),
        key=lambda x: abs(x[1].amount),
        reverse=True,
    )
    # Sprint 995: keys are cents rounded half-up (quantize_monetary). round()
    # was half-to-even, so 1250.005 and 1250.015 landed two cents apart and a
    # pair exactly one cent apart fell outside a one-cent probe.
    for ledger_idx, ledger_txn in sorted_ledger:
        bucket_key = _cent_key(ledger_txn.amount)
        ledger_buckets.setdefault(bucket_key, []).append((ledger_idx, ledger_txn))

    # Sort bank transactions by absolute amount descending (greedy — largest first)
    sorted_bank = sorted(
        enumerate(bank_txns),
        key=lambda x: abs(x[1].amount),
        reverse=True,
    )

    for bank_idx, bank_txn in sorted_bank:
        bank_date = bank_dates[bank_idx]
        target_cents = _cent_key(bank_txn.amount)

        # Collect candidates from buckets within amount tolerance
        candidates: list[tuple[int, LedgerTransaction]] = []
        for probe_key in range(target_cents - tolerance_cents, target_cents + tolerance_cents + 1):
            bucket = ledger_buckets.get(probe_key)
            if bucket:
                candidates.extend(bucket)

        # Sort candidates by descending abs(amount) to preserve greedy behavior
        if len(candidates) > 1:
            candidates.sort(key=lambda x: abs(x[1].amount), reverse=True)

        for ledger_idx, ledger_txn in candidates:
            if ledger_idx in matched_ledger_indices:
                continue

            # Amount match within tolerance (exact check — bucket is approximate)
            if abs(bank_txn.amount - ledger_txn.amount) > Decimal(str(config.amount_tolerance)):
                continue

            # Date match within tolerance
            ledger_date = ledger_dates[ledger_idx]
            if config.date_tolerance_days == 0:
                # Exact date match required
                if bank_date and ledger_date and bank_date != ledger_date:
                    continue
                # If either date is None, allow match (date not required)
            else:
                if bank_date and ledger_date:
                    days_diff = abs((bank_date - ledger_date).days)
                    if days_diff > config.date_tolerance_days:
                        continue

            # Match found
            matches.append(
                ReconciliationMatch(
                    bank_txn=bank_txn,
                    ledger_txn=ledger_txn,
                    match_type=MatchType.MATCHED,
                    match_confidence=1.0,
                )
            )
            matched_bank_indices.add(bank_idx)
            matched_ledger_indices.add(ledger_idx)
            break

    # Unmatched bank transactions → BANK_ONLY
    for bank_idx, bank_txn in enumerate(bank_txns):
        if bank_idx not in matched_bank_indices:
            matches.append(
                ReconciliationMatch(
                    bank_txn=bank_txn,
                    ledger_txn=None,
                    match_type=MatchType.BANK_ONLY,
                    match_confidence=0.0,
                )
            )

    # Unmatched ledger transactions → LEDGER_ONLY
    for ledger_idx, ledger_txn in enumerate(ledger_txns):
        if ledger_idx not in matched_ledger_indices:
            matches.append(
                ReconciliationMatch(
                    bank_txn=None,
                    ledger_txn=ledger_txn,
                    match_type=MatchType.LEDGER_ONLY,
                    match_confidence=0.0,
                )
            )

    # Sprint 639: Split-match pass — one bank txn ↔ multiple ledger txns.
    _split_match_pass(matches, config)

    return matches


def _find_split_subset(
    target_amount: Decimal,
    candidates: list[tuple[int, LedgerTransaction]],
    tolerance: Decimal,
    max_size: int = _MAX_SPLIT_SET_SIZE,
) -> list[tuple[int, LedgerTransaction]] | None:
    """Find a subset of ``candidates`` summing to ``target_amount`` within tolerance.

    ``candidates`` is at most ``split_match_max_candidates`` long (Sprint
    830) -- the caller narrows and caps the pool -- so brute-force
    combinations up to ``max_size`` stay bounded. Returns None when no
    subset reconciles.
    """
    from itertools import combinations

    amounts = [c[1].amount for c in candidates]
    lo, hi = target_amount - tolerance, target_amount + tolerance
    for size in range(2, min(max_size, len(candidates)) + 1):
        for combo in combinations(range(len(candidates)), size):
            total = sum((amounts[i] for i in combo), Decimal("0"))
            if lo <= total <= hi:
                return [candidates[i] for i in combo]
    return None


def _split_match_pass(
    matches: list[ReconciliationMatch],
    config: BankRecConfig,
) -> None:
    """Convert BANK_ONLY + LEDGER_ONLY items into SPLIT matches where possible.

    Mutates ``matches`` in place. A BANK_ONLY entry converts to SPLIT
    when 2–4 LEDGER_ONLY entries sum to within ``amount_tolerance`` of
    the bank amount and fall within the bank's date window.

    Sprint 833: the per-bank-item pool is capped at
    ``config.split_match_max_candidates`` (a Paciolus convention). When the
    cap bites and no split is found, the BANK_ONLY entry is flagged
    ``split_search_limited`` -- it stays an open reconciling item, never
    cleared, and the result discloses the count.
    """
    tolerance = Decimal(str(config.amount_tolerance))
    bank_only: list[tuple[int, ReconciliationMatch]] = [
        (i, m) for i, m in enumerate(matches) if m.match_type == MatchType.BANK_ONLY
    ]
    ledger_only: list[tuple[int, ReconciliationMatch]] = [
        (i, m) for i, m in enumerate(matches) if m.match_type == MatchType.LEDGER_ONLY
    ]
    if not bank_only or not ledger_only:
        return

    ledger_date_cache: dict[int, Optional[date]] = {}
    for _idx, m in ledger_only:
        if m.ledger_txn:
            ledger_date_cache[id(m.ledger_txn)] = parse_date(m.ledger_txn.date)

    consumed_ledger_indices: set[int] = set()
    consumed_bank_indices: set[int] = set()

    for match_idx, bank_match in bank_only:
        bank_txn = bank_match.bank_txn
        if bank_txn is None:
            continue
        bank_date = parse_date(bank_txn.date)
        target = bank_txn.amount

        # Build date-filtered candidate pool.
        candidates: list[tuple[int, LedgerTransaction]] = []
        for ledger_match_idx, ledger_match in ledger_only:
            if ledger_match_idx in consumed_ledger_indices:
                continue
            ltx = ledger_match.ledger_txn
            if ltx is None:
                continue
            # Sprint 829: a split is one deposit (or one payment) recorded in
            # pieces, so every piece has the bank amount's sign. Mixed signs let
            # a $1,000 deposit "reconcile" against +$1,500 and a −$500 cheque.
            if target == 0 or (ltx.amount > 0) != (target > 0) or ltx.amount == 0:
                continue
            # Sprint 829: a zero date tolerance means the same date, as in the
            # one-to-one pass — it was skipping the date filter altogether, so
            # splits paired rows from any day of the period.
            if bank_date:
                ldate = ledger_date_cache.get(id(ltx))
                if ldate and abs((bank_date - ldate).days) > config.date_tolerance_days:
                    continue
            # Sprint 833 (lossless): every piece has the bank amount's sign,
            # so no single piece can exceed the bank amount plus tolerance.
            if abs(ltx.amount) > abs(target) + tolerance:
                continue
            candidates.append((ledger_match_idx, ltx))

        if len(candidates) < 2:
            continue

        limited = False
        cap = config.split_match_max_candidates
        if len(candidates) > cap:
            # Nearest-dated first (undated last), then larger pieces, then
            # ledger order -- deterministic for a given input.
            def _rank(pair: tuple[int, LedgerTransaction], _bank_date: Optional[date] = bank_date) -> tuple:
                ldate = ledger_date_cache.get(id(pair[1]))
                distance = abs((_bank_date - ldate).days) if (_bank_date and ldate) else 10**9
                return (distance, -abs(pair[1].amount), pair[0])

            candidates = sorted(candidates, key=_rank)[:cap]
            limited = True

        subset = _find_split_subset(target, candidates, tolerance)
        if subset is None:
            if limited:
                bank_match.split_search_limited = True
            continue

        # Apply: bank_only entry becomes SPLIT; ledger_only siblings removed.
        bank_match.match_type = MatchType.SPLIT
        bank_match.match_confidence = 0.85
        bank_match.ledger_txns = [pair[1] for pair in subset]
        bank_match.ledger_txn = subset[0][1]  # keep first for legacy consumers
        for ledger_match_idx, _ledger_txn in subset:
            consumed_ledger_indices.add(ledger_match_idx)
        consumed_bank_indices.add(match_idx)

    # Remove consumed ledger_only rows (in reverse order so indices stay valid).
    for idx in sorted(consumed_ledger_indices, reverse=True):
        del matches[idx]
