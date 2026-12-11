"""Test the optional Rust backend seam.

These cover the guard and the schema handshake, not commonmeta-rs itself. The
tests that need the extra skip when it isn't installed, so the suite stays green
on a plain `pip install commonmeta-py` and on Python 3.9.
"""

import json

import pytest

from commonmeta.backend import (
    BACKEND_PYTHON_SUPPORTED,
    BackendError,
    _load,
    backend_available,
    require_backend,
)
from commonmeta.schema_utils import COMMONMETA_SCHEMA_URI

needs_backend = pytest.mark.skipif(
    not backend_available(), reason="commonmeta-py[backend] not installed"
)


def test_backend_available_is_a_bool():
    """backend_available() answers rather than raising, either way."""
    assert isinstance(backend_available(), bool)


@pytest.mark.skipif(
    not BACKEND_PYTHON_SUPPORTED, reason="the version gate fires first below 3.14"
)
def test_require_backend_without_extra(monkeypatch):
    """Without commonmeta_rs importable, the error says how to install it."""
    import builtins

    real_import = builtins.__import__

    def missing(name, *args, **kwargs):
        if name == "commonmeta_rs":
            raise ImportError("No module named 'commonmeta_rs'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", missing)
    _load.cache_clear()
    with pytest.raises(BackendError, match=r"commonmeta-py\[backend\]"):
        require_backend()
    _load.cache_clear()


@pytest.mark.skipif(
    BACKEND_PYTHON_SUPPORTED, reason="only applies below the backend's Python floor"
)
def test_require_backend_below_python_floor():
    """Below 3.14 the backend can't exist, and the error says so rather than
    suggesting an install that would fail."""
    _load.cache_clear()
    with pytest.raises(BackendError, match="requires Python 3.14"):
        require_backend()
    _load.cache_clear()


def test_backend_commands_registered_only_when_supported():
    """The CLI lists the backend commands only where they could run."""
    from commonmeta.cli import cli

    backend_commands = {
        "build",
        "enrich",
        "export",
        "import",
        "list",
        "match",
        "migrate",
        "search",
        "settings",
        "stats",
        "validate",
    }
    listed = set(cli.commands)
    if BACKEND_PYTHON_SUPPORTED:
        assert backend_commands <= listed
    else:
        assert not (backend_commands & listed)
    # a record is converted and deposited without a native extension either way
    assert {"convert", "put", "push", "encode", "decode"} <= listed


@needs_backend
def test_schema_versions_agree():
    """py and rs must encode the same commonmeta schema: they share a persistent
    store, where a mismatch persists rather than being recomputed."""
    backend = require_backend()
    assert backend.__commonmeta_schema__ == COMMONMETA_SCHEMA_URI


@needs_backend
def test_mismatched_schema_is_rejected(monkeypatch):
    """A backend targeting a different schema fails loudly at load."""
    import commonmeta_rs

    monkeypatch.setattr(
        commonmeta_rs,
        "__commonmeta_schema__",
        "https://commonmeta.org/commonmeta_v0.18.json",
        raising=False,
    )
    _load.cache_clear()
    with pytest.raises(BackendError, match="different commonmeta schema"):
        require_backend()
    _load.cache_clear()


@needs_backend
def test_parquet_roundtrip():
    """MetadataList.write(to="parquet") round-trips through the backend."""
    import json

    from commonmeta import MetadataList

    records = [
        {
            "id": f"https://doi.org/10.5555/{i}",
            "type": "JournalArticle",
            "title": f"Test {i}",
        }
        for i in range(5)
    ]
    metalist = MetadataList({"items": records}, via="commonmeta")
    data = metalist.write(to="parquet")
    assert isinstance(data, bytes) and len(data) > 0

    backend = require_backend()
    back = backend.read_parquet(data)
    assert len(back) == 5
    assert [i["id"] for i in back] == [r["id"] for r in records]
    # the round-trip is lossless: each row carries the full record as JSON
    assert back[0]["title"] == "Test 0"
    assert json.loads(metalist.write(to="commonmeta"))[0]["id"] == records[0]["id"]


