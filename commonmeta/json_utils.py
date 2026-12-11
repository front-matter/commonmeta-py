"""JSON encoding and decoding for commonmeta.

A thin wrapper around the standard library's `json`, so the rest of the package
goes through one place to read and write JSON: `dumps` writes compact JSON
with non-ASCII characters as UTF-8, and turns the values JSON has no type for
(dates and times, UUIDs, enums, dataclasses) into JSON as orjson, which this
module used to wrap, did. Swapping the backend only touches this module.
"""

from __future__ import annotations

import dataclasses
import enum
import json
import uuid
from collections.abc import Iterable
from datetime import date, datetime, time
from typing import Any

# Subclasses ValueError.
JSONDecodeError = json.JSONDecodeError


def _default(obj: Any) -> Any:
    """JSON for a value json can't serialize itself."""
    if isinstance(obj, (datetime, date, time)):
        return obj.isoformat()
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if isinstance(obj, enum.Enum):
        return obj.value
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return dataclasses.asdict(obj)
    raise TypeError(f"Type is not JSON serializable: {type(obj).__name__}")


def loads(data: str | bytes | bytearray | memoryview) -> Any:
    """Deserialize JSON text or UTF-8 bytes."""
    if isinstance(data, memoryview):
        data = data.tobytes()
    return json.loads(data)


def dumps(obj: Any, indent: bool = False) -> str:
    """Serialize `obj` to a compact JSON string, or 2-space indented with `indent`.

    Non-ASCII characters are emitted as UTF-8, not \\u escapes. NaN and
    infinity, which JSON has no value for, raise ValueError.
    """
    if indent:
        return json.dumps(
            obj, ensure_ascii=False, allow_nan=False, indent=2, default=_default
        )
    return json.dumps(
        obj,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        default=_default,
    )


def dumps_lines(items: Iterable[Any]) -> str:
    """Serialize `items` as JSON Lines: one compact JSON document per line."""
    return "".join(dumps(item) + "\n" for item in items)
