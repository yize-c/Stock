"""Data-layer exceptions.

Every error carries the ticker, the field, the actual value and the expected condition, so a
failure can be traced without re-running anything. ``stock_research.data.validation``
re-exports these for callers.
"""

from __future__ import annotations

from datetime import date
from typing import Any


class DataValidationError(Exception):
    def __init__(self, ticker: str | None, field: str, actual: Any, expected: str) -> None:
        self.ticker = ticker
        self.field = field
        self.actual = actual
        self.expected = expected
        who = ticker if ticker is not None else "<no ticker>"
        super().__init__(f"{who}: {field} = {actual!r}; expected {expected}")


class StaleDataError(DataValidationError):
    """The newest data is older than the latest trading day whose data should exist."""


class MissingDataError(DataValidationError):
    """Required data is absent: nulls, gaps in the trading-day sequence, empty responses."""


class AnomalyError(DataValidationError):
    """Data is present but implausible: negative or zero prices, moves beyond price limits."""


class SourceMismatchError(DataValidationError):
    """Two sources disagree beyond the configured tolerance."""


class ClosesNotYetPublishedError(SourceMismatchError):
    """TPEx has published the latest trading day's closes and TWSE has not yet: TWSE's open
    data changes to a day's closes at about 05:20 Taipei the next morning, TPEx's at 16:00 the
    same day, so between those times TWSE is one trading day behind."""

    def __init__(self, twse_day: date, tpex_day: date) -> None:
        super().__init__(
            None, "official_closes.date", [twse_day, tpex_day], "TWSE and TPEx on the same day"
        )
        self.twse_day = twse_day
        self.tpex_day = tpex_day


class LookAheadError(DataValidationError):
    """Data outside the active TimeWindow, or published after ``as_of``, was about to be used."""