@needs_backend
def test_convert_reads_from_local_store_offline(monkeypatch, tmp_path):
    """A pid in the local SQLite store is served offline, no network."""
    from commonmeta import Metadata

    db = str(tmp_path / "store.sqlite3")
    doi = "https://doi.org/10.5555/offline-hit"
    # the store holds raw provider records; commonmeta is derived on read
    require_backend().upsert_pid_records(
        [
            (
                "10.5555/offline-hit",
                1,
                json.dumps(
                    {
                        "DOI": "10.5555/offline-hit",
                        "type": "journal-article",
                        "title": ["An Offline Hit"],
                    }
                ),
            )
        ],
        db,
    )
    monkeypatch.setenv("COMMONMETA_DB", db)

    subject = Metadata(doi, no_network=True)
    assert subject.is_valid
    # served straight from the store as commonmeta, bypassing any reader
    assert subject.via == "commonmeta"
    assert subject.id == doi
    assert subject.type == "JournalArticle"


@needs_backend
def test_convert_offline_miss_raises(monkeypatch, tmp_path):
    """--no-network with a pid absent from the store raises, never fetches."""
    from commonmeta import Metadata
    from commonmeta.backend import BackendError

    db = str(tmp_path / "store.sqlite3")
    require_backend().upsert_pid_records(
        [("10.5555/present", 1, json.dumps({"DOI": "10.5555/present"}))], db
    )
    monkeypatch.setenv("COMMONMETA_DB", db)

    with pytest.raises(BackendError, match="requires network access"):
        Metadata("https://doi.org/10.5555/absent", no_network=True)


@needs_backend
def test_convert_offline_miss_no_database_raises(monkeypatch, tmp_path):
    """--no-network with no database at all names the missing file."""
    from commonmeta import Metadata
    from commonmeta.backend import BackendError

    monkeypatch.setenv("COMMONMETA_DB", str(tmp_path / "does-not-exist.sqlite3"))
    with pytest.raises(BackendError, match="no local database"):
        Metadata("https://doi.org/10.5555/absent", no_network=True)


@needs_backend
def test_get_doi_ra_uses_prefix_cache(monkeypatch, tmp_path):
    """get_doi_ra reads the SQLite prefixes cache before any network call."""
    from commonmeta import doi_utils

    db = str(tmp_path / "store.sqlite3")
    # the prefixes cache needs the database file to exist
    require_backend().open_pid_records_writer(db)
    require_backend().store_doi_ra_sqlite("10.7554/elife.01567", "Crossref", db)
    monkeypatch.setenv("COMMONMETA_DB", db)

    def _no_http(*args, **kwargs):
        raise AssertionError("network call despite a prefix-cache hit")

    monkeypatch.setattr(doi_utils.requests, "get", _no_http)
    assert doi_utils.get_doi_ra("10.7554/elife.01567") == "Crossref"


@needs_backend
def test_get_doi_ra_no_network_miss_returns_none(monkeypatch, tmp_path):
    """Under no_network a prefix-cache miss returns None, no network."""
    from commonmeta import doi_utils

    db = str(tmp_path / "store.sqlite3")
    require_backend().open_pid_records_writer(db)
    monkeypatch.setenv("COMMONMETA_DB", db)

    def _no_http(*args, **kwargs):
        raise AssertionError("network call under no_network")

    monkeypatch.setattr(doi_utils.requests, "get", _no_http)
    assert doi_utils.get_doi_ra("10.99999/uncached", no_network=True) is None


@needs_backend
def test_get_doi_ra_caches_after_fetch(monkeypatch, tmp_path):
    """A network resolve is written back to the prefixes cache."""
    from commonmeta import doi_utils

    db = str(tmp_path / "store.sqlite3")
    require_backend().open_pid_records_writer(db)
    monkeypatch.setenv("COMMONMETA_DB", db)

    calls = []

    class _Resp:
        status_code = 200

        @staticmethod
        def json():
            return [{"RA": "DataCite"}]

    def _fake_get(url, *args, **kwargs):
        calls.append(url)
        return _Resp()

    monkeypatch.setattr(doi_utils.requests, "get", _fake_get)
    assert doi_utils.get_doi_ra("10.1234/example") == "DataCite"
    assert len(calls) == 1
    # now cached: a second call hits the store, not the network
    assert require_backend().lookup_doi_ra_sqlite("10.1234/example", db) == "DataCite"
    assert doi_utils.get_doi_ra("10.1234/example") == "DataCite"
    assert len(calls) == 1


