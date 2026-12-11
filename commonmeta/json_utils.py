"""JSON encoding and decoding for commonmeta.

A thin wrapper around orjson, so the rest of the package doesn't depend on
orjson's API: `dumps` returns `str` (orjson returns `bytes`), which keeps
`Metadata.write()` and the writers consistent with the text formats.
Swapping the backend (e.g. for the stdlib `json`) only touches this module.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import orjson

# orjson.JSONDecodeError subclasses both json.JSONDecodeError and ValueError.
JSONDecodeError = orjson.JSONDecodeError


def loads(data: str | bytes | bytearray | memoryview) -> Any:
    """Deserialize JSON text or UTF-8 bytes."""
    return orjson.loads(data)


def dumps(obj: Any, indent: bool = False) -> str:
    """Serialize `obj` to a compact JSON string, or 2-space indented with `indent`.

    Non-ASCII characters are emitted as UTF-8, not \\u escapes.
    """
    option = orjson.OPT_INDENT_2 if indent else 0
    return orjson.dumps(obj, option=option).decode("utf-8")


def dumps_lines(items: Iterable[Any]) -> str:
    """Serialize `items` as JSON Lines: one compact JSON document per line."""
    return "".join(dumps(item) + "\n" for item in items)
