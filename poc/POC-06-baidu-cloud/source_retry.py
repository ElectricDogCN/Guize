"""Bounded retry and actual attempt timing for local POC-006 source requests."""

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
from math import isfinite
from time import sleep
from typing import Callable, Generic, TypeVar

from openlist_webdav import SourceStatusError


Result = TypeVar("Result")


@dataclass(frozen=True)
class Attempt:
    number: int
    started_at: datetime
    finished_at: datetime
    classification: str
    status: int | None
    retry_after: float | None
    planned_backoff: float


@dataclass(frozen=True)
class Retried(Generic[Result]):
    value: Result | None
    attempts: tuple[Attempt, ...]

    @property
    def succeeded(self) -> bool:
        return self.attempts[-1].classification == "success"


def retry_after_seconds(value: str | None, now: datetime) -> float | None:
    if value is None:
        return 0.0
    if value.isascii() and value.isdecimal():
        return float(int(value)) if len(value) <= 10 else None
    try:
        deadline = parsedate_to_datetime(value)
    except (ValueError, OverflowError, TypeError):
        return 0.0
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    return max(0.0, (deadline - now).total_seconds())


def retry_source(operation: Callable[[], Result], *, max_attempts: int, max_backoff: float) -> Retried[Result]:
    if type(max_attempts) is not int or not 1 <= max_attempts <= 3 or not isfinite(max_backoff) or not 0 <= max_backoff <= 2:
        raise ValueError("Expected the bounded local source retry policy")
    attempts = []
    for number in range(1, max_attempts + 1):
        started_at = datetime.now(timezone.utc)
        status = None
        header = None
        try:
            value = operation()
        except SourceStatusError as error:
            status = error.response.status
            if status == 429:
                classification, header = "http_429", error.response.retry_after
            elif 500 <= status < 600:
                classification, header = "http_5xx", error.response.retry_after
            else:
                classification = "http_failure"
        except (ConnectionError, TimeoutError, IncompleteRead):
            classification = "network_disconnect"
        else:
            attempts.append(Attempt(number, started_at, datetime.now(timezone.utc), "success", None, 0.0, 0.0))
            return Retried(value, tuple(attempts))

        finished_at = datetime.now(timezone.utc)
        required_delay = retry_after_seconds(header, finished_at)
        can_retry = (classification != "http_failure" and number < max_attempts
                     and required_delay is not None and required_delay <= max_backoff)
        backoff = max(required_delay, min(max_backoff, 0.25 * 2 ** (number - 1))) if can_retry else 0.0
        attempts.append(Attempt(number, started_at, finished_at, classification, status, required_delay, backoff))
        if not can_retry:
            return Retried(None, tuple(attempts))
        sleep(backoff)

    raise AssertionError("The bounded retry loop did not record a terminal attempt")