@needs_backend
def test_orcid_reads_from_the_store_offline(monkeypatch, tmp_path):
    """An ORCID in the local store is served offline via the backend.

    convert <orcid> checks the store first and only falls back to the ORCID API
    when the record is absent (and --no-network isn't set). ORCID records live
    in the transport table under source id 4, as the record XML the API serves.
    """
    from conformance_common import fixture_path, read_text

    from commonmeta import Metadata

    db = str(tmp_path / "store.sqlite3")
    orcid = "0000-0002-0068-716X"
    require_backend().upsert_pid_records(
        [(orcid, 4, read_text(fixture_path("orcid_xml", f"{orcid}.xml")))], db
    )
    monkeypatch.setenv("COMMONMETA_DB", db)

    subject = Metadata(orcid, via="orcid", no_network=True)
    assert subject.is_valid
    assert subject.entity_type == "person"
    assert subject.id == f"https://orcid.org/{orcid}"
    assert subject.name == "Cameron Neylon"


# ── The cache store: read after the main store, written after a fetch ─────────


def test_resolve_cache_db_path_precedence(monkeypatch, tmp_path):
    """Explicit path, then CACHE_DB, then the per-user data directory."""
    from commonmeta.backend import resolve_cache_db_path

    monkeypatch.setenv("CACHE_DB", str(tmp_path / "from-env.sqlite3"))
    assert resolve_cache_db_path(str(tmp_path / "explicit.sqlite3")).endswith(
        "explicit.sqlite3"
    )
    assert resolve_cache_db_path().endswith("from-env.sqlite3")

    monkeypatch.delenv("CACHE_DB")
    assert resolve_cache_db_path().endswith("commonmeta/cache.sqlite3")


_CROSSREF_MESSAGE = {
    "DOI": "10.5555/cached",
    "type": "journal-article",
    "title": ["A Cached Article"],
    "author": [{"given": "Josiah", "family": "Carberry"}],
    "via": "crossref",
}


@needs_backend
def test_read_falls_back_to_the_cache_store(monkeypatch, tmp_path):
    """A pid missing from the main store is served from the cache."""
    from commonmeta import Metadata

    cache = str(tmp_path / "cache.sqlite3")
    require_backend().upsert_pid_records(
        [("10.5555/cached", 1, json.dumps(_CROSSREF_MESSAGE))], cache
    )
    monkeypatch.setenv("COMMONMETA_DB", str(tmp_path / "absent.sqlite3"))
    monkeypatch.setenv("CACHE_DB", cache)

    subject = Metadata("https://doi.org/10.5555/cached", no_network=True)

    assert subject.via == "commonmeta"
    assert subject.title == "A Cached Article"


@needs_backend
def test_fetch_is_written_to_the_cache_store(monkeypatch, tmp_path):
    """What had to be fetched is cached, so the next read is local."""
    import commonmeta.metadata as metadata_module
    from commonmeta import Metadata

    cache = str(tmp_path / "cache.sqlite3")
    monkeypatch.setenv("COMMONMETA_DB", str(tmp_path / "absent.sqlite3"))
    monkeypatch.setenv("CACHE_DB", cache)
    monkeypatch.setattr(
        metadata_module, "get_crossref", lambda pid, **kwargs: dict(_CROSSREF_MESSAGE)
    )

    fetched = Metadata("https://doi.org/10.5555/cached")
    assert fetched.title == "A Cached Article"

    # the second read needs neither the network nor the patched fetcher
    monkeypatch.setattr(
        metadata_module,
        "get_crossref",
        lambda pid, **kwargs: pytest.fail("fetched again instead of reading the cache"),
    )
    assert (
        Metadata("https://doi.org/10.5555/cached", no_network=True).via == "commonmeta"
    )


