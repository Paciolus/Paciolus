"""Three-way match fuzzy fallback: the reference implementation the optimised engine must agree with.

Copied verbatim from ``three_way_match_engine.py`` at commit 92c21f23:
``_best_fuzzy_invoice``, ``_best_fuzzy_receipt`` and ``_match_fuzzy``. Every
other phase is imported from the engine, which item 15A did not change.
"""

from decimal import Decimal
from typing import Optional

from shared.parsing_helpers import parse_date, with_parse_memo
from three_way_match_engine import (
    Invoice,
    MatchType,
    PurchaseOrder,
    Receipt,
    ThreeWayMatch,
    ThreeWayMatchConfig,
    ThreeWayMatchResult,
    _build_match_summary,
    _collect_unmatched,
    _compute_variances,
    _match_exact_po,
    _MatchState,
    _vendor_similarity_at_least,
)


def _best_fuzzy_invoice(
    po: PurchaseOrder,
    candidates: list[Invoice],
    config: ThreeWayMatchConfig,
    taken: set[int],
) -> tuple[Optional[Invoice], float]:
    """Highest-scoring open invoice for ``po``: vendor 40% + amount 30% + date 30%."""
    best_inv, best_inv_score = None, 0.0
    for inv in candidates:
        if inv.row_number in taken:
            continue
        # A candidate below the vendor threshold can never be
        # selected (see the guard below), so skip its amount/date work.
        vendor_score = _vendor_similarity_at_least(po.vendor, inv.vendor, config.fuzzy_vendor_threshold)
        if vendor_score is None:
            continue
        amt_diff = abs(po.total_amount - inv.total_amount)
        amount_score = (
            1.0
            if amt_diff <= Decimal(str(config.amount_tolerance))
            else (float(max(Decimal("0"), Decimal("1") - amt_diff / max(abs(po.total_amount), Decimal("0.01")))))
        )
        # Date score: order_date vs invoice_date proximity
        date_score = 0.5  # default if no dates
        if po.order_date and inv.invoice_date:
            po_date = parse_date(po.order_date)
            inv_date = parse_date(inv.invoice_date)
            if po_date and inv_date:
                days = abs((inv_date - po_date).days)
                date_score = max(0.0, 1.0 - days / max(config.date_window_days, 1))

        composite = vendor_score * 0.40 + amount_score * 0.30 + date_score * 0.30
        if composite > best_inv_score and vendor_score >= config.fuzzy_vendor_threshold:
            best_inv = inv
            best_inv_score = composite
    return best_inv, best_inv_score


def _best_fuzzy_receipt(
    po: PurchaseOrder,
    candidates: list[Receipt],
    config: ThreeWayMatchConfig,
    taken: set[int],
) -> tuple[Optional[Receipt], float]:
    """Highest-scoring open receipt for ``po``: vendor 50% + quantity 50%."""
    best_rec, best_rec_score = None, 0.0
    for rec in candidates:
        if rec.row_number in taken:
            continue
        vendor_score = _vendor_similarity_at_least(po.vendor, rec.vendor, config.fuzzy_vendor_threshold)
        if vendor_score is None:
            continue
        qty_score = (
            1.0
            if abs(po.quantity - rec.quantity_received) <= config.quantity_tolerance
            else (max(0.0, 1.0 - abs(po.quantity - rec.quantity_received) / max(abs(po.quantity), 0.01)))
        )
        composite = vendor_score * 0.50 + qty_score * 0.50
        if composite > best_rec_score:
            best_rec = rec
            best_rec_score = composite
    return best_rec, best_rec_score


def _match_fuzzy(
    pos: list[PurchaseOrder],
    invoices: list[Invoice],
    receipts: list[Receipt],
    config: ThreeWayMatchConfig,
    state: _MatchState,
) -> None:
    """Phase 2: pair still-open documents by vendor, amount, date and quantity."""
    unmatched_pos_list = [po for po in pos if po.row_number not in state.po_ids]
    unmatched_inv_list = [inv for inv in invoices if inv.row_number not in state.inv_ids]
    unmatched_rec_list = [rec for rec in receipts if rec.row_number not in state.rec_ids]

    for po in unmatched_pos_list:
        if po.row_number in state.po_ids:
            continue

        best_inv, best_inv_score = _best_fuzzy_invoice(po, unmatched_inv_list, config, state.inv_ids)
        best_rec, best_rec_score = _best_fuzzy_receipt(po, unmatched_rec_list, config, state.rec_ids)

        # Apply composite threshold
        if not (best_inv and best_inv_score >= config.fuzzy_composite_threshold):
            continue
        variances = _compute_variances(
            po,
            best_inv,
            best_rec if best_rec and best_rec_score >= config.fuzzy_composite_threshold else None,
            config,
        )
        is_full = best_inv is not None and best_rec is not None and best_rec_score >= config.fuzzy_composite_threshold
        match = ThreeWayMatch(
            po=po,
            invoice=best_inv,
            receipt=best_rec if is_full else None,
            match_type=MatchType.FUZZY.value if is_full else MatchType.PARTIAL.value,
            match_confidence=best_inv_score,
            variances=variances,
        )

        state.po_ids.add(po.row_number)
        state.inv_ids.add(best_inv.row_number)
        if is_full and best_rec:
            state.rec_ids.add(best_rec.row_number)

        state.record(match, is_full, variances)


@with_parse_memo
def run_three_way_match_reference(
    pos: list[PurchaseOrder],
    invoices: list[Invoice],
    receipts: list[Receipt],
    config: Optional[ThreeWayMatchConfig] = None,
) -> ThreeWayMatchResult:
    """``run_three_way_match`` with the pre-order-15 fuzzy phase."""
    if config is None:
        config = ThreeWayMatchConfig()
    state = _MatchState(result=ThreeWayMatchResult(config=config))
    _match_exact_po(pos, invoices, receipts, config, state)
    if config.enable_fuzzy_matching:
        _match_fuzzy(pos, invoices, receipts, config, state)
    _collect_unmatched(pos, invoices, receipts, state)
    state.result.summary = _build_match_summary(pos, invoices, receipts, state.result)
    return state.result
