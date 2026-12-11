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