@needs_backend
def test_orcid_fetch_is_cached_as_xml(monkeypatch, tmp_path):
    """ORCID is fetched and cached as the record XML the store keeps."""
    from conformance_common import fixture_path, read_text

    import commonmeta.metadata as metadata_module
    from commonmeta import Metadata

    orcid = "0000-0002-0068-716X"
    xml = read_text(fixture_path("orcid_xml", f"{orcid}.xml"))
    cache = str(tmp_path / "cache.sqlite3")
    monkeypatch.setenv("COMMONMETA_DB", str(tmp_path / "absent.sqlite3"))
    monkeypatch.setenv("CACHE_DB", cache)
    monkeypatch.setattr(metadata_module, "get_orcid_xml", lambda pid, **kwargs: xml)

    subject = Metadata(f"https://orcid.org/{orcid}")
    assert subject.entity_type == "person"
    assert subject.family_name == "Neylon"
    # affiliations are why the XML reader is used rather than the person JSON
    assert subject.affiliations

    # cached as XML under the ORCID source id, so the store reads it back
    stored = require_backend().read_person_commonmeta_sqlite(orcid, cache)
    assert json.loads(stored)[0]["family_name"] == "Neylon"

    monkeypatch.setattr(
        metadata_module,
        "get_orcid_xml",
        lambda pid, **kwargs: pytest.fail("fetched again instead of reading the cache"),
    )
    assert (
        Metadata(f"https://orcid.org/{orcid}", no_network=True).family_name == "Neylon"
    )


@needs_backend
def test_an_unwritable_cache_does_not_fail_the_read(monkeypatch, tmp_path):
    """The cache is an accelerator: a write it cannot do is not an error."""
    import commonmeta.metadata as metadata_module
    from commonmeta import Metadata

    monkeypatch.setenv("COMMONMETA_DB", str(tmp_path / "absent.sqlite3"))
    monkeypatch.setenv(
        "CACHE_DB", str(tmp_path / "no-such-directory" / "cache.sqlite3")
    )
    monkeypatch.setattr(
        metadata_module, "get_crossref", lambda pid, **kwargs: dict(_CROSSREF_MESSAGE)
    )

    subject = Metadata("https://doi.org/10.5555/cached")

    assert subject.title == "A Cached Article"


# --- MetadataList(engine="rust") ---------------------------------------------

_CROSSREF_ITEMS = [
    {
        "DOI": "10.5555/engine-1",
        "type": "journal-article",
        "title": ["First article"],
        "author": [{"given": "Ann", "family": "Author"}],
        "issued": {"date-parts": [[2024, 1, 2]]},
    },
    {
        "DOI": "10.5555/engine-2",
        "type": "book-chapter",
        "title": ["Second chapter"],
        "issued": {"date-parts": [[2023]]},
    },
]


@needs_backend
def test_metadata_list_rust_engine_reads_crossref():
    """engine='rust' reads the same records the Python readers find."""
    from commonmeta import MetadataList

    string = json.dumps({"items": _CROSSREF_ITEMS})
    rust = MetadataList(string, via="crossref", engine="rust")
    python = MetadataList(string, via="crossref")

    assert [m.id for m in rust.items] == [m.id for m in python.items]
    assert [m.type for m in rust.items] == ["JournalArticle", "BookChapter"]
    assert [m.title for m in rust.items] == ["First article", "Second chapter"]
    assert rust.is_valid
    written = json.loads(rust.write(to="commonmeta"))
    assert [r["id"] for r in written] == [
        "https://doi.org/10.5555/engine-1",
        "https://doi.org/10.5555/engine-2",
    ]


@needs_backend
def test_metadata_list_rust_engine_reports_an_unreadable_item():
    """An item the backend can't read comes back invalid, not as an exception."""
    from commonmeta import MetadataList

    string = json.dumps({"items": [_CROSSREF_ITEMS[0], {"title": 5}]})
    subject = MetadataList(string, via="crossref", engine="rust")

    assert len(subject.items) == 2
    assert subject.items[0].is_valid
    assert not subject.items[1].is_valid
    assert subject.items[1].errors
    assert not subject.is_valid


