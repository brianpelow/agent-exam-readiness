"""Input problems, collected so a reader can fix them all in one pass."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Problem:
    where: str
    message: str

    def __str__(self) -> str:
        line = f"{self.where}: {self.message}"
        return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in line)


class InputError(Exception):
    """The input cannot be assessed. Carries every problem found."""

    def __init__(self, problems: list[Problem]) -> None:
        super().__init__("; ".join(str(problem) for problem in problems))
        self.problems = problems
