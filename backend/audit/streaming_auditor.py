"""Memory-efficient streaming auditor that processes trial balances in chunks.

The ``StreamingAuditor`` class accumulates per-account balances across
arbitrarily many DataFrame chunks, discovers column mappings on the first
chunk, and exposes detection methods that delegate to the pure functions
in ``audit.anomaly_rules``.  It is the stateful backbone of both the
single-sheet and multi-sheet audit pipelines.
"""

from __future__ import annotations

import gc
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Optional

import numpy as np
import pandas as pd

from account_classifier import AccountClassifier, create_classifier
from audit.anomaly_rules import (
    detect_abnormal_balances_streaming,
)
from audit.anomaly_rules import (
    detect_concentration_risk as _detect_concentration_risk,
)
from audit.anomaly_rules import (
    detect_equity_signals as _detect_equity_signals,
)
from audit.anomaly_rules import (
    detect_expense_concentration as _detect_expense_concentration,
)
from audit.anomaly_rules import (
    detect_intercompany_imbalances as _detect_intercompany_imbalances,
)
from audit.anomaly_rules import (
    detect_related_party_accounts as _detect_related_party_accounts,
)
from audit.anomaly_rules import (
    detect_revenue_concentration as _detect_revenue_concentration,
)
from audit.anomaly_rules import (
    detect_rounding_anomalies as _detect_rounding_anomalies,
)
from audit.anomaly_rules import (
    detect_suspense_accounts as _detect_suspense_accounts,
)
from audit.classification import (
    build_display_name,
    resolve_category,
    resolve_csv_type,
    validate_balance_sheet_equation,
)
from classification_rules import (
    ROUND_NUMBER_TIER1_SUPPRESS,
    AccountCategory,
)
from column_detector import ColumnDetectionResult, ColumnMapping, detect_columns
from ratio_engine import CategoryTotals, extract_category_totals, summarize_unlabeled_debt
from security_utils import DEFAULT_CHUNK_SIZE, log_secure_operation
from shared.file_reading import NOTES_ATTR, UnreadableCells
from shared.intake_utils import (
    SUBTOTAL_ROWS_REPORTED,
    TOTALS_ROW_WINDOW,
    SubtotalDetector,
    account_identifier_columns,
    is_labelled_totals_row_candidate,
    is_subtotal_label,
    is_total_label,
    is_totals_row_candidate,
    select_totals_row,
    subtotal_id_columns,
    subtotal_row_entry,
    subtotal_row_label,
    totals_row_matches_sums,
)
from shared.monetary import BALANCE_TOLERANCE, quantize_monetary
from shared.parsing_helpers import is_unreadable_amount, parse_amount


def _detect_currency_column(columns: list[str]) -> Optional[str]:
    """A currency column in the file, if any."""
    from currency_engine import detect_currency_column

    return detect_currency_column(columns)


def _text(column: "pd.Series") -> "pd.Series":
    """A column as stripped text, a missing cell as "".

    Under pandas 3 ``astype(str)`` keeps a missing cell as NaN (a
    float), so a blank Account Name next to an account number, or a trailing
    empty row, raised AttributeError on ``.lower()`` and the analysis 500ed.
    """
    return column.astype(object).where(column.notna(), "").astype(str).str.strip()


@dataclass
class AccountKeyState:
    """The account keys of one-number-several-names accounts, shareable.

    A multi-sheet audit hands one instance to every sheet's auditor, so the same number and name
    get the same key on every sheet (they consolidate) and a different name under a number already
    used on an earlier sheet gets the next suffix (it stays a separate account).
    """

    code_names: dict[str, list[str]] = field(default_factory=dict)
    pair_keys: dict[tuple[str, str], str] = field(default_factory=dict)
    used_keys: set[str] = field(default_factory=set)


