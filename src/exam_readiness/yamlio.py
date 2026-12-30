"""A strict YAML reader: no aliases, no repeated keys, no oversized files.

Plain YAML lets the last of two repeated keys win silently, which would let a
second `declared_tier` hide the first.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from .errors import InputError, Problem

MAX_BYTES = 2_000_000


class _StrictLoader(yaml.SafeLoader):
    def compose_node(self, parent: yaml.Node | None, index: object) -> yaml.Node | None:
        if self.check_event(yaml.events.AliasEvent):
            mark = self.peek_event().start_mark
            raise yaml.MarkedYAMLError(problem="YAML aliases are not accepted", problem_mark=mark)
        return super().compose_node(parent, index)

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        seen: set[str] = set()
        for key_node, _ in node.value:
            if not isinstance(key_node, yaml.ScalarNode):
                raise yaml.MarkedYAMLError(
                    problem="field names must be plain text", problem_mark=key_node.start_mark
                )
            if key_node.value in seen:
                raise yaml.MarkedYAMLError(
                    problem=f"'{key_node.value}' appears twice", problem_mark=key_node.start_mark
                )
            seen.add(key_node.value)
        return super().construct_mapping(node, deep=deep)


def read_yaml(path: Path) -> object:
    """Parse one file, or raise InputError naming the file and the line."""

    def fail(message: str) -> InputError:
        return InputError([Problem(path.name, message)])

    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    except OSError as error:
        raise fail("cannot be read") from error
    if len(raw) > MAX_BYTES:
        raise fail("larger than 2 MB")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise fail("is not UTF-8 text") from error
    try:
        return yaml.load(text, Loader=_StrictLoader)  # noqa: S506 - subclass of SafeLoader
    except yaml.MarkedYAMLError as error:
        mark = error.problem_mark
        line = f"line {mark.line + 1}: " if mark else ""
        raise fail(f"{line}{error.problem}") from error
    except (yaml.YAMLError, ValueError) as error:
        raise fail("is not valid YAML") from error
    except RecursionError as error:
        raise fail("nested too deeply") from error
