"""Metadata"""

from __future__ import annotations

import os
from os import path
from typing import Any

import yaml

from . import json_utils as json
from .backend import (
    BackendError,
    backend_available,
    require_backend,
    resolve_cache_db_path,
    resolve_db_path,
)
from .base_utils import dig, parse_xml, wrap
from .doi_utils import doi_from_url
from .io_utils import get_extension, write_output
from .readers.bibtex_reader import read_bibtex
from .readers.cff_reader import get_cff, read_cff
from .readers.codemeta_reader import (
    get_codemeta,
    read_codemeta,
)
from .readers.commonmeta_reader import read_commonmeta
from .readers.crossref_reader import (
    get_crossref,
    read_crossref,
)
from .readers.crossref_xml_reader import (
    get_crossref_xml,
    read_crossref_xml,
)
from .readers.csl_reader import read_csl
from .readers.datacite_reader import (
    get_datacite,
    read_datacite,
)
from .readers.datacite_xml_reader import read_datacite_xml
from .readers.inveniordm_reader import (
    get_inveniordm,
    read_inveniordm,
    read_inveniordm_parent,
)
from .readers.openalex_reader import (
    get_openalex,
    read_openalex,
)
from .readers.orcid_reader import read_orcid
from .readers.orcid_xml_reader import get_orcid_xml, parse_orcid_xml, read_orcid_xml
from .readers.pdf_reader import read_pdf
from .readers.ris_reader import read_ris
from .readers.ror_reader import get_ror, read_ror
from .readers.schema_org_reader import (
    get_schema_org,
    read_schema_org,
)
from .schema_utils import json_schema_errors, xml_schema_errors
from .utils import (
    find_entity_type,
    find_from_format,
    is_chain_object,
    normalize_id,
    validate_orcid,
    validate_ror,
)
from .writers.bibtex_writer import write_bibtex, write_bibtex_list
from .writers.citation_writer import write_citation, write_citation_list
from .writers.commonmeta_writer import write_commonmeta, write_commonmeta_list
from .writers.crossref_writer import write_crossref, write_crossref_list
from .writers.crossref_xml_writer import (
    CrossrefError,
    push_crossref_xml,
    push_crossref_xml_list,
    tostring,
    write_crossref_xml,
    write_crossref_xml_list,
)
from .writers.csl_writer import write_csl, write_csl_list
from .writers.datacite_writer import write_datacite, write_datacite_list
from .writers.inveniordm_writer import (
    push_inveniordm,
    push_inveniordm_list,
    write_inveniordm,
    write_inveniordm_list,
)
from .writers.openalex_writer import write_openalex, write_openalex_list
from .writers.orcid_writer import write_orcid
from .writers.ris_writer import write_ris, write_ris_list
from .writers.ror_writer import write_ror
from .writers.schema_org_writer import write_schema_org, write_schema_org_list

# States where there is no resolved resource to validate, so the record is
# neither valid nor a schema error.
UNRESOLVED_STATES = ("not_found", "forbidden", "bad_request", "timeout")

# Sources a fetched record can be cached as, keyed by the reader that fetched
# it, with the source ids the transport store uses. Each is cached in the shape
# the store keeps: JSON for Crossref, DataCite and ROR, and the record XML the
# API serves for ORCID.
_CACHE_SOURCE_IDS = {"crossref": 1, "datacite": 2, "ror": 3, "orcid": 4}


def _datacite_envelope(item: dict) -> dict:
    """A DataCite list item (its attributes, with the client id as `client`)
    as the DataCite API response for that one record."""
    client = item.get("client")
    data: dict[str, Any] = {"attributes": item}
    if client:
        data["relationships"] = {"client": {"data": {"id": client}}}
    return {"data": data}


# List formats MetadataList(engine="rust") can hand to the commonmeta-rs
# readers, with the name the backend knows the format by and the envelope it
# expects around a single list item (used with backends before read_list).
# The other formats' list items differ in shape from what the Rust readers take
# (schema.org's JSON-LD, for one), so they are read in Python only. ORCID XML
# lists, summaries archives, are read by commonmeta-rs alone (see
# MetadataList._read_orcid_summaries).
_RUST_LIST_READERS = {
    "commonmeta": ("commonmeta", lambda item: item),
    "crossref": ("crossref", lambda item: {"message": item}),
    "csl": ("csl", lambda item: item),
    "datacite": ("datacite", _datacite_envelope),
    "inveniordm": ("inveniordm", lambda item: item),
    "openalex": ("openalex", lambda item: item),
    "schema_org": ("schemaorg", lambda item: item),
}

# List formats MetadataList.write(engine="rust") renders with commonmeta-rs:
# the name the backend knows the format by and the file extensions it is
# written to. parquet, zip and tgz are written by commonmeta-rs either way.
_RUST_LIST_WRITERS = {
    "bibtex": ("bibtex", [".bib"]),
    "citation": ("citation", [".html"]),
    "commonmeta": ("commonmeta", [".json", ".jsonl"]),
    "crossref": ("crossref", [".json"]),
    "crossref_xml": ("crossref_xml", [".xml"]),
    "csl": ("csl", [".json"]),
    "datacite": ("datacite", [".json"]),
    "inveniordm": ("inveniordm", [".json"]),
    "openalex": ("openalex", [".json"]),
    "ris": ("ris", [".ris"]),
    "schema_org": ("schemaorg", [".json"]),
}

