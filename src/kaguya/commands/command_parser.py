"""Parser for user text commands."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re


class CommandKind(str, Enum):
    """Supported in-chat command kinds."""

    INVENTORY = "inventory"
    SEARCH = "search"


@dataclass(slots=True, frozen=True)
class ParsedCommand:
    """Normalized command request extracted from user text."""

    kind: CommandKind
    argument: str = ""


_INVENTORY_PATTERNS = (
    re.compile(r"^\s*liste\s+tes\s+connaissances\s*[.!?]*\s*$", flags=re.IGNORECASE),
    re.compile(
        r"^\s*montre(?:-moi)?\s+tes\s+connaissances\s*[.!?]*\s*$",
        flags=re.IGNORECASE,
    ),
)

_SEARCH_PATTERNS = (
    re.compile(
        r"^\s*qu(?:'|’)?est-ce\s+que\s+tu\s+sais\s+sur\s+(.+?)\s*[.!?]*\s*$",
        flags=re.IGNORECASE,
    ),
    re.compile(
        r"^\s*que\s+sais-tu\s+sur\s+(.+?)\s*[.!?]*\s*$",
        flags=re.IGNORECASE,
    ),
)


def parse_command(text: str) -> ParsedCommand | None:
    """Parse command text, returning None when no command is detected."""
    raw = text.strip()
    if not raw:
        return None

    for pattern in _INVENTORY_PATTERNS:
        if pattern.fullmatch(raw):
            return ParsedCommand(kind=CommandKind.INVENTORY)

    for pattern in _SEARCH_PATTERNS:
        match = pattern.fullmatch(raw)
        if match is None:
            continue
        query = _clean_query(match.group(1))
        if not query:
            return ParsedCommand(kind=CommandKind.SEARCH, argument="")
        return ParsedCommand(kind=CommandKind.SEARCH, argument=query)

    return None


def _clean_query(value: str) -> str:
    query = value.strip()
    query = query.strip("\"'")
    return query.strip()