@needs_backend
def test_metadata_list_rust_engine_makes_no_network_requests():
    """A journal with an ISSN is read from the record, not resolved online, and
    the backend's network setting is restored afterwards."""
    from commonmeta import MetadataList

    backend = require_backend()
    if not hasattr(backend, "set_no_network"):
        pytest.skip("commonmeta-rs without set_no_network (<= 0.13.6)")
    journal = {
        "DOI": "10.5555/engine-journal",
        "type": "journal",
        "title": ["A Journal"],
        "ISSN": ["1234-5679"],
    }
    before = backend.is_no_network()
    subject = MetadataList(
        json.dumps({"items": [journal]}), via="crossref", engine="rust"
    )

    assert backend.is_no_network() == before
    assert len(subject.items) == 1


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"via": "crossref", "engine": "go"}, "engine must be one of"),
    ],
)
def test_metadata_list_rejects_an_unknown_engine_or_format(kwargs, message):
    from commonmeta import MetadataList

    string = json.dumps({"items": []}) if kwargs["via"] == "crossref" else "[]"
    with pytest.raises(ValueError, match=message):
        MetadataList(string, **kwargs)


def _datacite_api_list() -> str:
    """A DataCite API list response with two records."""
    with open("tests/fixtures/datacite.json", encoding="utf-8") as file:
        first = json.load(file)
    second = {
        **first,
        "doi": "10.5438/engine-2",
        "id": "https://doi.org/10.5438/engine-2",
    }
    return json.dumps(
        {
            "data": [
                {
                    "id": record["doi"],
                    "type": "dois",
                    "attributes": record,
                    "relationships": {"client": {"data": {"id": "datacite.blog"}}},
                }
                for record in (first, second)
            ]
        }
    )


@needs_backend
@pytest.mark.parametrize("engine", ["python", "rust"])
def test_metadata_list_reads_a_datacite_api_list(engine):
    """Both engines read a DataCite API list response, {"data": [...]}."""
    from commonmeta import MetadataList

    subject = MetadataList(_datacite_api_list(), via="datacite", engine=engine)

    assert [m.id for m in subject.items] == [
        "https://doi.org/10.5438/4k3m-nyvg",
        "https://doi.org/10.5438/engine-2",
    ]
    assert all(m.is_valid for m in subject.items)


@needs_backend
def test_metadata_list_rust_engine_reads_datacite_as_python_does():
    from commonmeta import MetadataList

    string = _datacite_api_list()
    rust = MetadataList(string, via="datacite", engine="rust")
    python = MetadataList(string, via="datacite")

    assert [m.id for m in rust.items] == [m.id for m in python.items]
    assert [m.type for m in rust.items] == [m.type for m in python.items]


_ORCID_RECORD = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<record:record xmlns:common="http://www.orcid.org/ns/common"
               xmlns:person="http://www.orcid.org/ns/person"
               xmlns:personal-details="http://www.orcid.org/ns/personal-details"
               xmlns:record="http://www.orcid.org/ns/record"
               path="/0009-0007-0779-1000">
    <common:orcid-identifier>
        <common:uri>https://orcid.org/0009-0007-0779-1000</common:uri>
        <common:path>0009-0007-0779-1000</common:path>
        <common:host>orcid.org</common:host>
    </common:orcid-identifier>
    <person:person path="/0009-0007-0779-1000/person">
        <person:name visibility="public" path="0009-0007-0779-1000">
            <personal-details:given-names>Yumi</personal-details:given-names>
            <personal-details:family-name>Shin</personal-details:family-name>
        </person:name>
    </person:person>
