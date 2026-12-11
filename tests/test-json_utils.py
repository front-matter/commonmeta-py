"""json_utils tests"""

import json

import pytest

from commonmeta import json_utils


@pytest.mark.parametrize(
    "obj",
    [
        {},
        [],
        {"title": "Über Käse", "n": 1, "ok": True, "none": None},
        [{"id": "https://doi.org/10.5555/1"}, {"id": "https://doi.org/10.5555/2"}],
    ],
)
def test_dumps_returns_str_that_round_trips(obj):
    out = json_utils.dumps(obj)
    assert isinstance(out, str)
    assert json.loads(out) == obj


def test_dumps_is_compact_and_keeps_non_ascii():
    assert json_utils.dumps({"a": [1, 2], "b": "é"}) == '{"a":[1,2],"b":"é"}'


def test_dumps_indent():
    assert json_utils.dumps({"a": 1}, indent=True) == '{\n  "a": 1\n}'


@pytest.mark.parametrize("data", ['{"a":1}', b'{"a":1}'])
def test_loads_accepts_str_and_bytes(data):
    assert json_utils.loads(data) == {"a": 1}


def test_loads_error_is_a_stdlib_json_decode_error():
    with pytest.raises(json.JSONDecodeError):
        json_utils.loads("{not json")
    assert issubclass(json_utils.JSONDecodeError, ValueError)


def test_dumps_lines():
    out = json_utils.dumps_lines([{"a": 1}, {"b": "é"}])
    assert out == '{"a":1}\n{"b":"é"}\n'
    assert [json.loads(line) for line in out.splitlines()] == [{"a": 1}, {"b": "é"}]


def test_dumps_lines_empty():
    assert json_utils.dumps_lines([]) == ""


def test_dumps_writes_what_json_has_no_type_for():
    import enum
    import uuid
    from dataclasses import dataclass
    from datetime import date, datetime, timezone

    class Kind(enum.Enum):
        ARTICLE = "JournalArticle"

    @dataclass
    class Point:
        x: int

    out = json_utils.dumps(
        {
            "published": date(2024, 1, 2),
            "updated": datetime(2024, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
            "id": uuid.UUID("12345678-1234-5678-1234-567812345678"),
            "type": Kind.ARTICLE,
            "point": Point(1),
        }
    )
    assert json.loads(out) == {
        "published": "2024-01-02",
        "updated": "2024-01-02T03:04:05+00:00",
        "id": "12345678-1234-5678-1234-567812345678",
        "type": "JournalArticle",
        "point": {"x": 1},
    }


def test_dumps_rejects_what_is_not_json():
    with pytest.raises(TypeError):
        json_utils.dumps({"a": object()})
    with pytest.raises(ValueError):
        json_utils.dumps({"a": float("nan")})


def test_loads_accepts_memoryview():
    assert json_utils.loads(memoryview(b'{"a":1}')) == {"a": 1}