_ENGINES = ("python", "rust")


# pylint: disable=R0902
class Metadata:
    """Metadata"""

    # Attributes of a person or organization entity. _read_entity sets these with
    # setattr(), which type checkers can't follow, so they're declared here.
    # These are annotations only - no assignment - so no class attribute is
    # created and vars(instance) still holds exactly what was set, which is what
    # write_commonmeta() serializes. Only the entity branch sets them; a work
    # raises AttributeError on access, as it did before.
    given_name: str | None
    family_name: str | None
    name: str | None
    additional_names: list[str] | None
    affiliations: list[dict] | None
    urls: list[dict] | None
    country: str | None
    asserted_by: str | None
    acronym: str | None
    types: list[str] | None
    status: str | None
    established: int | None

    def __init__(self, string: str | dict[str, Any] | None, **kwargs):
        self.via = kwargs.get("via", None)
        # A source the caller named is read as named; one found from the DOI's
        # registration agency may fall back to the other agency.
        self._via_given = self.via is not None
        # Validating a record against the JSON schema is the dominant cost of
        # reading one (~0.5 ms of ~1.3 ms). Bulk callers converting a corpus opt
        # out via validate=False and validate separately if they need to, which
        # is what commonmeta-rs does - its `list` path doesn't validate either.
        # Reader errors are reported regardless.
        self._validate = kwargs.get("validate", True)
        # When set, reads must be served from the local SQLite store (Rust
        # backend) and never touch the network; a store miss raises rather than
        # falling back to an API. Mirrors commonmeta-rs' --no-network. Private
        # (underscore) so write_commonmeta doesn't serialize it into the record.
        self._no_network = kwargs.get("no_network", False)
        if isinstance(string, bytes):
            # a pdf handed over as the bytes it is, rather than as a path
            self.via = self.via or "pdf"
            data = self._get_metadata_from_string(string, self.via)
        elif isinstance(string, str):
            pid = normalize_id(string)
            if pid is not None and self.via is None:
                self.via = find_from_format(pid=pid, no_network=self._no_network)
            elif path.exists(string):
                with open(string, "rb") as file:
                    content = file.read()
                # a pdf is bytes rather than text, and says so in its first
                # bytes; decoding it as utf-8 raises on the first binary one
                if content.startswith(b"%PDF-"):
                    string = content
                    self.via = self.via or "pdf"
                else:
                    string = content.decode("utf-8")
                    if self.via is None:
                        self.via = find_from_format(string=string)
            if self.via is None:
                self.via = "commonmeta"
            data = self.get_metadata(pid=pid, string=string)
        # if string is an InvenioRDM chain object
        elif is_chain_object(string):
            self.via = "inveniordm"
            data = getattr(string, "_child", None)
            if data is None:
                raise ValueError("No valid input found")
            parent = getattr(string, "_parent", None)
            if parent is not None and hasattr(parent, "pids"):
                kwargs["parent_doi"] = dig(parent.pids, "doi.identifier")
        elif isinstance(string, dict):
            data = string
        else:
            raise ValueError("No valid input found")

        # InvenioRDM parent metadata (community DOI/ISSN, concept DOI/id) is not
        # read by read_inveniordm; resolve it here from the chain object (record
        # + parent) or the record itself and pass it through as kwargs.
        if self.via == "inveniordm":
            source = string if is_chain_object(string) else data
            kwargs = {**read_inveniordm_parent(source), **kwargs}

        meta = self.read_metadata(data=data, **kwargs)

        # A commonmeta document is a work, a person, or an organization. The
        # work attributes below don't apply to the other two (the schema sets
        # additionalProperties: false on each), so entity records take a
        # separate branch and are handled by _read_entity.
        self.entity_type = find_entity_type(meta)
        if self.entity_type != "work":
            self._read_entity(meta, **kwargs)
            return

        # required properties
        self.id = meta.get("id")  # pylint: disable=C0103
        self.type = meta.get("type")
        # recommended and optional properties
        self.additional_type = meta.get("additional_type")
        self.archive_locations = meta.get("archive_locations")
        self.container = meta.get("container")
        self.contributors = meta.get("contributors")
        self.title = meta.get("title")
        self.additional_titles = meta.get("additional_titles")
        self.date_published = meta.get("date_published")
        self.date_updated = meta.get("date_updated")
        self.dates = meta.get("dates")
        self.description = meta.get("description")
        self.additional_descriptions = meta.get("additional_descriptions")
        self.files = meta.get("files")
        self.funding_references = meta.get("funding_references")
        self.geo_locations = meta.get("geo_locations")
        self.identifiers = meta.get("identifiers")
        self.language = meta.get("language")
        self.license = meta.get("license")
        self.provider = meta.get("provider")
        self.publisher = meta.get("publisher")
        self.references = meta.get("references")
        self.relations = meta.get("relations")
        self.subjects = meta.get("subjects")
        self.url = meta.get("url")
        self.version = meta.get("version")
        self.edition = meta.get("edition")
        self.number = meta.get("number")
        # Who asserted single-valued fields filled in from another source than
        # the record, keyed by the field's path (e.g. "container.volume").
        self.provenance = meta.get("provenance")
        self.content = meta.get("content")
        self.image = meta.get("image")
        # other properties - vestigial registration timestamps, distinct
        # from the public date_published/date_updated above
        self.date_created = meta.get("date_created")
        self.date_registered = meta.get("date_registered")
        self.state = meta.get("state")

        # options needed for Crossref DOI registration
        self.depositor = kwargs.get("depositor", None)
        self.email = kwargs.get("email", None)
        self.registrant = kwargs.get("registrant", None)
        self.login_id = kwargs.get("login_id", None)
        self.login_passwd = kwargs.get("login_passwd", None)
        self.test_mode = kwargs.get("test_mode", False)

        # options needed for InvenioRDM registration
        self.host = kwargs.get("host", None)
        self.token = kwargs.get("token", None)
        self.legacy_conn = kwargs.get("legacy_conn", None)

        # Catch errors in the reader, then validate against JSON schema for
        # Commonmeta. Skip schema validation for not_found/forbidden/
        # bad_request/timeout states: there's no resolved resource to
        # validate (id/type are typically absent), and that's not a schema
        # error.
        #
        # write_commonmeta() is called directly rather than via self.write():
        # write() validates its own output and would repeat this exact check,
        # and json.loads(self.write()) would serialize to JSON only to parse it
        # straight back. This is the single commonmeta validation per record.
        # (write_commonmeta only returns None for a None metadata, never self.)
        #
        # validate=False skips only the schema check - reader errors still
        # surface. MetadataList passes it for bulk conversion; see _validate.
        self.errors = meta.get("errors", None) or (
            json_schema_errors(write_commonmeta(self) or {})
            if self._validate and meta.get("state", None) not in UNRESOLVED_STATES
            else None
        )
        self.write_errors = None
        self._set_validity()

    def _set_validity(self) -> None:
        """Recompute is_valid from the current read and write errors.

        Called after every validation rather than latching is_valid to False,
        so a failed write doesn't mark the record invalid for the rest of its
        life; write_errors always describes the most recent write.
        """
        self.is_valid = (
            getattr(self, "state", None) not in UNRESOLVED_STATES
            and self.errors is None
            and self.write_errors is None
        )

    # Attributes of a commonmeta person or organization entity, by entity_type.
    # Both share id/identifiers/urls/country/date_updated/asserted_by; the rest
    # are specific to one. Kept as an explicit allowlist because the schema sets
    # additionalProperties: false, so an attribute that isn't in the entity's
    # definition fails validation rather than being ignored.
    _ENTITY_ATTRIBUTES = {
        "person": (
            "id",
            "given_name",
            "family_name",
            "name",
            "additional_names",
            "description",
            "affiliations",
            "identifiers",
            "urls",
            "country",
            "date_updated",
            "asserted_by",
        ),
        "organization": (
            "id",
            "name",
            "acronym",
            "additional_names",
            "types",
            "status",
            "established",
            "date_updated",
            "identifiers",
            "urls",
            "country",
            "geo_locations",
            "relations",
            "asserted_by",
        ),
        # A container entity (rc16+): a journal, blog, repository, etc. keyed by
        # its identifiers rather than an id. No `id`; additionalProperties: false.
        "container": (
            "identifiers",
            "type",
            "title",
            "additional_titles",
            "description",
            "language",
            "license",
            "platform",
            "image",
            "publisher",
            "country",
            "first_page",
            "last_page",
            "volume",
            "issue",
            "location",
            "series",
            "url",
            "date_updated",
        ),
    }

    def _read_entity(self, meta: dict, **kwargs) -> None:
        """Populate a person or organization entity, then validate it.

        Mirrors the tail of __init__ for works: set the schema attributes, then
        run the record back through the commonmeta writer and JSON schema.
        """
        for attribute in self._ENTITY_ATTRIBUTES[self.entity_type]:
            setattr(self, attribute, meta.get(attribute))

        state = meta.get("state", None)
        self.state = state
        # Validated via write_commonmeta() rather than self.write(), for the
        # same reason as the work branch above: one validation per record.
        self.errors = meta.get("errors", None) or (
            json_schema_errors(write_commonmeta(self) or {})
            if self._validate and state not in UNRESOLVED_STATES
            else None
        )
        self.write_errors = None
        self._set_validity()

    def get_metadata(self, pid, string) -> dict:
        """Get metadata from various sources based on pid or string input."""
        via = self.via

        # Handle pid-based metadata retrieval
        if pid is not None:
            return self._get_metadata_from_pid(pid, via)
        # Handle string-based metadata parsing
        elif string is not None:
            return self._get_metadata_from_string(string, via)

        # Default fallback
        raise ValueError("No metadata found")

    def _read_pid_from_backend(self, pid, via) -> dict[str, Any] | None:
        """Try the local SQLite stores (Rust backend) before any network fetch.

        The imported store is read first, then the cache written by earlier
        fetches. Returns a record dict for the matching reader, or ``None`` when
        the backend and both databases are unavailable or the record is in
        neither. DOI/URL inputs come back already converted to commonmeta
        (``via`` is switched to ``"commonmeta"``); ROR and ORCID come back as
        their raw upstream JSON, which ``read_ror`` / ``read_orcid`` then
        convert. Never touches network.
        """
        if not backend_available():
            return None
        for db in (resolve_db_path(), resolve_cache_db_path()):
            record = self._read_pid_from_store(pid, via, db)
            if record is not None:
                return record
        return None

    def _read_pid_from_store(self, pid, via, db) -> dict[str, Any] | None:
        """Read one PID from one SQLite store, or None when it is not there."""
        if not os.path.exists(db):
            return None
        backend = require_backend()
        try:
            if via == "ror":
                raw = backend.fetch_ror_sqlite(pid, db)
                return {**raw, "via": "ror"} if raw is not None else None
            if via == "orcid":
                raw = backend.fetch_orcid_sqlite(pid, db)
                return {**raw, "via": "orcid"} if raw is not None else None
            # Any DOI/URL: the store keys works by their commonmeta id (DOI URL)
            # and returns the record already in commonmeta form.
            record = backend.read_sqlite_by_id(pid, db)
            if record is not None:
                self.via = "commonmeta"
                return dict(record)
        except Exception:
            # The backend is a best-effort accelerator: a malformed or
            # unmigrated database (e.g. "no such table") is a miss, not a fatal
            # error - fall back to the network path (or the no_network error).
            return None
        return None

    def _get_metadata_from_pid(self, pid, via) -> dict[str, Any]:
        """Helper method to get metadata from a PID.

        Reads from the local SQLite stores first when the Rust backend is
        installed and a database exists; only on a miss does it fetch over the
        network, writing what it fetched to the cache store so the next read is
        local. Under ``no_network`` a miss raises instead of fetching.
        """
        record = self._read_pid_from_backend(pid, via)
        if record is not None:
            return record
        if self._no_network:
            db = resolve_db_path()
            where = (
                f"no local database at '{db}'"
                if not os.path.exists(db)
                else f"'{pid}' is not in the local database '{db}'"
            )
            raise BackendError(
                f"fetching '{pid}' requires network access, but --no-network is "
                f"set: {where}. Run 'commonmeta import' to populate the database, "
                "or drop --no-network."
            )
        if via == "schema_org":
            record = get_schema_org(pid)
        elif via == "datacite":
            record = get_datacite(pid)
            if (
                not getattr(self, "_via_given", True)
                and record.get("state") == "not_found"
            ):
                # The agency lookup can name DataCite for a DOI DataCite has no
                # record of (10.2210/pdb4hhb/pdb) while Crossref still has it.
                fallback = get_crossref(pid)
                if fallback.get("state") != "not_found":
                    record, via = fallback, "crossref"
                    self.via = via
        elif via in ["crossref", "op"]:
            record = get_crossref(pid)
        elif via == "crossref_xml":
            record = get_crossref_xml(pid)
        elif via == "codemeta":
            record = get_codemeta(pid)
        elif via == "cff":
            record = get_cff(pid)
        elif via == "inveniordm":
            record = get_inveniordm(pid)
        elif via == "openalex":
            record = get_openalex(pid)
        elif via == "ror":
            record = get_ror(pid)
        elif via == "orcid":
            # fetched as the record XML the store keeps, so it can be cached
            # verbatim, and read by the XML reader that carries affiliations
            xml = get_orcid_xml(pid)
            if xml is None:
                return {"state": "not_found"}
            self._write_pid_to_cache(pid, via, xml)
            self.via = "orcid_xml"
            return parse_orcid_xml(xml) or {"state": "not_found"}
        else:
            return {"pid": pid}
        self._write_pid_to_cache(pid, via, record)
        return record

    def _write_pid_to_cache(self, pid, via, record) -> None:
        """Write a record that had to be fetched to the cache store.

        ``record`` is the payload as the provider served it: a dict for the JSON
        sources, or the record XML for ORCID, which is the shape the store keeps
        for each.

        The cache is an accelerator, so anything that makes a write impossible -
        no backend, a read-only or unwritable path, a provider that returned
        nothing - leaves it unwritten rather than failing the read. Only the
        sources the store has a reader for are cached, keyed by the bare PID the
        transport store uses.
        """
        source_id = _CACHE_SOURCE_IDS.get(via)
        if source_id is None or not record:
            return
        if isinstance(record, dict) and record.get("state", None) == "not_found":
            return
        if not backend_available():
            return
        backend = require_backend()
        if not hasattr(backend, "upsert_pid_records"):
            # commonmeta-rs older than 0.9.76 cannot write the transport store
            return
        key = doi_from_url(pid) or validate_ror(pid) or validate_orcid(pid) or pid
        try:
            if isinstance(record, str):
                raw = record
            else:
                stripped = {k: v for k, v in record.items() if k != "via"}
                raw = json.dumps(stripped)
            backend.upsert_pid_records([(key, source_id, raw)], resolve_cache_db_path())
        except Exception:
            return

    def _get_metadata_from_string(self, string, via) -> dict[str, Any]:
        """Helper method to get metadata from a string."""
        try:
            # XML formats
            if via == "datacite_xml":
                result = parse_xml(string)
                if isinstance(result, (dict, list)):
                    return (
                        dict(result) if isinstance(result, dict) else {"items": result}
                    )
                return {}
            elif via == "crossref_xml":
                result = parse_xml(string, dialect="crossref")
                if isinstance(result, (dict, list)):
                    return (
                        dict(result) if isinstance(result, dict) else {"items": result}
                    )
                return {}
            elif via == "orcid_xml":
                return parse_orcid_xml(string) or {}
            # YAML and other plain text formats
            elif via == "cff":
                return dict(yaml.safe_load(string) or {})
            elif via == "bibtex":
                return {"data": string}
            elif via == "ris":
                return {"data": string}
            elif via == "pdf":
                return {"data": string}
            # JSON-based formats
            elif via in [
                "commonmeta",
                "crossref",
                "datacite",
                "schema_org",
                "csl",
                "codemeta",
                "inveniordm",
                "openalex",
                "ror",
                "orcid",
            ]:
                return json.loads(string)
            else:
                raise ValueError("No input format found")
        except (TypeError, json.JSONDecodeError) as error:
            return {"error": str(error)}

    def read_metadata(self, data: dict[str, Any], **kwargs) -> dict[str, Any]:
        """Read and parse metadata from various formats."""
        via = (isinstance(data, dict) and data.get("via")) or self.via

        # All these reader methods should return a dict,
        # even though some may return Commonmeta objects that can be treated as dicts
        # "vraix" used to share this branch (vraix_reader.py also emits
        # commonmeta-shaped dicts), but it's disabled - see vraix_reader.py.
        if via == "commonmeta":
            return dict(read_commonmeta(data, **kwargs))
        elif via == "schema_org":
            return dict(read_schema_org(data))
        elif via == "datacite":
            return dict(read_datacite(data))
        elif via == "datacite_xml":
            return dict(read_datacite_xml(data))
        elif via in ["crossref", "op"]:
            return dict(read_crossref(data))
        elif via == "crossref_xml":
            return dict(read_crossref_xml(data))
        elif via == "csl":
            return dict(read_csl(data, **kwargs))
        elif via == "codemeta":
            return dict(read_codemeta(data))
        elif via == "cff":
            return dict(read_cff(data))
        elif via == "inveniordm":
            return dict(read_inveniordm(data, **kwargs))
        elif via == "openalex":
            return dict(read_openalex(data))
        elif via == "bibtex":
            return dict(read_bibtex(data["data"] if isinstance(data, dict) else data))
        elif via == "pdf":
            return dict(read_pdf(data, **kwargs))
        elif via == "ris":
            return dict(read_ris(data["data"] if isinstance(data, dict) else data))
        elif via == "ror":
            return dict(read_ror(data, **kwargs))
        elif via == "orcid":
            return dict(read_orcid(data, **kwargs))
        elif via == "orcid_xml":
            return dict(read_orcid_xml(data, **kwargs))
        else:
            raise ValueError("No input format found")

    def write(self, to: str = "commonmeta", **kwargs) -> str | None:
        """convert metadata into different formats"""
        # write_errors describes this call only. Writers gate on it
        # (write_csl_item, write_citation_item) and write() is re-entrant -
        # write(to="citation") calls write(to="csl") internally - so without a
        # reset the first failing write would silently turn every later write
        # on this record into an error string.
        self.write_errors = None
        # JSON-based output formats
        if to in [
            "commonmeta",
            "crossref",
            "datacite",
            "inveniordm",
            "openalex",
            "schema_org",
            "csl",
            "ror",
            "orcid",
        ]:
            writer_map = {
                "commonmeta": write_commonmeta,
                "crossref": write_crossref,
                "datacite": write_datacite,
                "inveniordm": write_inveniordm,
                "openalex": write_openalex,
                "schema_org": write_schema_org,
                "csl": write_csl,
                "ror": write_ror,
                "orcid": write_orcid,
            }
            output = writer_map[to](self, **kwargs)
            # "crossref", "openalex", "ror" and "orcid" have no bundled JSON schema to
            # validate against. "commonmeta" is skipped because __init__ already
            # validated this record against the commonmeta schema and recorded
            # the outcome in self.errors (which feeds is_valid); the writer is
            # deterministic, so re-validating its output would repeat that exact
            # check on every record written. The remaining formats are validated
            # here because their writers can introduce errors the commonmeta
            # record itself doesn't have.
            if to not in ("crossref", "commonmeta", "openalex", "ror", "orcid"):
                self.write_errors = json_schema_errors(output, schema=to)
                self._set_validity()
            if output is None:
                return "{}"
            return json.dumps(output)
        # Text-based output formats
        elif to == "bibtex":
            return write_bibtex(self)
        elif to == "citation":
            self.style = kwargs.get("style", "apa")
            self.locale = kwargs.get("locale", "en-US")
            return write_citation(self)
        elif to == "ris":
            return write_ris(self)
        # XML-based output formats
        elif to == "crossref_xml":
            self.depositor = kwargs.get("depositor", None)
            self.email = kwargs.get("email", None)
            self.registrant = kwargs.get("registrant", None)
            output = write_crossref_xml(self)

            # Validate the intermediate dict against JSON schema before converting to XML.
            # self.write_errors = json_schema_errors(output, schema=to)
            # if self.write_errors is not None:
            #     raise CrossrefError(self.write_errors)

            head = {
                "depositor": self.depositor,
                "email": self.email,
                "registrant": self.registrant,
            }
            xml = tostring(output, head=head)
            self.write_errors = xml_schema_errors(xml, schema=to)
            if self.write_errors is not None:
                raise CrossrefError(self.write_errors)
            return xml
        else:
            raise ValueError(f"Unsupported output format: {to}")

    def push(self, to: str = "commonmeta", **kwargs) -> str | dict:
        """push metadata to external APIs"""

        if to == "crossref_xml":
            response = push_crossref_xml(
                self,
                login_id=self.login_id,
                login_passwd=self.login_passwd,
                test_mode=self.test_mode,
                host=self.host,
                token=self.token,
                legacy_conn=self.legacy_conn,
            )
            return response
        elif to == "datacite":
            raise ValueError("Datacite not yet supported")
        elif to == "inveniordm":
            kwargs = {"legacy_conn": self.legacy_conn}
            response = push_inveniordm(self, host=self.host, token=self.token, **kwargs)
            return response
        else:
            raise ValueError("No valid output format found")