</record:record>"""


def _orcid_summaries(path, records: list[tuple[str, str]]) -> str:
    """An ORCID summaries .tar.gz holding `records` as (name, body) entries."""
    import io
    import tarfile

    with tarfile.open(path, "w:gz") as tar:
        for name, body in records:
            data = body.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return str(path)


@needs_backend
def test_metadata_list_rust_engine_reads_an_orcid_summaries_archive(tmp_path):
    from commonmeta import MetadataList

    if not hasattr(require_backend(), "read_orcid_summaries"):
        pytest.skip("commonmeta-rs without read_orcid_summaries")
    archive = _orcid_summaries(
        tmp_path / "summaries.tar.gz",
        [
            ("summaries/000/a.xml", _ORCID_RECORD),
            ("summaries/001/b.xml", "<not-a-record/>"),
        ],
    )
    subject = MetadataList(archive, via="orcid_xml", engine="rust")

    assert len(subject.items) == 2
    assert subject.items[0].id == "https://orcid.org/0009-0007-0779-1000"
    assert subject.items[0].is_valid
    assert not subject.items[1].is_valid
    assert subject.items[1].errors
    limited = MetadataList(archive, via="orcid_xml", engine="rust", limit=1)
    assert len(limited.items) == 1


@pytest.mark.parametrize(
    "engine, given_a_path, message",
    [
        ("python", True, "engine='rust'"),
        ("rust", False, "summaries .tar.gz"),
    ],
)
def test_metadata_list_reads_orcid_xml_from_an_archive_with_rust_only(
    tmp_path, engine, given_a_path, message
):
    from commonmeta import MetadataList

    archive = _orcid_summaries(tmp_path / "summaries.tar.gz", [])
    with pytest.raises(ValueError, match=message):
        MetadataList(
            archive if given_a_path else _ORCID_RECORD, via="orcid_xml", engine=engine
        )


def _needs_list_backend():
    """Skip unless the backend reads and writes whole lists (write_list)."""
    if not backend_available() or not hasattr(require_backend(), "write_list"):
        pytest.skip("commonmeta-rs without read_list/write_list")


def _fixture(name: str) -> str:
    with open(f"tests/fixtures/{name}", encoding="utf-8") as file:
        return file.read()


def _commonmeta_list() -> str:
    """A commonmeta v1.0 list, as the Python writer writes one."""
    from commonmeta import MetadataList

    return MetadataList(_fixture("crossref-list.json"), via="crossref").write()


def _inveniordm_list() -> str:
    return json.dumps(
        [
            json.loads(_fixture("inveniordm-rogue-scholar.json")),
            json.loads(_fixture("inveniordm-software.json")),
        ]
    )


_LISTS = {
    "commonmeta": _commonmeta_list,
    "crossref": lambda: _fixture("crossref-list.json"),
    "datacite": lambda: _datacite_api_list(),
    "inveniordm": _inveniordm_list,
    "openalex": lambda: _fixture("openalex-list.json"),
    "schema_org": lambda: _fixture("schema_org_list.json"),
}


@pytest.mark.parametrize("via", sorted(_LISTS))
def test_metadata_list_rust_engine_reads_the_records_python_does(via):
    from commonmeta import MetadataList

    _needs_list_backend()
    text = _LISTS[via]()
    rust = MetadataList(text, via=via, engine="rust")
    python = MetadataList(text, via=via, no_network=True)

    assert len(rust.items) > 0
    assert [m.id for m in rust.items] == [m.id for m in python.items]
    assert [m.type for m in rust.items] == [m.type for m in python.items]
    assert all(m.is_valid for m in rust.items)


def test_metadata_list_rust_engine_reads_a_csl_list():
    """CSL records read alike, but commonmeta-rs takes the DOI or URL as the
    id where the Python reader keeps the citation key."""
    from commonmeta import MetadataList

    _needs_list_backend()
    text = _fixture("csl-list.json")
    rust = MetadataList(text, via="csl", engine="rust")
    python = MetadataList(text, via="csl")

    assert len(rust.items) == len(python.items) > 0
    assert all(m.is_valid for m in rust.items)
    assert rust.items[0].id == "https://doi.org/10.1371/journal.pone.0134826"


def _count(to: str, output: str) -> int:
    """How many records a written list holds."""
    import re

    if to == "bibtex":
        return len(re.findall(r"^@", output, re.MULTILINE))
    if to == "ris":
        return output.count("TY  -")
    if to == "crossref_xml":
        return output.count("<doi_data>")
    if to == "citation":
        return output.count('class="csl-entry"') or len(output.strip().splitlines())
    data = json.loads(output)
    return len(data["message"]["items"]) if to == "crossref" else len(data)


@pytest.mark.parametrize(
    "to",
    [
        "bibtex",
        "commonmeta",
        "crossref",
        "crossref_xml",
        "csl",
        "inveniordm",
        "openalex",
        "ris",
        "schema_org",
    ],
)
def test_metadata_list_rust_engine_writes_every_record(to):
    from commonmeta import MetadataList

    _needs_list_backend()
    subject = MetadataList(_fixture("crossref-list.json"), via="crossref")
    rust = subject.write(to=to, engine="rust")
    python = subject.write(to=to)

    assert isinstance(rust, str)
    assert _count(to, rust) == _count(to, python) > 0


def test_metadata_list_rust_engine_writes_citations():
    from commonmeta import MetadataList

    _needs_list_backend()
    subject = MetadataList(_fixture("crossref-list.json"), via="crossref")
    output = subject.write(to="citation", engine="rust", style="apa")

    assert isinstance(output, str)
    assert subject.items[0].title.split(":")[0] in output


def test_metadata_list_rust_engine_writes_the_engine_it_read_with():
    """A list read with engine='rust' is written with it too, and the commonmeta
    it writes is what the Python writer writes for the same records."""
    from commonmeta import MetadataList

    _needs_list_backend()
    subject = MetadataList(
        _fixture("crossref-list.json"), via="crossref", engine="rust"
    )

    assert subject.engine == "rust"
    assert json.loads(subject.write()) == json.loads(subject.write(engine="python"))


def test_metadata_list_rust_engine_writes_datacite():
    from commonmeta import MetadataList

    _needs_list_backend()
    subject = MetadataList(_datacite_api_list(), via="datacite")
    rust = json.loads(subject.write(to="datacite", engine="rust"))
    python = json.loads(subject.write(to="datacite"))

    assert (
        [r["doi"] for r in rust]
        == [r["doi"] for r in python]
        == [
            "10.5438/4k3m-nyvg",
            "10.5438/engine-2",
        ]
    )


def test_metadata_list_rust_engine_reports_a_record_the_format_refuses():
    """A Crossref record without authors is no DataCite record: commonmeta-rs
    refuses the list, reported as a write error."""
    from commonmeta import MetadataList

    _needs_list_backend()
    subject = MetadataList(_fixture("crossref-list.json"), via="crossref")

    assert subject.write(to="datacite", engine="rust") is None
    assert "creators" in subject.write_errors
    assert not subject.is_valid


def test_metadata_list_rust_engine_writes_the_crossref_deposit_head():
    from commonmeta import MetadataList

    _needs_list_backend()
    subject = MetadataList(
        _fixture("crossref-list.json"),
        via="crossref",
        depositor="Front Matter",
        email="deposits@example.org",
        registrant="Example Registrant",
    )
    xml = subject.write(to="crossref_xml", engine="rust")

    assert "<depositor_name>Front Matter</depositor_name>" in xml
    assert "<email_address>deposits@example.org</email_address>" in xml
    assert "<registrant>Example Registrant</registrant>" in xml


def test_metadata_list_rust_engine_writes_json_lines(tmp_path):
    from commonmeta import MetadataList

    _needs_list_backend()
    path = tmp_path / "out.jsonl"
    subject = MetadataList(
        _fixture("crossref-list.json"), via="crossref", file=str(path)
    )
    subject.write(engine="rust")

    lines = path.read_text().splitlines()
    assert len(lines) == len(subject.items)
    assert json.loads(lines[0])["id"] == subject.items[0].id


def test_metadata_list_write_rejects_an_unknown_engine():
    from commonmeta import MetadataList

    subject = MetadataList(json.dumps({"items": []}), via="crossref")
    with pytest.raises(ValueError, match="engine must be one of"):
        subject.write(engine="go")
