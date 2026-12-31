"""One way to put an instant on the wire.

An instant ("created at", "run at") leaves the API as ISO 8601 in UTC with an
explicit offset. A date without a time (a period end, an invoice date) is not
an instant: it has no zone and must not go through this helper.
"""

from datetime import UTC, datetime
from typing import Annotated, overload

from pydantic import AfterValidator


@overload
def utc_iso(value: datetime) -> str: ...
@overload
def utc_iso(value: None) -> None: ...
def utc_iso(value: datetime | None) -> str | None:
    """ISO 8601 in UTC with an explicit ``+00:00``.

    The timestamp columns have no time zone, so a value read back is naive. It
    holds UTC (written as ``datetime.now(UTC)``), but without an offset a
    browser parses it as local time.
    """
    if value is None:
        return None
    return as_utc(value).isoformat()


def as_utc(value: datetime) -> datetime:
    """``value`` with its zone set to UTC; a naive value already holds UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# A response model's instant: the same rule for a field Pydantic serializes itself.
UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]
