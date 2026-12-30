"""Typed access to a mapping. Every failed read records a problem and moves on."""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Collection

from .errors import Problem

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MISSING = object()


def parse_date(value: object) -> dt.date | None:
    """A calendar date, from YAML's own date type or YYYY-MM-DD text."""
    if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
        return value
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            return None
    return None


class Fields:
    """Reads named fields from `data`, then `finish()` rejects what was not read."""

    def __init__(self, data: object, where: str, problems: list[Problem]) -> None:
        self.where = where
        self.problems = problems
        self.ok = isinstance(data, dict)
        self._data: dict = data if isinstance(data, dict) else {}
        self._known: set[str] = set()
        if not self.ok:
            self.fail("", "must be a set of named fields")

    def path(self, name: str) -> str:
        return ".".join(part for part in (self.where, name) if part)

    def fail(self, name: str, message: str) -> None:
        self.problems.append(Problem(self.path(name) or "inventory", message))

    def raw(self, name: str, required: bool = True) -> object:
        """The value, or None after recording a missing required field."""
        self._known.add(name)
        value = self._data.get(name, _MISSING)
        if value is _MISSING or value is None:
            if required and self.ok:
                self.fail(name, "required")
            return None
        return value

    def text(self, name: str, required: bool = True) -> str:
        value = self.raw(name, required)
        if value is None:
            return ""
        if not isinstance(value, str) or not value.strip():
            self.fail(name, "must be text")
            return ""
        return value.strip()

    def choice(self, name: str, allowed: Collection[str], required: bool = True) -> str:
        value = self.raw(name, required)
        if value is None:
            return ""
        if not isinstance(value, str) or value not in allowed:
            self.fail(name, f"must be one of {', '.join(allowed)}")
            return ""
        return value

    def number(
        self, name: str, low: int, high: int, default: int | None = None, required: bool = True
    ) -> int | None:
        value = self.raw(name, required and default is None)
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            self.fail(name, f"must be a whole number from {low} to {high}")
            return default
        return value

    def flag(self, name: str) -> bool:
        value = self.raw(name)
        if value is not None and not isinstance(value, bool):
            self.fail(name, "must be true or false")
        return value is True

    def date(self, name: str) -> dt.date | None:
        value = self.raw(name)
        if value is None:
            return None
        parsed = parse_date(value)
        if parsed is None:
            self.fail(name, "must be a date written YYYY-MM-DD")
        return parsed

    def items(self, name: str) -> list:
        value = self.raw(name)
        if value is None:
            return []
        if not isinstance(value, list):
            self.fail(name, "must be a list")
            return []
        return value

    def finish(self) -> None:
        for name in self._data:
            if name not in self._known:
                self.fail(str(name), "unknown field")
