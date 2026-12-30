"""A strict YAML reader for a small, plain subset of the language.

Refused: aliases, merge keys, explicit tags, repeated keys and oversized files.
Plain YAML lets the last of two repeated keys win silently, which would let a
second `declared_tier` hide the first. Dates are kept as text, so a date that
does not exist is reported with its location like any other mistake.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from .errors import InputError, Problem

MAX_BYTES = 2_000_000


class _StrictLoader(yaml.SafeLoader):
    def compose_node(self, parent: yaml.Node | None, index: object) -> yaml.Node | None:
        event = self.peek_event()
        if isinstance(event, yaml.AliasEvent):
            _refuse("YAML aliases are not accepted", event)
        if getattr(event, "tag", None) is not None:
            _refuse("YAML tags are not accepted", event)
        return super().compose_node(parent, index)

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        seen: set[str] = set()
        for key, _ in node.value:
            if not isinstance(key, yaml.ScalarNode):
                _refuse("field names must be plain text", key)
            if key.value == "<<":
                _refuse("YAML merge keys are not accepted", key)
            if key.value in seen:
                _refuse(f"'{key.value}' appears twice", key)
            seen.add(key.value)
        return super().construct_mapping(node, deep=deep)


_StrictLoader.add_constructor("tag:yaml.org,2002:timestamp", yaml.SafeLoader.construct_yaml_str)


def _refuse(message: str, at: yaml.Event | yaml.Node) -> None:
    raise yaml.MarkedYAMLError(problem=message, problem_mark=at.start_mark)


def read_yaml(path: Path, label: str) -> tuple[object, str, int]:
    """One file's content and its SHA-256, or InputError naming it by `label` and the line."""

    def fail(message: str) -> InputError:
        return InputError([Problem(label, message)])

    try:
        if not path.is_file():
            raise fail("is not a readable file")
        with path.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    except OSError as error:
        raise fail("is not a readable file") from error
    if len(raw) > MAX_BYTES:
        raise fail("larger than 2 MB")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise fail("is not UTF-8 text") from error
    try:
        data = yaml.load(text, Loader=_StrictLoader)  # noqa: S506 - built on SafeLoader
        return data, hashlib.sha256(raw).hexdigest(), len(raw)
    except yaml.MarkedYAMLError as error:
        mark = error.problem_mark
        line = f"line {mark.line + 1}: " if mark else ""
        raise fail(f"{line}{error.problem}") from error
    except (yaml.YAMLError, ValueError) as error:
        raise fail("is not valid YAML") from error
    except RecursionError as error:
        raise fail("nested too deeply") from error