class MetadataList:
    """MetadataList"""

    def __init__(
        self, dct: str | bytes | dict[str, Any] | None = None, **kwargs
    ) -> None:
        if dct is None or not isinstance(dct, (str, bytes, dict)):
            raise ValueError("No input found")
        summaries = None
        if kwargs.get("via") == "orcid_xml":
            # An ORCID summaries archive (the ORCID Public Data File): a tar.gz
            # of record XML, read by commonmeta-rs straight from the file.
            if not isinstance(dct, (str, bytes)) or not path.isfile(dct):
                raise ValueError(
                    "via='orcid_xml' reads an ORCID summaries .tar.gz, given as a path"
                )
            self.via = "orcid_xml"
            summaries = dct
            meta = {}
        elif isinstance(dct, dict):
            meta = dct
        elif isinstance(dct, list):
            meta = {"items": dct}
        elif isinstance(dct, (str, bytes)):
            if path.exists(dct):
                with open(dct, encoding="utf-8") as file:
                    dct = file.read()
            self.via = kwargs.get("via", None) or find_from_format(string=dct)
            meta = self.get_metadata_list(dct)
        self.id = meta.get("id", None)
        self.type = meta.get("type", None)
        self.title = meta.get("title", None)
        self.description = meta.get("description", None)

        # options needed for Crossref DOI registration
        self.depositor = kwargs.get("depositor", None)
        self.email = kwargs.get("email", None)
        self.registrant = kwargs.get("registrant", None)
        self.login_id = kwargs.get("login_id", None)
        self.login_passwd = kwargs.get("login_passwd", None)
        self.test_mode = kwargs.get("test_mode", False)

        # options needed for InvenioRDM registration
        self.host = kwargs.get("host", None)
        self.token = kwargs.get("token", None)
        self.legacy_conn = kwargs.get("legacy_conn", None)

        if summaries is not None:
            self.items = self._read_orcid_summaries(summaries, **kwargs)
        else:
            self.items = self.read_metadata_list(
                wrap(meta.get("items", None)), **kwargs
            )
        self.errors = [i.errors for i in self.items if i.errors is not None]
        self.write_errors = [
            i.write_errors for i in self.items if i.write_errors is not None
        ]
        self.is_valid = all([i.is_valid for i in self.items])

        # other options
        self.file = kwargs.get("file", None)
        # The engine the list was read with is the one it is written with,
        # unless write() is given another.
        self.engine = kwargs.get("engine", None) or "python"

    def get_metadata_list(self, string) -> dict:
        if string is None or not isinstance(string, (str, bytes)):
            raise ValueError("No input found")
        if self.via in [
            "inveniordm",
        ]:
            return {"items": json.loads(string)}
        if self.via in [
            "commonmeta",
            "crossref",
            "csl",
            "datacite",
            "openalex",
            "schema_org",
        ]:
            data = json.loads(string)
            # A DataCite API list response, {"data": [...]}: each record as
            # the DataCite reader reads one, its attributes with the client id.
            if (
                self.via == "datacite"
                and isinstance(data, dict)
                and isinstance(data.get("data"), list)
            ):
                return {
                    "items": [
                        {
                            **(item.get("attributes") or {}),
                            "client": dig(item, "relationships.client.data.id"),
                        }
                        for item in data["data"]
                    ]
                }
            # Accept both a bare JSON array - the commonmeta v1.0 list form that
            # write() now emits, matching the schema and commonmeta-rs - and a
            # legacy {"items": [...]} envelope.
            return data if isinstance(data, dict) else {"items": data}
        else:
            raise ValueError("No input format found")

    def read_metadata_list(self, items, **kwargs) -> list[Metadata]:
        """read_metadata_list"""
        kwargs["via"] = kwargs.get("via", None) or self.via
        # Bulk conversion doesn't schema-validate each record, matching
        # commonmeta-rs (`src/cmd/list.rs` has no validation step); validating a
        # corpus is what `commonmeta validate` is for. Reader errors still
        # surface via item.errors. Pass validate=True to opt back in.
        kwargs.setdefault("validate", False)
        engine = kwargs.pop("engine", None) or "python"
        if engine not in _ENGINES:
            raise ValueError(f"engine must be one of {_ENGINES}, not {engine!r}")
        if engine == "rust":
            return self._read_metadata_list_rust(items, **kwargs)
        return [Metadata(i, **kwargs) for i in items]

    def _read_metadata_list_rust(self, items, **kwargs) -> list[Metadata]:
        """Read each item with the commonmeta-rs reader for its format.

        Several times faster than the Python readers on large lists, but the
        records are what commonmeta-rs reads, which can differ in detail from
        the Python readers. A record the backend can't read comes back
        invalid, with the backend's error in its `errors`.
        """
        via = kwargs.pop("via")
        if via not in _RUST_LIST_READERS:
            raise ValueError(
                f"engine='rust' reads {sorted(_RUST_LIST_READERS)} lists, not {via!r}"
            )
        rust_via, envelope = _RUST_LIST_READERS[via]

        def read(backend) -> list:
            if hasattr(backend, "read_list"):
                # The whole list in one call, parsed once on the Rust side.
                return backend.read_list(rust_via, json.dumps(items))
            # Backends before read_list: one call per record, each in the
            # envelope the single-record reader expects.
            pairs = []
            for item in items:
                try:
                    pairs.append(
                        (backend.read(rust_via, json.dumps(envelope(item))), None)
                    )
                except ValueError as error:
                    pairs.append((None, str(error)))
            return pairs

        return self._read_with_backend(read, **kwargs)

    def _read_orcid_summaries(self, summaries, **kwargs) -> list[Metadata]:
        """Read the person records of an ORCID summaries .tar.gz with
        commonmeta-rs, up to `limit` of them."""
        kwargs.pop("via", None)
        limit = kwargs.pop("limit", None)
        engine = kwargs.pop("engine", None) or "python"
        if engine != "rust":
            raise ValueError(
                "an ORCID summaries archive is read with engine='rust', "
                f"not {engine!r}"
            )
        kwargs.setdefault("validate", False)

        def read(backend) -> list:
            if not hasattr(backend, "read_orcid_summaries"):
                raise ImportError(
                    "reading an ORCID summaries archive needs a commonmeta-rs "
                    "backend with read_orcid_summaries"
                )
            return backend.read_orcid_summaries(str(summaries), limit=limit)

        return self._read_with_backend(read, **kwargs)

    def _read_with_backend(self, read, **kwargs) -> list[Metadata]:
        """Call `read(backend)` for `(record, error)` pairs with commonmeta-rs
        making no network requests, and wrap each as a Metadata."""
        backend = require_backend()
        # The Python readers never look anything up to enrich a list item; with
        # network requests off, neither does commonmeta-rs (it would otherwise
        # resolve a serial's ISSN through OpenAlex and Crossref). Backends from
        # before set_no_network (<= 0.13.6) still make those lookups.
        can_switch = hasattr(backend, "set_no_network")
        previous = backend.is_no_network() if can_switch else None
        if can_switch:
            backend.set_no_network(True)
        try:
            pairs = read(backend)
        finally:
            if can_switch:
                backend.set_no_network(previous)
        return [
            Metadata(
                (
                    data
                    if error is None
                    else {"state": "bad_request", "errors": [error]}
                ),
                via="commonmeta",
                **kwargs,
            )
            for data, error in pairs
        ]

    def write(self, to: str = "commonmeta", **kwargs) -> str | bytes | None:
        """convert metadata list into different formats

        engine="rust" renders the list with commonmeta-rs (the engine the list
        was read with, unless given). parquet, zip and tgz are always written
        by commonmeta-rs.
        """
        given = kwargs.pop("engine", None)
        engine = given or self.engine
        if engine not in _ENGINES:
            raise ValueError(f"engine must be one of {_ENGINES}, not {engine!r}")
        # The engine the list was read with only writes it where the backend
        # can (write_list came after read_list); asked for, it must.
        if (
            engine == "rust"
            and to in _RUST_LIST_WRITERS
            and (given or hasattr(require_backend(), "write_list"))
        ):
            return self._write_rust(to, **kwargs)
        if to == "bibtex":
            output = write_bibtex_list(self)
            if self.file and output is not None:
                return write_output(self.file, output, [".bib"])
            else:
                return output
        elif to == "citation":
            output = write_citation_list(self, **kwargs)
            if self.file and output is not None:
                return write_output(self.file, output, [".html"])
            else:
                return output
        elif to == "commonmeta":
            records = write_commonmeta_list(self)
            if self.file:
                # .jsonl (optionally compressed) gets one record per line,
                # .json the single JSON array the schema defines.
                _, extension, _ = get_extension(self.file)
                if extension == ".jsonl":
                    output = json.dumps_lines(records or [])
                else:
                    output = json.dumps(records)
                return write_output(self.file, output, [".json", ".jsonl"])
            return json.dumps(records)
        elif to == "crossref":
            output = json.dumps(write_crossref_list(self))
            if self.file:
                return write_output(self.file, output, [".json"])
            else:
                return output
        elif to == "crossref_xml":
            try:
                output = write_crossref_xml_list(self)
                head = {
                    "depositor": self.depositor,
                    "email": self.email,
                    "registrant": self.registrant,
                }
                xml = tostring(output, head=head)
                if self.file and xml and len(xml) > 0:
                    return write_output(self.file, xml, [".xml"])
                else:
                    return xml
            except (ValueError, CrossrefError) as e:
                self.write_errors = str(e)
                self.is_valid = False
                return None
        elif to == "csl":
            output = json.dumps(write_csl_list(self))
            if self.file:
                return write_output(self.file, output, [".json"])
            else:
                return output
        elif to == "datacite":
            output = json.dumps(write_datacite_list(self))
            if self.file:
                return write_output(self.file, output, [".json"])
            else:
                return output
        elif to == "inveniordm":
            output = json.dumps(write_inveniordm_list(self))
            if self.file:
                return write_output(self.file, output, [".json"])
            else:
                return output
        elif to in ("parquet", "zip", "tgz"):
            # Corpus-scale output, provided by the optional Rust backend: pure
            # Python would mean pyarrow, a zstd binding and an archive writer to
            # reimplement what commonmeta-rs already does. Both sides now encode
            # commonmeta v1.0, so the records go across as-is - the old
            # v1.0->v0.18 conversion this boundary used is gone.
            backend = require_backend()
            records = [write_commonmeta(item) for item in self.items]
            if to == "parquet":
                output = backend.write_parquet(records)
                if self.file:
                    return write_output(self.file, output, [".parquet"])
                return output
            # zip/tgz are batched: write_archive returns (filename, bytes) pairs
            # so a corpus too large for one file splits across several.
            base_name = kwargs.get("base_name", None) or "commonmeta"
            batch_size = kwargs.get("batch_size", None) or 100_000
            entries = backend.write_archive(records, to, base_name, batch_size)
            if self.file:
                for name, data in entries:
                    write_output(name, data, [f".{to}"])
                return self.file
            return entries
        elif to == "ris":
            output = write_ris_list(self)
            if self.file and output is not None:
                return write_output(self.file, output, [".ris"])
            else:
                return output
        elif to == "openalex":
            output = json.dumps(write_openalex_list(self))
            if self.file:
                return write_output(self.file, output, [".json"])
            else:
                return output
        elif to == "schema_org":
            output = json.dumps(write_schema_org_list(self))
            if self.file:
                return write_output(self.file, output, [".json"])
            else:
                return output
        else:
            raise ValueError("No valid output format found")

    def _write_rust(self, to: str, **kwargs) -> str | None:
        """Render the list in `to` format with commonmeta-rs.

        The records are what the Python commonmeta writer gives for each item,
        so they are written from the same data either way; the formatting is
        commonmeta-rs', which can differ in detail from the Python writers'.
        """
        backend = require_backend()
        if not hasattr(backend, "write_list"):
            raise ImportError(
                "MetadataList.write(engine='rust') needs a commonmeta-rs "
                "backend with write_list"
            )
        rust_to, extensions = _RUST_LIST_WRITERS[to]
        # An item without an id is one that couldn't be read: nothing to write.
        records = [write_commonmeta(item) for item in self.items if item.id]
        options: dict[str, Any] = {}
        if to == "citation":
            options["style"] = kwargs.get("style", None) or "apa"
            options["locale"] = kwargs.get("locale", None) or "en-US"
        elif to == "crossref_xml":
            options["depositor"] = self.depositor
            options["email"] = self.email
            options["registrant"] = self.registrant
        try:
            output = backend.write_list(rust_to, records, **options).decode("utf-8")
        except ValueError as error:
            # commonmeta-rs refuses a list with a record the format's schema
            # doesn't allow (a DataCite record without creators, a deposit
            # Crossref would refuse): a write error, as the Python crossref_xml
            # writer reports one, not an exception.
            self.write_errors = str(error)
            self.is_valid = False
            return None
        if to == "commonmeta":
            # commonmeta-rs indents its JSON; written compact, as the Python
            # writer does, or one record per line for .jsonl.
            records = json.loads(output)
            output = json.dumps(records)
            if self.file and get_extension(self.file)[1] == ".jsonl":
                output = json.dumps_lines(records)
        if self.file:
            return write_output(self.file, output, extensions)
        return output

    def push(self, to: str = "commonmeta", **kwargs) -> str | dict | None:
        """push metadata list to external APIs"""

        if to == "crossref_xml":
            response = push_crossref_xml_list(
                self,
                login_id=self.login_id,
                login_passwd=self.login_passwd,
                test_mode=self.test_mode,
                host=self.host,
                token=self.token,
                legacy_conn=self.legacy_conn,
            )
            return response
        elif to == "datacite":
            raise ValueError("Datacite not yet supported for metadata lists")
        elif to == "inveniordm":
            kwargs = {"legacy_conn": self.legacy_conn}
            response = push_inveniordm_list(
                self, host=self.host, token=self.token, **kwargs
            )
            return response
        else:
            raise ValueError("No valid output format found")
