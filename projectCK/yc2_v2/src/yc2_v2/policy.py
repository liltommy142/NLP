from __future__ import annotations

import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any, Mapping, NoReturn

from .storage import Store


class CrawlStopped(RuntimeError):
    state = "stopped"


class AuthenticationRequired(CrawlStopped):
    state = "paused"


class RateLimited(CrawlStopped):
    state = "paused"


class BudgetExhausted(CrawlStopped):
    state = "stopped"


class PageBudgetExhausted(BudgetExhausted):
    """Only a planned page boundary can start another automatic session."""


def retry_timestamp(value: str | None) -> float:
    now = time.time()
    if not value:
        return now + 3600
    try:
        return now + int(value) if value.isdecimal() else parsedate_to_datetime(value).timestamp()
    except (TypeError, ValueError, OverflowError):
        return now + 3600


def is_rate_payload(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    errors = payload.get("errors")
    if isinstance(errors, list) and any(
        isinstance(error, dict) and str(error.get("code")) == "1675004" for error in errors
    ):
        return True
    for key in ("incremental", "completed"):
        chunks = payload.get(key)
        if isinstance(chunks, list) and any(is_rate_payload(chunk) for chunk in chunks):
            return True
    return False


@dataclass(slots=True)
class AccessPolicy:
    store: Store
    max_pages: int
    max_minutes: int
    started: float = 0
    pages: int = 0
    limit_delay: int | None = None
    retry_after: float = 0

    def __post_init__(self) -> None:
        self.started = time.monotonic()

    def inspect_response(self, status: int, headers: Mapping[str, str]) -> None:
        if status in (401, 403):
            raise AuthenticationRequired(f"Facebook HTTP {status}: login or access check required")
        # GraphQL can report 1675004 inside an HTTP 200 response.
        hint = headers.get("retry-after") or headers.get("Retry-After")
        if hint:
            self.retry_after = max(self.retry_after, retry_timestamp(hint))
        if status in (429, 503):
            reason = f"Facebook HTTP {status}"
            until = self.retry_after if hint else max(self.retry_after, retry_timestamp(None))
            self.store.set_cooldown(max(until, time.time() + (self.limit_delay or 0)), reason)
            raise RateLimited(reason)

    def graphql_limit(self) -> NoReturn:
        reason = "Facebook rate limit 1675004"
        self.store.set_cooldown(max(self.retry_after, time.time() + (self.limit_delay or 3600)), reason)
        raise RateLimited(reason)

    def inspect_payload(self, payload: Any) -> None:
        if is_rate_payload(payload):
            self.graphql_limit()

    def committed_page(self) -> None:
        self.pages += 1

    def check_budget(self) -> None:
        if time.monotonic() - self.started >= self.max_minutes * 60:
            raise BudgetExhausted(f"Time budget reached ({self.max_minutes} minutes)")
        if self.pages >= self.max_pages:
            raise PageBudgetExhausted(f"Page budget reached ({self.max_pages})")
