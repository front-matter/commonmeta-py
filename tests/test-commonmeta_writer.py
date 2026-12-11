# pylint: disable=invalid-name
"""Commonmeta writer tests"""

import gzip
import json
from os import path

import pytest

from commonmeta import Metadata, MetadataList


@pytest.mark.vcr
def test_journal_article():
    "journal article"
    subject = Metadata("10.7554/elife.01567")
    assert subject.id == "https://doi.org/10.7554/elife.01567"
    assert subject.type == "JournalArticle"

    commonmeta = subject.write()
    assert commonmeta is not None
    commonmeta = json.loads(commonmeta)
    assert commonmeta["id"] == "https://doi.org/10.7554/elife.01567"
    assert commonmeta["url"] == "https://elifesciences.org/articles/01567"
    assert commonmeta["type"] == "JournalArticle"
    assert (
        commonmeta["title"]
        == "Automated quantitative histology reveals vascular morphodynamics during Arabidopsis hypocotyl secondary growth"
    )
    assert len(commonmeta["references"]) == 27
    assert commonmeta["references"][0] == {
        "key": "bib1",
        "id": "https://doi.org/10.1038/nature02100",
        "reference": "APL regulates vascular tissue identity in Arabidopsis",
        "asserted_by": "Publisher",
    }
    assert commonmeta["license"] == {
        "id": "CC-BY-3.0",
        "title": "Creative Commons Attribution 3.0 Unported",
        "url": "https://creativecommons.org/licenses/by/3.0/legalcode",
    }
    assert commonmeta["provider"] == "Crossref"


@pytest.mark.vcr
def test_journal_article_crossref_xml():
    "journal article crossref_xml"
    subject = Metadata("10.7554/elife.01567", via="crossref_xml")
    assert subject.id == "https://doi.org/10.7554/elife.01567"

    commonmeta = subject.write()
    assert commonmeta is not None
    commonmeta = json.loads(commonmeta)
    assert commonmeta["id"] == "https://doi.org/10.7554/elife.01567"
    assert commonmeta["url"] == "https://elifesciences.org/articles/01567"
    assert commonmeta["type"] == "JournalArticle"
    assert (
        commonmeta["title"]
        == "Automated quantitative histology reveals vascular morphodynamics during Arabidopsis hypocotyl secondary growth"
    )
    assert len(commonmeta["references"]) == 27
    assert commonmeta["references"][0] == {
        "key": "bib1",
        "id": "https://doi.org/10.1038/nature02100",
        "reference": "APL regulates vascular tissue identity in Arabidopsis",
    }
    assert commonmeta["license"] == {
        "id": "CC-BY-3.0",
        "title": "Creative Commons Attribution 3.0 Unported",
        "url": "https://creativecommons.org/licenses/by/3.0/legalcode",
    }
    assert commonmeta["provider"] == "Crossref"


def test_datacite_schema_45():
    """datacite schema 4.5"""
    string = path.join(path.dirname(__file__), "fixtures", "datacite-dataset_v4.5.json")
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.82433/b09z-4k37"

    commonmeta = subject.write()
    assert commonmeta is not None
    commonmeta = json.loads(commonmeta)
    assert commonmeta["id"] == "https://doi.org/10.82433/b09z-4k37"
    assert commonmeta["url"] == "https://example.com/"
    assert commonmeta["type"] == "Dataset"
    assert commonmeta["title"] == "Example Title"
    assert commonmeta["additional_titles"] == [
        {"title": "Example Subtitle", "type": "Subtitle", "language": "en"},
        {
            "title": "Example TranslatedTitle",
            "type": "TranslatedTitle",
            "language": "fr",
        },
        {
            "title": "Example AlternativeTitle",
            "type": "AlternativeTitle",
            "language": "en",
        },
    ]
    assert commonmeta["description"] == "Example Abstract"
    assert commonmeta["additional_descriptions"] == [
        {"description": "Example Methods", "type": "Methods", "language": "en"},
        {"description": "Example SeriesInformation", "type": "Other", "language": "en"},
        {"description": "Example TableOfContents", "type": "Other", "language": "en"},
        {
            "description": "Example TechnicalInfo",
            "type": "TechnicalInfo",
            "language": "en",
        },
        {"description": "Example Other", "type": "Other", "language": "en"},
    ]
    assert commonmeta["license"] == {
        "id": "CC-PDDC",
        "title": "Creative Commons Public Domain Dedication and Certification",
        "url": "https://creativecommons.org/licenses/publicdomain/",
    }
    assert commonmeta["provider"] == "DataCite"


@pytest.mark.vcr
def test_write_commonmeta_list():
    """write_commonmeta_list"""
    string = path.join(path.dirname(__file__), "fixtures", "crossref-list.json")
    subject_list = MetadataList(string)
    assert len(subject_list.items) == 20

    commonmeta_list = subject_list.write()
    assert commonmeta_list is not None
    commonmeta_list = json.loads(commonmeta_list)
    # commonmeta list output is a bare JSON array (schema top-level is an array)
    assert isinstance(commonmeta_list, list)
    assert len(commonmeta_list) == 20
    commonmeta = commonmeta_list[0]
    assert (
        commonmeta["id"]
        == "https://doi.org/10.1306/703c7c64-1707-11d7-8645000102c1865d"
    )
    assert commonmeta["type"] == "JournalArticle"
    assert (
        commonmeta["title"]
        == "Hydrocarbon Potential of Columbia Plateau--an Overview: ABSTRACT"
    )


_LIST = [
    {
        "id": "https://doi.org/10.5555/jsonl-1",
        "type": "JournalArticle",
        "titles": [{"title": "First"}],
    },
    {
        "id": "https://doi.org/10.5555/jsonl-2",
        "type": "JournalArticle",
        "titles": [{"title": "Zweiter Artikel über Käse"}],
    },
]


@pytest.mark.parametrize(
    "filename, opener",
    [("out.jsonl", open), ("out.jsonl.gz", gzip.open)],
)
def test_write_commonmeta_list_jsonl_has_one_record_per_line(
    tmp_path, filename, opener
):
    """A .jsonl file gets JSON Lines, not a single JSON array."""
    file = str(tmp_path / filename)
    subject_list = MetadataList(json.dumps(_LIST), via="commonmeta", file=file)
    subject_list.write(to="commonmeta")

    with opener(file, "rt", encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    assert len(lines) == 2
    records = [json.loads(line) for line in lines]
    assert [r["id"] for r in records] == [r["id"] for r in _LIST]


def test_write_commonmeta_list_json_file_is_an_array(tmp_path):
    file = str(tmp_path / "out.json")
    subject_list = MetadataList(json.dumps(_LIST), via="commonmeta", file=file)
    subject_list.write(to="commonmeta")

    with open(file, encoding="utf-8") as handle:
        data = json.load(handle)
    assert isinstance(data, list)
    assert [r["id"] for r in data] == [r["id"] for r in _LIST]


def test_write_commonmeta_list_returns_str():
    subject_list = MetadataList(json.dumps(_LIST), via="commonmeta")
    output = subject_list.write(to="commonmeta")
    assert isinstance(output, str)
    assert len(json.loads(output)) == 2