class StreamingAuditor:
    """Memory-efficient streaming auditor that processes trial balances in chunks."""

    def __init__(
        self,
        materiality_threshold: float = 0.0,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        progress_callback: Optional[Callable[[int, str], None]] = None,
        classifier: Optional[AccountClassifier] = None,
        column_mapping: Optional[ColumnMapping] = None,
        account_keys: Optional[AccountKeyState] = None,
    ):
        self.materiality_threshold = materiality_threshold
        self.chunk_size = chunk_size
        self.progress_callback = progress_callback

        # Weighted heuristic classifier (Day 9)
        self.classifier = classifier or create_classifier()

        # User-provided column mapping (Day 9.2 - Zero-Storage: session-only)
        self.user_column_mapping = column_mapping

        # Per-chunk sums — Decimal for monetary precision
        self._debit_chunks: list[Decimal] = []
        self._credit_chunks: list[Decimal] = []
        self.total_rows = 0

        # Track missing field counts for data quality scoring
        self.missing_names_count = 0
        self.missing_balances_count = 0
        # The names seen under each account number, in order,
        # the key each (number, name) pair is analysed under, and every key handed out.
        # A multi-sheet audit passes one shared state to every sheet.
        keys = account_keys or AccountKeyState()
        self._code_names: dict[str, list[str]] = keys.code_names
        self._pair_keys: dict[tuple[str, str], str] = keys.pair_keys
        self._used_keys: set[str] = keys.used_keys

        # How the file was read (from the reader), and the amounts that could not be
        self._file_notes: list[str] = []
        self._unreadable = UnreadableCells()

        # Totals-row exclusion counter (see process_chunk)
        self.totals_rows_excluded = 0
        # The labels of excluded TOTAL / Grand Total rows, and
        # the positions of held rows that carry such a label.
        self.totals_row_labels: list[str] = []
        self._labelled_held: set[int] = set()
        # Subtotal rows that restate the detail rows above them
        # are left out of every total; counted, and the first SUBTOTAL_ROWS_REPORTED named.
        self._subtotals = SubtotalDetector()
        self.subtotal_rows_excluded = 0
        self.subtotal_rows: list[dict[str, str]] = []

        # Per-account aggregation for abnormal balance detection (read via the
        # ``account_balances`` property, which finishes ingestion first)
        self._account_balances: dict[str, dict[str, Decimal]] = {}

        # Totals-row candidates held back until the file's last
        # rows are known — (position in file, row, debit, credit)
        self._held_rows: list[tuple[int, pd.DataFrame, pd.Series, pd.Series]] = []
        self._rows_seen = 0

        # Column mapping (discovered from first chunk or user-provided)
        self.debit_col: Optional[str] = None
        self.credit_col: Optional[str] = None
        self.account_col: Optional[str] = None
        self.columns_discovered = False

        # Supplementary column detection
        self.account_type_col: Optional[str] = None
        self.account_name_col: Optional[str] = None
        # The currency column, if the file has one, and each account's currencies.
        self.currency_col: Optional[str] = None
        self.provided_account_currencies: dict[str, set[str]] = {}

        # Provided account types and names from CSV columns
        self.provided_account_types: dict[str, str] = {}
        self.provided_account_names: dict[str, str] = {}
        # Provided account subtypes from CSV "subtype" column
        self.provided_account_subtypes: dict[str, str] = {}

        # Column detection result (Day 9.2)
        self.column_detection: Optional[ColumnDetectionResult] = None

        # Compatibility attributes
        self._CSV_TYPE_MAP = None  # resolved via audit.classification
        self._CSV_TYPE_SUFFIXES = None
        self._csv_type_log_count: int = 0
        self._ROUNDING_TIER1_KEYWORDS: list[str] = ROUND_NUMBER_TIER1_SUPPRESS
        self._ROUNDING_TIER1_CATEGORIES: set[str] = set()
        self._ROUNDING_TIER3_KEYWORDS: list[str] = [
            "suspense",
            "clearing",
            "miscellaneous",
            "sundry",
            "unallocated",
            "unclassified",
        ]

    def _report_progress(self, rows: int, message: str) -> None:
        """Report progress via callback if available."""
        if self.progress_callback:
            self.progress_callback(rows, message)

    def _discover_columns(self, df: pd.DataFrame) -> bool:
        """Discover and cache column mappings from the first chunk. Returns True if found."""
        if self.columns_discovered:
            return True

        df.columns = df.columns.str.strip()
        all_columns = list(df.columns)

        # Priority 1: Use user-provided column mapping (Day 9.2)
        if self.user_column_mapping:
            col_map_lower = {col.lower().strip(): col for col in all_columns}

            user_acc = self.user_column_mapping.account_column.lower().strip()
            user_deb = self.user_column_mapping.debit_column.lower().strip()
            user_cred = self.user_column_mapping.credit_column.lower().strip()

            self.account_col = col_map_lower.get(user_acc)
            self.debit_col = col_map_lower.get(user_deb)
            self.credit_col = col_map_lower.get(user_cred)

            self.columns_discovered = True

            supplementary = detect_columns(all_columns)
            self.account_type_col = supplementary.account_type_column
            self.account_name_col = supplementary.account_name_column
            # A name column the user mapped wins over detection; one equal
            # to the account (key) column adds nothing and is ignored.
            user_name = (self.user_column_mapping.account_name_column or "").lower().strip()
            mapped_name_col = col_map_lower.get(user_name) if user_name else None
            if mapped_name_col and mapped_name_col != self.account_col:
                self.account_name_col = mapped_name_col
            elif self.account_name_col == self.account_col:
                self.account_name_col = None
            self.currency_col = _detect_currency_column(all_columns)

            self.column_detection = ColumnDetectionResult(
                account_column=self.account_col,
                debit_column=self.debit_col,
                credit_column=self.credit_col,
                account_confidence=1.0,
                debit_confidence=1.0,
                credit_confidence=1.0,
                overall_confidence=1.0,
                all_columns=all_columns,
                detection_notes=["Using user-provided column mapping"],
                account_type_column=supplementary.account_type_column,
                account_type_confidence=supplementary.account_type_confidence,
                account_name_column=self.account_name_col,
                account_name_confidence=1.0 if mapped_name_col else supplementary.account_name_confidence,
            )

            log_secure_operation(
                "streaming_columns_user",
                f"User mapping - Account: {self.account_col}, Debit: {self.debit_col}, Credit: {self.credit_col}",
            )

            return self.debit_col is not None and self.credit_col is not None

        # Priority 2: Use intelligent column detection (Day 9.2)
        self.column_detection = detect_columns(all_columns)

        self.account_col = self.column_detection.account_column
        self.debit_col = self.column_detection.debit_column
        self.credit_col = self.column_detection.credit_column

        self.account_type_col = self.column_detection.account_type_column
        self.account_name_col = self.column_detection.account_name_column
        self.currency_col = _detect_currency_column(all_columns)

        self.columns_discovered = True

        log_secure_operation(
            "streaming_columns_auto",
            f"Auto-detected - Account: {self.account_col} ({self.column_detection.account_confidence:.0%}), "
            f"Debit: {self.debit_col} ({self.column_detection.debit_confidence:.0%}), "
            f"Credit: {self.credit_col} ({self.column_detection.credit_confidence:.0%}), "
            f"Overall: {self.column_detection.overall_confidence:.0%}",
        )

        if self.column_detection.detection_notes:
            for note in self.column_detection.detection_notes:
                log_secure_operation("column_detection_note", note)

        return self.debit_col is not None and self.credit_col is not None

    def get_column_detection(self) -> Optional[ColumnDetectionResult]:
        """Get the column detection result after processing."""
        return self.column_detection

    def process_chunk(self, chunk: pd.DataFrame, rows_so_far: int) -> None:
        """Process a single chunk, updating running totals and account aggregations.

        Rows shaped like a totals row are held back until the auditor knows whether they are among the
        file's last rows; :meth:`finish_ingestion` then applies ``shared.intake_utils``' rule — the same one
        preflight applies — so the excluded row does not depend on where chunk boundaries fall. Every other
        row is aggregated now.
        """
        chunk.columns = chunk.columns.str.strip()

        if not self._discover_columns(chunk):
            log_secure_operation("streaming_error", "Required columns not found")
            return

        self.total_rows = rows_so_far

        # The shared amount policy — the same reading preflight
        # and the testing tools use (invalid and non-finite read as zero).
        debits = chunk[self.debit_col].map(parse_amount)
        credits = chunk[self.credit_col].map(parse_amount)
        self._note_reading(chunk, debits, credits)

        first_position = self._rows_seen
        self._rows_seen += len(chunk)

        drop = self._subtotal_rows(chunk, debits, credits)
        hold = self._totals_row_candidates(chunk, debits, credits, first_position) & ~drop
        for offset in np.flatnonzero(hold):
            self._held_rows.append(
                (first_position + int(offset), chunk.iloc[[offset]], debits.iloc[[offset]], credits.iloc[[offset]])
            )
        keep = ~hold & ~drop
        self._aggregate(chunk[keep], debits[keep], credits[keep])

        # A held row with TOTALS_ROW_WINDOW rows after it cannot be the totals
        # row: it is an ordinary row and is aggregated now.
        cutoff = self._rows_seen - TOTALS_ROW_WINDOW
        released = [h for h in self._held_rows if h[0] < cutoff]
        if released:
            self._held_rows = [h for h in self._held_rows if h[0] >= cutoff]
            self._aggregate_held(released)

        self._report_progress(rows_so_far, f"Scanning rows: {rows_so_far:,}")

        del debits
        del credits
        gc.collect()

    def _note_reading(self, chunk: pd.DataFrame, debits: pd.Series, credits: pd.Series) -> None:
        """Keep the reader's notes, and count the amount cells that read as zero without being zero."""
        for note in chunk.attrs.get(NOTES_ATTR, []):
            if note not in self._file_notes:
                self._file_notes.append(note)
        for column, amounts in ((self.debit_col, debits), (self.credit_col, credits)):
            for value in chunk[column][amounts == 0]:
                if is_unreadable_amount(value):
                    self._unreadable.add(str(column), value)

    @property
    def reading_notes(self) -> list[str]:
        return [*self._file_notes, *self._unreadable.notes()]

    def finish_ingestion(self) -> None:
        """Decide the totals row among the held-back rows; aggregate the rest.

        Called by the pipelines once the last chunk is in, and by every
        accessor that reads aggregated results, so a caller cannot read a
        partial aggregation. Idempotent.
        """
        if not self._held_rows:
            return
        held = self._held_rows
        self._held_rows = []
        labelled = [h for h in held if h[0] in self._labelled_held]
        unlabelled = [h for h in held if h[0] not in self._labelled_held]
        self._labelled_held = set()

        excluded = select_totals_row([h[0] for h in unlabelled], self._rows_seen)
        rest = [h for h in unlabelled if h[0] != excluded]
        if rest:
            self._aggregate_held(rest)
        if excluded is not None:
            self.totals_rows_excluded += 1
            log_secure_operation("totals_row_excluded", "Excluded 1 summary totals row from aggregation")

        # A row labelled TOTAL / Grand Total among the last rows
        # is dropped only when its amounts restate the sums of every other row.
        in_window = [h for h in labelled if h[0] >= self._rows_seen - TOTALS_ROW_WINDOW]
        for h in labelled:
            if h not in in_window:
                self._aggregate_held([h])
        for h in in_window:
            row_debit = sum(h[2], Decimal("0"))
            row_credit = sum(h[3], Decimal("0"))
            others = [o for o in in_window if o is not h]
            sum_debits = sum(self._debit_chunks, Decimal("0")) + sum(
                (sum(o[2], Decimal("0")) for o in others), Decimal("0")
            )
            sum_credits = sum(self._credit_chunks, Decimal("0")) + sum(
                (sum(o[3], Decimal("0")) for o in others), Decimal("0")
            )
            if totals_row_matches_sums(row_debit, row_credit, sum_debits, sum_credits):
                self.totals_rows_excluded += 1
                label = next((str(v).strip() for v in h[1].iloc[0].tolist() if is_total_label(v)), "TOTAL")
                self.totals_row_labels.append(label)
                log_secure_operation("totals_row_excluded", "Excluded 1 labelled totals row equal to the column sums")
            else:
                self._aggregate_held([h])

    @property
    def account_balances(self) -> dict[str, dict[str, Decimal]]:
        """Per-account debit/credit totals (complete: reading finishes ingestion)."""
        self.finish_ingestion()
        return self._account_balances

    @account_balances.setter
    def account_balances(self, value: dict[str, dict[str, Decimal]]) -> None:
        self._account_balances = value

    def _key_unnumbered_rows_by_name(self, chunk: pd.DataFrame) -> pd.DataFrame:
        """A row with an account name but no account number is keyed by its name.

        The input template asks for at least one of the two on every row. When the file has
        an Account Number column, a row that leaves it blank had no key, so pandas' groupby
        dropped it and its balance vanished from the analysis. A row with neither stays
        blank and is counted as a missing name, as before.

        Applied only to rows being aggregated as accounts — after the totals-row and subtotal
        rules have run, which read a blank number as "header, spacer or subtotal".
        """
        name_col = self.account_name_col
        if not self.account_col or not name_col or name_col == self.account_col or name_col not in chunk.columns:
            return chunk
        blanks = ("", "nan", "none")
        codes = _text(chunk[self.account_col])
        names = _text(chunk[name_col])
        unnumbered = codes.str.lower().isin(blanks) & ~names.str.lower().isin(blanks)
        if unnumbered.any():
            chunk = chunk.copy()
            chunk[self.account_col] = chunk[self.account_col].astype(object).where(~unnumbered, names)
        return chunk

    def _totals_row_candidates(
        self, chunk: pd.DataFrame, debits: pd.Series, credits: pd.Series, first_position: int = 0
    ) -> np.ndarray:
        """Boolean mask of rows with the totals-row shape (``shared.intake_utils`` rule).

        Also rows labelled TOTAL / Grand Total; their positions
        are remembered so :meth:`finish_ingestion` drops them only when they
        restate the column sums.
        """
        hold = np.zeros(len(chunk), dtype=bool)
        id_cols = account_identifier_columns(list(chunk.columns))
        if not id_cols:
            return hold
        two_sided = ((debits != 0) & (credits != 0)).to_numpy(dtype=bool)
        for offset in np.flatnonzero(two_sided):
            row = chunk.iloc[offset].to_dict()
            hold[offset] = is_totals_row_candidate(row, id_cols, self.debit_col, self.credit_col)

        labelled = np.zeros(len(chunk), dtype=bool)
        for col in id_cols:
            if col in chunk.columns:
                labelled |= chunk[col].map(is_total_label).to_numpy(dtype=bool)
        nonzero = ((debits != 0) | (credits != 0)).to_numpy(dtype=bool)
        for offset in np.flatnonzero(labelled & nonzero & ~hold):
            row = chunk.iloc[offset].to_dict()
            if is_labelled_totals_row_candidate(row, id_cols, self.debit_col, self.credit_col):
                hold[offset] = True
                self._labelled_held.add(first_position + int(offset))
        return hold

    def _number_column(self) -> Optional[str]:
        """The account-number column when the file also has a separate name column, else None."""
        if self.account_col and self.account_name_col and self.account_name_col != self.account_col:
            return self.account_col
        return None

    def _subtotal_rows(self, chunk: pd.DataFrame, debits: pd.Series, credits: pd.Series) -> np.ndarray:
        """Boolean mask of subtotal rows to leave out of the totals.

        ``shared.intake_utils.SubtotalDetector`` sees every row in file order; its state
        carries across chunks, so where a chunk boundary falls does not matter. A chunk
        with no subtotal label and no header/spacer row costs one column sum.
        """
        drop = np.zeros(len(chunk), dtype=bool)
        # The detected number and name columns are always checked too.
        id_cols = subtotal_id_columns(list(chunk.columns), self.account_col, self.account_name_col)
        if not id_cols:
            return drop
        labelled = np.zeros(len(chunk), dtype=bool)
        for col in id_cols:
            labelled |= chunk[col].map(is_subtotal_label).to_numpy(dtype=bool)
        zero_mask = (debits == 0) & (credits == 0)
        number_col = self._number_column()
        if number_col and number_col in chunk.columns:
            zero_mask &= _text(chunk[number_col]) == ""
        zero = zero_mask.to_numpy(dtype=bool)
        events = np.flatnonzero(labelled | zero)
        detector = self._subtotals
        if len(events) == 0:
            detector.add_details(sum(debits, Decimal("0")), sum(credits, Decimal("0")))
            return drop

        debit_values = debits.tolist()
        credit_values = credits.tolist()
        start = 0
        for offset in events.tolist():
            if offset > start:
                detector.add_details(
                    sum(debit_values[start:offset], Decimal("0")), sum(credit_values[start:offset], Decimal("0"))
                )
            start = offset + 1
            debit, credit = debit_values[offset], credit_values[offset]
            label = subtotal_row_label(chunk.iloc[offset].to_dict(), id_cols) if labelled[offset] else None
            if label is None:
                if zero[offset]:
                    detector.section_start()
                else:
                    detector.add_detail(debit, credit)
                continue
            if detector.is_subtotal(debit, credit):
                drop[offset] = True
                self.subtotal_rows_excluded += 1
                if len(self.subtotal_rows) < SUBTOTAL_ROWS_REPORTED:
                    self.subtotal_rows.append(subtotal_row_entry(label, debit, credit))
        if start < len(debit_values):
            detector.add_details(sum(debit_values[start:], Decimal("0")), sum(credit_values[start:], Decimal("0")))
        if drop.any():
            log_secure_operation(
                "subtotal_rows_excluded", f"Excluded {int(drop.sum())} subtotal row(s) equal to the rows above them"
            )
        return drop

    def _aggregate_held(self, held: list[tuple[int, pd.DataFrame, pd.Series, pd.Series]]) -> None:
        self._aggregate(
            pd.concat([h[1] for h in held]),
            pd.concat([h[2] for h in held]),
            pd.concat([h[3] for h in held]),
        )

    def _name_suffixes(self, chunk: pd.DataFrame) -> "pd.Series | None":
        """One account number, different names -> separate accounts.

        Three accounts numbered 1000 (Cash - Operating, Petty Cash Fund, Rent Expense) were summed
        into one "1000 Rent Expense" (the last name won), classified an expense, and total assets
        fell by $50,000 with no warning. The first name keeps the number; each further name gets
        " (2)", " (3)" ... in the order seen. The same name (case and spacing ignored) aggregates,
        as before. ``duplicate_account_codes`` reports every number used for more than one name.
        """
        if not self.account_name_col or self.account_name_col not in chunk.columns:
            return None
        suffixes = []
        for code, name in zip(_text(chunk[self.account_col]), _text(chunk[self.account_name_col])):
            norm = " ".join(name.lower().split())
            if not code:
                suffixes.append("")
                continue
            names = self._code_names.setdefault(code, [])
            if not norm or norm in ("nan", "none"):
                # A row with no name belongs to the number's first account.
                first = self._pair_keys.get((code, names[0])) if names else None
                suffixes.append(first[len(code) :] if first else "")
                continue
            key = self._pair_keys.get((code, norm))
            if key is None:
                names.append(norm)
                # A generated key must never equal another account's key — a file
                # can itself use "1000 (2)" as a number. Every key handed out is unique.
                key, n = (code, 1) if len(names) == 1 else (f"{code} ({len(names)})", len(names))
                while key in self._used_keys:
                    n += 1
                    key = f"{code} ({n})"
                self._pair_keys[(code, norm)] = key
                self._used_keys.add(key)
            suffixes.append(key[len(code) :])
        return pd.Series(suffixes, index=chunk.index)

    @property
    def duplicate_account_codes(self) -> dict[str, int]:
        """Account numbers used for more than one account name, with the number of names."""
        return {code: len(names) for code, names in self._code_names.items() if len(names) > 1}

    def _aggregate(self, chunk: pd.DataFrame, debits: pd.Series, credits: pd.Series) -> None:
        """Add rows that are part of the analysis to every running total."""
        if len(chunk) == 0:
            return
        chunk = self._key_unnumbered_rows_by_name(chunk)

        self._debit_chunks.append(sum(debits, Decimal("0")))
        self._credit_chunks.append(sum(credits, Decimal("0")))

        # Count rows with missing account names or zero balances.
        # The excluded totals row never reaches here, so it inflates neither.
        # Under pandas 3 ``astype(str)`` keeps a missing cell as
        # NA rather than "nan", so test for missing values explicitly.
        suffixes = None
        if self.account_col:
            raw_accounts = chunk[self.account_col]
            acct_series = raw_accounts.astype(str).str.strip()
            blank_mask = raw_accounts.isna() | acct_series.isin(["", "nan", "none", "None", "NaN"])
            self.missing_names_count += int(blank_mask.sum())
            suffixes = self._name_suffixes(chunk)
            if suffixes is not None:
                acct_series = acct_series + suffixes

        zero_balance_mask = (debits == 0) & (credits == 0)
        self.missing_balances_count += int(zero_balance_mask.sum())

        if self.account_col:
            temp_df = pd.DataFrame(
                {
                    "account": acct_series.values,
                    "debit": debits.values,
                    "credit": credits.values,
                }
            )

            grouped = temp_df.groupby("account", as_index=False).agg({"debit": "sum", "credit": "sum"})

            balances = self._account_balances
            for account_name, debit_sum, credit_sum in zip(grouped["account"], grouped["debit"], grouped["credit"]):
                if account_name not in balances:
                    balances[account_name] = {"debit": Decimal("0"), "credit": Decimal("0")}
                balances[account_name]["debit"] += Decimal(str(debit_sum))
                balances[account_name]["credit"] += Decimal(str(credit_sum))

            # The same keys as the balances (a duplicate number carries its suffix).
            account_keys = _text(chunk[self.account_col])
            if suffixes is not None:
                account_keys = account_keys.where(account_keys == "", account_keys + suffixes)

            # Each account's currency codes (three letters), for conversion.
            if self.currency_col and self.currency_col in chunk.columns:
                for acct_key, code in zip(
                    account_keys,
                    _text(chunk[self.currency_col]).str.upper(),
                ):
                    if acct_key and len(code) == 3 and code.isalpha():
                        self.provided_account_currencies.setdefault(acct_key, set()).add(code)

            # Extract account_type values
            if self.account_type_col and self.account_type_col in chunk.columns:
                for acct_key, acct_type in zip(
                    account_keys,
                    _text(chunk[self.account_type_col]),
                ):
                    if acct_key and acct_type and acct_type.lower() not in ("", "nan", "none"):
                        self.provided_account_types[acct_key] = acct_type

            # Extract account_name values
            if self.account_name_col and self.account_name_col in chunk.columns:
                for acct_key, acct_name in zip(
                    account_keys,
                    _text(chunk[self.account_name_col]),
                ):
                    if acct_key and acct_name and acct_name.lower() not in ("", "nan", "none"):
                        self.provided_account_names[acct_key] = acct_name

            # Extract subtype values
            if not hasattr(self, "_subtype_col_resolved"):
                self._subtype_col_resolved = True
                self._subtype_col: str | None = None
                chunk_lower = {c.lower().strip(): c for c in chunk.columns}
                for candidate in ("subtype", "sub_type", "account_subtype", "account sub type"):
                    if candidate in chunk_lower:
                        self._subtype_col = chunk_lower[candidate]
                        break
            if self._subtype_col and self._subtype_col in chunk.columns:
                for acct_key, acct_sub in zip(
                    account_keys,
                    _text(chunk[self._subtype_col]),
                ):
                    if acct_key and acct_sub and acct_sub.lower() not in ("", "nan", "none"):
                        self.provided_account_subtypes[acct_key] = acct_sub

            del temp_df, grouped

    def _finalize_balances(self) -> None:
        """Ensure all accumulated balances are Decimal (monetary precision)."""
        for _acct, bals in self.account_balances.items():
            if not isinstance(bals["debit"], Decimal):
                bals["debit"] = Decimal(str(bals["debit"]))
            if not isinstance(bals["credit"], Decimal):
                bals["credit"] = Decimal(str(bals["credit"]))

    def get_balance_result(self) -> dict[str, Any]:
        """Get the balance check result after all chunks processed."""
        self.finish_ingestion()
        self._finalize_balances()
        total_debits = sum(self._debit_chunks, Decimal("0"))
        total_credits = sum(self._credit_chunks, Decimal("0"))
        difference = total_debits - total_credits
        is_balanced = abs(difference) < BALANCE_TOLERANCE

        return {
            "status": "success",
            "balanced": is_balanced,
            "total_debits": str(quantize_monetary(total_debits)),
            "total_credits": str(quantize_monetary(total_credits)),
            "difference": str(quantize_monetary(difference)),
            "row_count": self.total_rows,
            "totals_rows_excluded": self.totals_rows_excluded,
            "totals_row_labels": list(self.totals_row_labels),
            "timestamp": datetime.now(UTC).isoformat(),
            "message": "Trial balance is balanced" if is_balanced else "Trial balance is OUT OF BALANCE",
        }

    # ── Anomaly detection: delegate to pure functions in anomaly_rules ──

    def get_abnormal_balances(self) -> list[dict[str, Any]]:
        """Detect abnormal balances using CSV-provided types or weighted heuristic classification."""
        abnormal_balances, classification_stats = detect_abnormal_balances_streaming(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
        )
        self._classification_stats = classification_stats
        return abnormal_balances

    def get_classification_summary(self) -> dict[str, int]:
        """Get classification confidence summary after get_abnormal_balances() is called."""
        return getattr(self, "_classification_stats", {})

    def detect_suspense_accounts(self) -> list[dict[str, Any]]:
        """Detect suspense and clearing accounts with outstanding balances."""
        return _detect_suspense_accounts(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
        )

    def detect_concentration_risk(self) -> list[dict[str, Any]]:
        """Detect accounts with unusually high concentration within their category."""
        return _detect_concentration_risk(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
        )

    def detect_rounding_anomalies(self) -> list[dict[str, Any]]:
        """Detect suspicious round numbers that may indicate estimation or manipulation."""
        return _detect_rounding_anomalies(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
            self.provided_account_subtypes,
        )

    def detect_related_party_accounts(self) -> list[dict[str, Any]]:
        """Detect accounts indicating related party activity."""
        return _detect_related_party_accounts(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
        )

    def detect_intercompany_imbalances(
        self,
        counterparty_mapping: dict[str, str] | None = None,
        mapping_source: str = "none",
    ) -> list[dict[str, Any]]:
        """Detect intercompany accounts with elimination gaps.

        Forwards the resolved counterparty mapping + source tag through to the layered detection layer.  The
        defaults give heuristic-only behavior, for callers not wired to the resolver.
        """
        return _detect_intercompany_imbalances(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
            counterparty_mapping=counterparty_mapping,
            mapping_source=mapping_source,
        )

    def detect_equity_signals(self) -> list[dict[str, Any]]:
        """Detect abnormal equity patterns."""
        return _detect_equity_signals(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
        )

    def detect_revenue_concentration(self) -> list[dict[str, Any]]:
        """Revenue concentration analysis."""
        return _detect_revenue_concentration(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
        )

    def detect_expense_concentration(self) -> list[dict[str, Any]]:
        """Expense concentration analysis."""
        return _detect_expense_concentration(
            self.account_balances,
            self.materiality_threshold,
            self.classifier,
            self.provided_account_types,
            self.provided_account_names,
        )

    # ── Classification helpers (delegate to audit.classification) ─────

    def _resolve_csv_type(self, raw_value: str) -> tuple[AccountCategory | None, float]:
        """Resolve a raw CSV account type value to a category and confidence."""
        return resolve_csv_type(raw_value)

    def _resolve_category(self, account_key: str, net_balance: float = 0.0) -> AccountCategory:
        """Resolve the account category — CSV-provided type takes priority over heuristic."""
        return resolve_category(
            account_key,
            net_balance,
            self.provided_account_types,
            self.provided_account_names,
            self.classifier,
        )

    def _display_name(self, account_key: str) -> str:
        """Build display name: '[code] — [name]' when account_name column is available."""
        return build_display_name(account_key, self.provided_account_names)

    def _is_balance_abnormal(self, category: AccountCategory, net_balance: float, account_name: str = "") -> bool:
        """Check if balance direction is abnormal for the given category."""
        from audit.classification import is_balance_abnormal

        return is_balance_abnormal(category, net_balance, account_name)

    def get_classified_accounts(self) -> dict[str, str]:
        """Get classification for all accounts. Call after process_chunk."""
        classified = {}
        for account_name in self.account_balances.keys():
            balances = self.account_balances[account_name]
            net_balance = balances["debit"] - balances["credit"]
            category = self._resolve_category(account_name, net_balance)
            classified[account_name] = category.value
        return classified

    def get_category_totals(self, classified_accounts: dict[str, str] | None = None) -> CategoryTotals:
        """Extract aggregate category totals for ratio calculations.

        Args:
            classified_accounts: Pre-computed account classifications. When
                provided the internal ``get_classified_accounts()`` call is
                skipped, avoiding a redundant O(n) pass over all accounts.
        """
        if classified_accounts is None:
            classified_accounts = self.get_classified_accounts()

        display_balances, display_classifications, display_subtypes = self._display_inputs(classified_accounts)
        return extract_category_totals(
            display_balances,
            display_classifications,
            account_subtypes=display_subtypes,
        )

    def _display_inputs(
        self, classified_accounts: dict[str, str]
    ) -> tuple[dict[str, dict[str, Any]], dict[str, str], dict[str, str]]:
        """Balances, categories and subtypes keyed by display name — what the name-reading totals see."""
        display_balances: dict[str, dict[str, Any]] = {}
        display_classifications: dict[str, str] = {}
        display_subtypes: dict[str, str] = {}

        subtype_source = self.provided_account_subtypes or self.provided_account_types

        for acct_key in self.account_balances:
            display = self._display_name(acct_key)
            display_balances[display] = self.account_balances[acct_key]
            display_classifications[display] = classified_accounts.get(acct_key, "unknown")
            display_subtypes[display] = subtype_source.get(acct_key, "")
        return display_balances, display_classifications, display_subtypes

    def get_unlabeled_debt(self, classified_accounts: dict[str, str]) -> dict[str, Any]:
        """Loans / notes / leases with no term in the name, treated as non-current."""
        return summarize_unlabeled_debt(*self._display_inputs(classified_accounts))

    def validate_balance_sheet(self, category_totals: Optional[CategoryTotals] = None) -> dict[str, Any]:
        """Validate the fundamental accounting equation: Assets = Liabilities + Equity."""
        if category_totals is None:
            category_totals = self.get_category_totals()
        return validate_balance_sheet_equation(category_totals)

    def clear(self) -> None:
        """Clear all accumulated data and force garbage collection."""
        self._account_balances.clear()
        self._held_rows.clear()
        self._labelled_held = set()
        self.totals_row_labels = []
        self._subtotals = SubtotalDetector()
        self.subtotal_rows_excluded = 0
        self.subtotal_rows = []
        self._rows_seen = 0
        self.provided_account_subtypes.clear()
        self._debit_chunks.clear()
        self._credit_chunks.clear()
        self.total_rows = 0
        self.missing_names_count = 0
        self.missing_balances_count = 0
        # Let go of the key state rather than empty it — it may be shared with the
        # next sheet of a multi-sheet audit.
        self._code_names = {}
        self._pair_keys = {}
        self._used_keys = set()
        gc.collect()
        log_secure_operation("streaming_clear", "Auditor state cleared")
