# pylint: disable=invalid-name
"""InvenioRDM writer tests"""

import json
import re
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from conftest import image_response, offline_url_fetcher, sample_metadata
from requests.exceptions import RequestException

import commonmeta
from commonmeta import Metadata
from commonmeta.base_utils import dig
from commonmeta.io_utils import (
    read_pdf_attachment,
    read_pdf_metadata,
    to_pdf_content,
    to_pdf_html,
    to_pdf_text,
    write_pdf_rendition,
)
from commonmeta.writers.inveniordm_writer import (
    custom_fields_written,
    keep_citations,
    keep_custom_fields,
    record_matches,
    to_inveniordm_reference,
    to_inveniordm_subject,
    upload_pdf,
    upsert_record,
    write_inveniordm,
)

PDF_RESOURCES = Path(commonmeta.__file__).parent / "resources" / "pdf"


@pytest.mark.vcr
def test_publication():
    "publication"
    string = "https://zenodo.org/api/records/5244404"
    subject = Metadata(string)
    assert subject.id == "https://doi.org/10.5281/zenodo.5244404"
    assert subject.type == "JournalArticle"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.5281/zenodo.5244404"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-article"
    assert len(dig(inveniordm, "metadata.creators")) == 21
    assert dig(inveniordm, "metadata.creators.0") == {
        "person_or_org": {
            "family_name": "Holmes",
            "given_name": "Edward C",
            "name": "Holmes, Edward C",
            "type": "personal",
        },
        "affiliations": [
            {
                "name": "School of Life and Environmental Sciences and School of Medical Sciences, The University of Sydney, Sydney, NSW 2006, Australia"
            }
        ],
    }
    assert (
        dig(inveniordm, "metadata.title")
        == "The Origins of SARS-CoV-2: A Critical Review"
    )
    assert dig(inveniordm, "metadata.publisher") == "Zenodo"
    assert dig(inveniordm, "metadata.publication_date") == "2021-08-18"
    assert dig(inveniordm, "metadata.languages.0.id") is None
    assert dig(inveniordm, "metadata.version") == "Authors' final version"
    assert dig(inveniordm, "metadata.description").startswith(
        "The Origins of SARS-CoV-2: A Critical Review"
    )
    assert dig(inveniordm, "metadata.rights") == [{"id": "cc-by-nc-nd-4.0"}]
    assert dig(inveniordm, "metadata.identifiers") == [
        {"identifier": "https://zenodo.org/records/5244404", "scheme": "url"}
    ]
    assert dig(inveniordm, "metadata.related_identifiers") == [
        {
            "identifier": "10.5281/zenodo.5075887",
            "relation_type": {"id": "isversionof"},
            "scheme": "doi",
        }
    ]
    assert dig(inveniordm, "metadata.funding") is None
    assert dig(inveniordm, "custom_fields.rs:content_html") is None
    assert dig(inveniordm, "custom_fields.rs:image") is None
    assert not dig(inveniordm, "files.enabled")


@pytest.mark.vcr
def test_journal_article():
    "journal article"
    subject = Metadata("10.7554/elife.01567")
    assert subject.id == "https://doi.org/10.7554/elife.01567"
    assert subject.type == "JournalArticle"

    inveniordm = subject.write(to="inveniordm")
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-article"
    assert dig(inveniordm, "pids.doi.identifier") == "10.7554/elife.01567"
    assert len(dig(inveniordm, "metadata.creators")) == 5
    assert dig(inveniordm, "metadata.creators.0") == {
        "person_or_org": {
            "family_name": "Sankar",
            "given_name": "Martial",
            "name": "Sankar, Martial",
            "type": "personal",
        },
        "affiliations": [
            {
                "name": "Department of Plant Molecular Biology, University of Lausanne, "
                "Lausanne, Switzerland",
            },
        ],
    }

    assert (
        dig(inveniordm, "metadata.title")
        == "Automated quantitative histology reveals vascular morphodynamics during Arabidopsis hypocotyl secondary growth"
    )
    assert dig(inveniordm, "metadata.publisher") == "eLife Sciences Publications, Ltd"
    assert dig(inveniordm, "metadata.publication_date") == "2014-02-11"
    assert dig(inveniordm, "metadata.languages.0.id") == "eng"
    assert dig(inveniordm, "metadata.version") is None
    assert dig(inveniordm, "metadata.description").startswith(
        "Among various advantages, their small size makes model organisms preferred subjects of investigation."
    )
    assert dig(inveniordm, "metadata.rights") == [{"id": "cc-by-3.0"}]
    assert dig(inveniordm, "metadata.identifiers") == [
        {"identifier": "https://elifesciences.org/articles/01567", "scheme": "url"}
    ]
    related_identifiers = dig(inveniordm, "metadata.related_identifiers")
    assert len(related_identifiers) == 1
    assert related_identifiers[0] == {
        "identifier": "10.5061/dryad.b835k",
        "relation_type": {
            "id": "issupplementedby",
        },
        "scheme": "doi",
    }
    references = dig(inveniordm, "metadata.references")
    assert len(references) == 27
    assert references[0] == {
        "identifier": "10.1038/nature02100",
        "reference": "APL regulates vascular tissue identity in Arabidopsis",
        "scheme": "doi",
    }
    assert dig(inveniordm, "metadata.funding") == [
        {"funder": {"name": "SystemsX"}},
        {"funder": {"name": "EMBO longterm post-doctoral fellowships"}},
        {"funder": {"name": "Marie Heim-Voegtlin"}},
        {
            "funder": {
                "id": "019whta54",
                "name": "University of Lausanne",
            },
        },
        {
            "funder": {
                "id": "04wfr2810",
                "name": "EMBO",
            },
        },
        {
            "funder": {
                "id": "00yjd3n13",
                "name": "Swiss National Science Foundation",
            },
        },
    ]
    assert dig(inveniordm, "custom_fields.rs:content_html") is None
    assert dig(inveniordm, "custom_fields.rs:image") is None
    assert not dig(inveniordm, "files.enabled")


@pytest.mark.vcr
def test_rogue_scholar(render_pdf):
    "Rogue Scholar"
    string = "https://rogue-scholar.org/api/records/1xr7q-9fp18"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.53731/dv8z6-a6s33"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.53731/dv8z6-a6s33"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert len(dig(inveniordm, "metadata.creators")) == 1
    assert dig(inveniordm, "metadata.creators.0") == {
        "affiliations": [
            {
                "name": "Front Matter",
            },
        ],
        "person_or_org": {
            "family_name": "Fenner",
            "given_name": "Martin",
            "name": "Fenner, Martin",
            "type": "personal",
            "identifiers": [{"identifier": "0000-0003-1419-2405", "scheme": "orcid"}],
        },
    }
    assert dig(inveniordm, "metadata.title") == "Rogue Scholar learns about communities"
    assert dig(inveniordm, "metadata.publisher") == "Front Matter"
    assert dig(inveniordm, "metadata.publication_date") == "2024-10-07"

    assert dig(inveniordm, "metadata.dates") == [
        {"date": "2024-10-07T13:41:37", "type": {"id": "issued"}},
        {"date": "2025-01-23T17:42:32", "type": {"id": "updated"}},
    ]
    assert dig(inveniordm, "metadata.languages.0.id") == "eng"
    assert dig(inveniordm, "metadata.version") == "v1"
    assert dig(inveniordm, "metadata.description").startswith(
        "The Rogue Scholar infrastructure started migrating to InvenioRDM infrastructure a few weeks ago."
    )
    assert dig(inveniordm, "metadata.subjects") == [
        {
            "id": "https://openalex.org/subfields/1710",
            "subject": "Information Systems",
            "scheme": "Subfields",
        },
        {
            "id": "https://openalex.org/fields/17",
            "subject": "Computer Science",
            "scheme": "Fields",
        },
        {
            "id": "http://www.oecd.org/science/inno/38235147.pdf?1.2",
            "scheme": "FOS",
            "subject": "Computer and information sciences",
        },
        {"subject": "Rogue Scholar"},
    ]
    assert dig(inveniordm, "metadata.rights") == [{"id": "cc-by-4.0"}]
    assert dig(inveniordm, "metadata.identifiers") == [
        {"identifier": "c5c2e4e7-ac05-413b-b377-f989a72a5356", "scheme": "uuid"},
        {"identifier": "https://doi.org/10.53731/dv8z6-a6s33", "scheme": "guid"},
        {"identifier": "1xr7q-9fp18", "scheme": "other"},
        {
            "identifier": "https://blog.front-matter.de/posts/rogue-scholar-learns-about-communities/",
            "scheme": "url",
        },
    ]
    # the record's concept (parent) DOI, surfaced as an IsVersionOf relation
    assert dig(inveniordm, "metadata.related_identifiers") == [
        {
            "identifier": "10.53731/2ych7-jqc35",
            "scheme": "doi",
            "relation_type": {"id": "isversionof"},
        }
    ]
    assert dig(inveniordm, "metadata.funding") is None
    assert dig(inveniordm, "custom_fields.journal:journal.title") == "Front Matter"
    assert dig(inveniordm, "custom_fields.journal:journal.issn") == "2749-9952"
    # assert dig(inveniordm, "custom_fields.rs:content_html").startswith("a")
    # assert dig(inveniordm, "custom_fields.rs:image") == 2
    assert not dig(inveniordm, "files.enabled")
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_organizational_author(render_pdf):
    "Rogue Scholar organizational author"
    string = "https://rogue-scholar.org/api/records/fz2vh-31684"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/wg8rv-awm24"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/wg8rv-awm24"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert len(dig(inveniordm, "metadata.creators")) == 1
    assert dig(inveniordm, "metadata.creators.0") == {
        "person_or_org": {
            "family_name": "Habgood-Coote",
            "given_name": "Joshua",
            "name": "Habgood-Coote, Joshua",
            "type": "personal",
        },
    }
    assert (
        dig(inveniordm, "metadata.title")
        == "Neil Levy, Philosophy, Bullshit, and Peer Review"
    )
    assert dig(inveniordm, "metadata.publisher") == "Front Matter"
    assert dig(inveniordm, "metadata.publication_date") == "2025-02-11"
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_blog_post(render_pdf):
    "JSON Feed"
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/dn2mm-m9q51"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/dn2mm-m9q51"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert len(dig(inveniordm, "metadata.creators")) == 1
    assert dig(inveniordm, "metadata.creators.0") == {
        "person_or_org": {
            "family_name": "Dingemanse",
            "given_name": "Mark",
            "name": "Dingemanse, Mark",
            "type": "personal",
        },
    }
    assert dig(inveniordm, "metadata.title") == "Linguistic roots of connectionism"
    assert dig(inveniordm, "metadata.publication_date") == "2021-07-22"
    assert dig(inveniordm, "metadata.dates") == [
        {"date": "2021-07-22T08:39:07", "type": {"id": "issued"}},
        {"date": "2024-02-04T21:05:36", "type": {"id": "updated"}},
    ]
    assert dig(inveniordm, "metadata.languages.0.id") == "eng"
    assert dig(inveniordm, "metadata.identifiers") == [
        {"identifier": "525a7d13-fe07-4cab-ac54-75d7b7005647", "scheme": "uuid"},
        {"identifier": "https://ideophone.org/?p=5639", "scheme": "guid"},
        {"identifier": "7tatc-wh557", "scheme": "other"},
        {
            "identifier": "https://ideophone.org/linguistic-roots-of-connectionism/",
            "scheme": "url",
        },
    ]
    assert dig(inveniordm, "metadata.version") == "v1"
    assert dig(inveniordm, "metadata.description").startswith(
        "This Lingbuzz preprint by Baroni is a nice read if you"
    )
    assert dig(inveniordm, "metadata.subjects") == [
        {
            "id": "https://openalex.org/subfields/1203",
            "subject": "Language and Linguistics",
            "scheme": "Subfields",
        },
        {
            "id": "https://openalex.org/fields/12",
            "subject": "Arts and Humanities",
            "scheme": "Fields",
        },
        {
            "id": "http://www.oecd.org/science/inno/38235147.pdf?6.2",
            "scheme": "FOS",
            "subject": "Languages and literature",
        },
        {"subject": "Linguistics"},
        {"subject": "Threads"},
    ]
    assert dig(inveniordm, "metadata.rights") == [{"id": "cc-by-4.0"}]
    references = dig(inveniordm, "metadata.references")
    assert len(references) == 6
    assert references[0] == {
        "reference": "Baroni, M. (2021, June). On the proper role of linguistically-oriented deep net analysis in linguistic theorizing. LingBuzz. Retrieved from",
        "identifier": "https://ling.auf.net/lingbuzz/006031",
        "scheme": "url",
    }
    assert dig(inveniordm, "custom_fields.journal:journal.title") == "The Ideophone"
    assert dig(inveniordm, "custom_fields.journal:journal.issn") is None
    assert dig(inveniordm, "custom_fields.rs:content_html").startswith(
        '<p>This <a rel="noreferrer noopener" href="https://ling.auf.net/lingbuzz/006031"'
    )
    assert (
        dig(inveniordm, "custom_fields.rs:image")
        == "https://ideophone.org/files/E4FEkLuWUAI6IwO-696x1024.png"
    )
    assert not dig(inveniordm, "files.enabled")
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_affiliations(render_pdf):
    "JSON Feed affiliations"
    string = "https://rogue-scholar.org/api/records/v7a82-05b98"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/mg09a-5ma64"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert inveniordm is not None
    assert subject.is_valid
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/mg09a-5ma64"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert len(dig(inveniordm, "metadata.creators")) == 4
    assert dig(inveniordm, "metadata.creators.0") == {
        "person_or_org": {
            "name": "Beucke, Daniel",
            "given_name": "Daniel",
            "family_name": "Beucke",
            "type": "personal",
            "identifiers": [{"identifier": "0000-0003-4905-1936", "scheme": "orcid"}],
        },
        "affiliations": [
            {
                "id": "05745n787",
                "name": "Niedersächsische Staats-und Universitätsbibliothek Göttingen",
            }
        ],
    }
    assert (
        dig(inveniordm, "metadata.title")
        == "Report on the Hands-On Lab 'Scenarios for the Development of Open Access Repositories' at the 112th BiblioCon"
    )
    assert dig(inveniordm, "metadata.publication_date") == "2024-07-14"
    assert dig(inveniordm, "metadata.dates") == [
        {"date": "2024-07-14T22:00:00", "type": {"id": "issued"}},
        {"date": "2024-07-14T22:00:00", "type": {"id": "updated"}},
    ]
    assert dig(inveniordm, "metadata.languages.0.id") == "eng"
    assert dig(inveniordm, "metadata.identifiers") == [
        {"identifier": "6d1feb10-057a-4fc2-acb0-ac95e19741af", "scheme": "uuid"},
        {
            "identifier": "https://infomgnt.org/posts/2024-07-15-hands-on-lab-report/",
            "scheme": "guid",
        },
        {"identifier": "v7a82-05b98", "scheme": "other"},
        {
            "identifier": "https://infomgnt.org/posts/2024-07-15-hands-on-lab-report",
            "scheme": "url",
        },
    ]
    assert dig(inveniordm, "metadata.version") == "v1"
    assert dig(inveniordm, "metadata.description").startswith(
        "In the beginning of June 2024,"
    )
    assert dig(inveniordm, "metadata.subjects") == [
        {
            "id": "https://openalex.org/subfields/3309",
            "scheme": "Subfields",
            "subject": "Library and Information Sciences",
        },
        {
            "id": "https://openalex.org/fields/33",
            "subject": "Social Sciences",
            "scheme": "Fields",
        },
        {
            "subject": "Lab Life",
        },
        {
            "subject": "Research",
        },
    ]
    assert dig(inveniordm, "metadata.rights") == [{"id": "cc-by-4.0"}]
    references = dig(inveniordm, "metadata.references")
    assert len(references) == 4
    assert references[0] == {
        "reference": "Häder, M. (2014). <i>Delphi-Befragungen</i>. Springer Fachmedien Wiesbaden.",
        "identifier": "10.1007/978-3-658-01928-0",
        "scheme": "doi",
    }
    assert (
        dig(inveniordm, "custom_fields.journal:journal.title")
        == "Research Group Information Management @ Humboldt-Universität zu Berlin"
    )
    assert dig(inveniordm, "custom_fields.journal:journal.issn") == "2944-6848"
    assert dig(inveniordm, "custom_fields.rs:content_html").startswith(
        "<p>In the beginning of June 2024"
    )
    assert (
        dig(inveniordm, "custom_fields.rs:image")
        == "https://infomgnt.org/posts/2024-07-15-hands-on-lab-report/112th_bibliocon.jpeg"
    )
    assert not dig(inveniordm, "files.enabled")
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_dates(render_pdf):
    "JSON Feed dates"
    string = "https://rogue-scholar.org/api/records/8vkjg-x6j96"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/k9zxj-pek64"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/k9zxj-pek64"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert dig(inveniordm, "metadata.publication_date") == "2018-08-28"
    assert dig(inveniordm, "metadata.dates") == [
        {"date": "2018-08-28T01:05:10Z", "type": {"id": "issued"}},
        {"date": "2018-10-19T21:13:05Z", "type": {"id": "updated"}},
    ]
    assert dig(inveniordm, "custom_fields.rs:content_html").startswith(
        "<p>I was lucky enough to have Phil Mannion as one of the peer-reviewers"
    )
    assert (
        dig(inveniordm, "custom_fields.rs:image")
        == "https://svpow.wordpress.com/wp-content/uploads/2018/08/figure-a-different-kinds-of-horizontal.jpeg?w=480&h=261"
    )
    # TODO: fix test
    # assert (
    #     dig(inveniordm, "custom_fields.rs:doi")
    #     == "https://svpow.wordpress.com/wp-content/uploads/2018/08/figure-a-different-kinds-of-horizontal.jpeg?w=480&h=261"
    # )
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_funding():
    "JSON Feed funding"
    string = "https://rogue-scholar.org/api/records/y3sy6-27n54"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/hnegw-6rx17"
    assert subject.type == "BlogPost"
    # assert subject.funding_references is not None

    inveniordm = subject.write(to="inveniordm")
    # assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/hnegw-6rx17"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert dig(inveniordm, "metadata.title") == "THOR Final Event programme is out!"
    # assert dig(inveniordm, "metadata.funding") == [
    #     {
    #         "award": {
    #             "identifiers": [
    #                 {
    #                     "identifier": "10.3030/654039",
    #                     "scheme": "doi",
    #                 },
    #             ],
    #             "number": "654039",
    #             "title": {
    #                 "en": "THOR – Technical and Human Infrastructure for Open Research",
    #             },
    #         },
    #         "funder": {
    #             "id": "019w4f821",
    #             "name": "European Union",
    #         },
    #     }
    # ]
    # assert dig(inveniordm, "custom_fields.rs:content_html").startswith(
    #     "<p>Come and join us at the Università degli Studi di Roma"
    # )
    assert dig(inveniordm, "custom_fields.rs:image") is None
    assert dig(inveniordm, "custom_fields.rs:doi") == "https://doi.org/10.59350/thor"


@pytest.mark.vcr
def test_rogue_scholar_more_funding(render_pdf):
    "JSON Feed more funding"
    string = "https://rogue-scholar.org/api/records/qz2sd-6tw29"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/m99dx-x9g53"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/m99dx-x9g53"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert dig(inveniordm, "metadata.title") == "Summer Meeting of the Editorial Board"
    assert dig(inveniordm, "metadata.funding") == [
        {
            "award": {
                "identifiers": [
                    {
                        "identifier": "https://gepris-extern.dfg.de/gepris/projekt/422587133",
                        "scheme": "url",
                    },
                ],
                "number": "422587133",
                "title": {
                    "en": "re3data – Offene und nutzerorientierte Referenz für "
                    "Forschungsdatenrepositorien (re3data COREF)",
                },
            },
            "funder": {
                "id": "018mejw64",
                "name": "Deutsche Forschungsgemeinschaft",
            },
        }
    ]
    assert dig(inveniordm, "custom_fields.rs:content_html").startswith(
        '<img alt="" src="https://coref.project.re3data.org/images/7/b/6/1/b/'
    )
    assert dig(inveniordm, "custom_fields.rs:image") is None
    assert dig(inveniordm, "custom_fields.rs:doi") == "https://doi.org/10.59350/coref"
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_references(render_pdf):
    "JSON Feed references"
    string = "https://rogue-scholar.org/api/records/trhz1-s0336"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.53731/r79v4e1-97aq74v-ag578"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.53731/r79v4e1-97aq74v-ag578"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert (
        dig(inveniordm, "metadata.title")
        == "Differences between ORCID and DataCite Metadata"
    )
    related_identifiers = dig(inveniordm, "metadata.related_identifiers")
    assert len(related_identifiers) == 2
    assert related_identifiers[0] == {
        "identifier": "10.5438/bc11-cqw1",
        "relation_type": {"id": "isidenticalto"},
        "scheme": "doi",
    }
    assert dig(inveniordm, "metadata.funding") == [
        {
            "funder": {"name": "European Commission", "id": "00k4n6c32"},
            "award": {
                "number": "654039",
                "identifiers": [{"scheme": "doi", "identifier": "10.3030/654039"}],
            },
        }
    ]
    assert dig(inveniordm, "custom_fields.rs:content_html").startswith(
        "<p>One of the first tasks for DataCite"
    )
    assert (
        dig(inveniordm, "custom_fields.rs:image")
        == "https://storage.ghost.io/c/c5/33/c533c955-b5f3-4ff1-ae2d-6b52a212e602/content/images/2023/09/cat_and_dog-1.png"
    )
    # TODO: fix test
    # assert (
    #     dig(inveniordm, "custom_fields.rs:doi")
    #     == "https://svpow.wordpress.com/wp-content/uploads/2018/08/figure-a-different-kinds-of-horizontal.jpeg?w=480&h=261"
    # )
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_unstructured_references(render_pdf):
    "JSON Feed unstructured references"
    string = "https://rogue-scholar.org/api/records/345qb-aan84"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/27ewm-zn378"
    assert subject.type == "BlogPost"
    assert len(subject.references) == 7

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/27ewm-zn378"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert (
        dig(inveniordm, "metadata.title")
        == "To what extent is science a strong-link problem?"
    )
    references = dig(inveniordm, "metadata.references")
    assert len(references) == 7
    assert references[0] == {
        "identifier": "10.1128/iai.05661-11",
        "reference": "Fang, F. C., Casadevall, A.&amp; Morrison, R. P. (2011). Retracted Science and the Retraction Index. <i>Infection and Immunity</i>, <i>79</i>(10), 3855–3859.",
        "scheme": "doi",
    }
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_citations(render_pdf):
    "JSON Feed citations"
    string = "https://rogue-scholar.org/api/records/w2nqy-wxa44"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/dcw3y-7em87"
    assert subject.type == "BlogPost"
    # assert len(subject.citations) == 2

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/dcw3y-7em87"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert dig(inveniordm, "metadata.title") == "Use of CiTO in CiteULike"
    # citations are now represented as IsReferencedBy relations, written to
    # custom_fields.pidbox:citations
    # assert len(citations) == 2
    # assert citations[0] == {
    #     "identifier": "10.1007/s11192-013-1108-3",
    #     "reference": "Parinov, S., &amp; Kogalovsky, M. (2013). Semantic linkages in research "
    #     "information systems as a new data source for scientometric studies. "
    #     "<i>Scientometrics</i>, <i>98</i>(2), 927–943.",
    #     "scheme": "doi",
    # }
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_relations(render_pdf):
    "JSON Feed relations"
    string = "https://rogue-scholar.org/api/records/4jymf-n5m83"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.54900/zg929-e9595"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.54900/zg929-e9595"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert dig(inveniordm, "metadata.title") == "Large Language Publishing"
    related_identifiers = dig(inveniordm, "metadata.related_identifiers")
    assert len(related_identifiers) == 2
    assert related_identifiers[0] == {
        "identifier": "10.18357/kula.291",
        "relation_type": {"id": "ispreviousversionof"},
        "scheme": "doi",
    }
    assert dig(inveniordm, "custom_fields.rs:content_html").startswith(
        "<p><em>The New York Times</em> ushered in the New Year with"
    )
    assert (
        dig(inveniordm, "custom_fields.rs:image")
        == "https://upstream.force11.org/content/images/2023/12/pexels-viktor-talashuk-2377295.jpg"
    )
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_rogue_scholar_broken_reference(render_pdf):
    "JSON Feed relations"
    string = "https://rogue-scholar.org/api/records/jehpc-qpc91"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/z78kb-qrz59"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/z78kb-qrz59"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert (
        dig(inveniordm, "metadata.title")
        == "2024 mpox outbreak: common analytics tasks and available R tools"
    )
    references = dig(inveniordm, "metadata.references")
    assert len(references) == 6
    assert references[0] == {
        "identifier": "10.4269/ajtmh.23-0215",
        "reference": "Charniga, K., McCollum, A. M., Hughes, C. M., Monroe, B., Kabamba, J., Lushima, R. S., Likafi, T., Nguete, B., Pukuta, E., Muyamuna, E., Muyembe Tamfum, J.-J., Karhemere, S., Kaba, D., &amp; Nakazawa, Y. (2024). Updating Reproduction Number Estimates for Mpox in the Democratic Republic of Congo Using Surveillance Data. <i>The American Journal of Tropical Medicine and Hygiene</i>, <i>110</i>(3), 561–568.",
        "scheme": "doi",
    }
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_external_doi(render_pdf):
    "external DOI used by Rogue Scholar"
    string = "https://rogue-scholar.org/api/records/9jsrb-jtc73"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.57689/dini-blog.20210712"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.57689/dini-blog.20210712"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert (
        dig(inveniordm, "metadata.title")
        == "Eine Musterdienstvereinbarung fürs FIS – ein Beispiel der TIB"
    )
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_post_with_contributor_roles(render_pdf):
    "post with contributor roles"
    string = "https://rogue-scholar.org/api/records/apt10-14q04"
    subject = Metadata(string, via="inveniordm")
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.59350/510pg-zzf58"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/510pg-zzf58"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert dig(inveniordm, "metadata.creators") == [
        {
            "person_or_org": {
                "name": "Salmon, Ma\xeblle",
                "given_name": "Ma\xeblle",
                "family_name": "Salmon",
                "type": "personal",
                "identifiers": [
                    {"identifier": "0000-0002-2815-0399", "scheme": "orcid"}
                ],
            }
        },
        {
            "person_or_org": {
                "name": "Bellini Saibene, Yanina",
                "given_name": "Yanina",
                "family_name": "Bellini Saibene",
                "type": "personal",
                "identifiers": [
                    {"identifier": "0000-0002-4522-7466", "scheme": "orcid"}
                ],
            }
        },
    ]
    # assert dig(inveniordm, "metadata.contributors") == [
    #     {
    #         "person_or_org": {
    #             "name": "LaZerte, Steffi",
    #             "given_name": "Steffi",
    #             "family_name": "LaZerte",
    #             "type": "personal",
    #             "identifiers": [
    #                 {"identifier": "0000-0002-7690-8360", "scheme": "orcid"}
    #             ],
    #         },
    #         "role": {
    #             "id": "editor",
    #         },
    #     }
    # ]
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_post_with_interviewee_roles(render_pdf):
    "post with interviewee roles"
    string = "https://rogue-scholar.org/api/records/ssrar-vhq35"
    subject = Metadata(string, via="inveniordm")
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.59350/s8m95-ap410"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/s8m95-ap410"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert len(dig(inveniordm, "metadata.creators")) == 9
    assert dig(inveniordm, "metadata.contributors") is None
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_multiple_subfields(render_pdf):
    "post with multiple subfields"
    string = "https://rogue-scholar.org/api/records/nnx9s-74a78"
    subject = Metadata(string, via="inveniordm")
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.59350/1srmw-yb311"
    assert subject.type == "BlogPost"

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/1srmw-yb311"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert dig(inveniordm, "metadata.subjects") == [
        {
            "id": "https://openalex.org/subfields/1307",
            "subject": "Cell Biology",
            "scheme": "Subfields",
        },
        {
            "id": "https://openalex.org/fields/13",
            "subject": "Biochemistry, Genetics and Molecular Biology",
            "scheme": "Fields",
        },
        {
            "id": "http://www.oecd.org/science/inno/38235147.pdf?1.6",
            "subject": "Biological sciences",
            "scheme": "FOS",
        },
        {
            "id": "https://openalex.org/T12287",
            "subject": "Fibroblast Growth Factor Research",
            "scheme": "Topics",
        },
        {
            "id": "https://openalex.org/subfields/1312",
            "subject": "Molecular Biology",
            "scheme": "Subfields",
        },
        {"subject": "Publishing"},
        {"subject": "Science"},
        {"subject": "Cancer"},
        {"subject": "Cell Biology"},
        {"subject": "FGFR3"},
    ]
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr
def test_content_with_external_src(render_pdf):
    "external DOI used by Rogue Scholar"
    string = "https://rogue-scholar.org/api/records/xtmqd-gwg60"
    subject = Metadata(string, via="inveniordm")
    assert subject.id == "https://doi.org/10.59350/vwd81-p8z85"
    assert subject.type == "BlogPost"
    assert re.search(
        'src="https://chem-bla-ics.linkedchemistry.info/assets/images/imageResolutionLoss.png"',
        subject.content,
    )

    inveniordm = subject.write(to="inveniordm")
    assert subject.is_valid
    assert inveniordm is not None
    inveniordm = json.loads(inveniordm)
    assert dig(inveniordm, "pids.doi.identifier") == "10.59350/vwd81-p8z85"
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-blogpost"
    assert dig(inveniordm, "metadata.title") == "Archiving, but not really"
    assert re.search(
        'src="https://chem-bla-ics.linkedchemistry.info/assets/images/imageResolutionLoss.png"',
        dig(inveniordm, "custom_fields.rs:content_html"),
    )
    # the rendition says what record it is, read back out of the pdf itself
    pdf = read_pdf_metadata(render_pdf(subject))
    assert pdf["id"] == subject.id
    assert pdf["title"] == to_pdf_text(subject.title)


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_upsert_record_falls_back_to_guid():
    "upsert_record uses GUID from output identifiers when DOI lookup returns None"
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    assert subject.is_valid

    existing_id = "abc123xyz"
    record = {
        "doi": "10.59350/dn2mm-m9q51",
        "previous_doi": None,
        "community": "ideophone",
        "community_id": "community-uuid",
    }

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi", return_value=None
        ) as mock_doi,
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_guid",
            return_value=existing_id,
        ) as mock_guid,
        patch(
            "commonmeta.writers.inveniordm_writer.get_published_record",
            return_value=None,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record",
            side_effect=lambda r, *a: {**r, "status": "edited"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: {**r, "status": "updated"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        result = upsert_record(subject, "rogue-scholar.org", "token", record)

    # DOI search is called with the correct DOI
    mock_doi.assert_called_once_with(
        "10.59350/dn2mm-m9q51", "rogue-scholar.org", "token"
    )

    # GUID search is called with the normalised GUID URL from output identifiers
    mock_guid.assert_called_once_with(
        "https://ideophone.org/?p=5639", "rogue-scholar.org", "token"
    )

    # The existing record id was found via GUID and used for the update path
    assert result["id"] == existing_id
    assert result["status"] == "published"


# The metadata a record is upserted with, and the record InvenioRDM returns for it:
# vocabulary entries come back expanded, and the record carries server-side fields.
UPSERT_OUTPUT = {
    "access": {"record": "public", "files": "public"},
    "files": {"enabled": False},
    "metadata": {
        "resource_type": {"id": "blogpost"},
        "creators": [{"person_or_org": {"name": "Fenner, Martin", "type": "personal"}}],
        "title": "Test",
        "publication_date": "2024-01-01",
        "languages": [{"id": "eng"}],
    },
    "custom_fields": {"rs:content_html": "<p>Test</p>"},
}
PUBLISHED_RECORD = {
    "id": "fktsh-g4g95",
    "created": "2024-01-01T00:00:00+00:00",
    "updated": "2024-01-02T00:00:00+00:00",
    "revision_id": 4,
    "links": {"self": "https://rogue-scholar.org/api/records/fktsh-g4g95"},
    "access": {
        "record": "public",
        "files": "public",
        "embargo": {"active": False},
        "status": "metadata-only",
    },
    "files": {"enabled": False, "entries": {}, "count": 0},
    "metadata": {
        "resource_type": {"id": "blogpost", "title": {"en": "Blog post"}},
        "creators": [{"person_or_org": {"name": "Fenner, Martin", "type": "personal"}}],
        "title": "Test",
        "publication_date": "2024-01-01",
        "languages": [{"id": "eng", "title": {"en": "English"}}],
    },
    "custom_fields": {"rs:content_html": "<p>Test</p>"},
}


def test_record_matches_an_unchanged_record():
    "a record holding the same metadata matches, despite expanded vocabularies"
    assert record_matches(UPSERT_OUTPUT, PUBLISHED_RECORD) is True


@pytest.mark.parametrize(
    "change",
    [
        {"metadata": {**UPSERT_OUTPUT["metadata"], "title": "Another title"}},
        {"custom_fields": {"rs:content_html": "<p>Edited</p>"}},
        # a field that is newly written
        {"custom_fields": {**UPSERT_OUTPUT["custom_fields"], "rs:image": "img.png"}},
        # a field that is no longer written and has to be cleared
        {"custom_fields": {}},
    ],
)
def test_record_matches_a_changed_record(change):
    "any change to a field the writer owns is detected"
    assert record_matches({**UPSERT_OUTPUT, **change}, PUBLISHED_RECORD) is False


def test_record_matches_ignores_foreign_fields():
    "fields written by another pipeline are left alone"
    published = {
        **PUBLISHED_RECORD,
        "custom_fields": {**PUBLISHED_RECORD["custom_fields"], "feed:updated": "2024"},
    }
    assert record_matches(UPSERT_OUTPUT, published) is True


def test_record_matches_a_longer_list():
    "an appended list entry is a change, not a superset"
    published = {
        **PUBLISHED_RECORD,
        "metadata": {
            **PUBLISHED_RECORD["metadata"],
            "languages": [{"id": "eng"}, {"id": "deu"}],
        },
    }
    assert record_matches(UPSERT_OUTPUT, published) is False


STORED_CITATIONS = [
    {
        "identifier": "10.59350/4q8j1-1ap35",
        "scheme": "doi",
        "reference": "Willighagen, E. (2007). Numbers are copyrighted?.",
    },
    {
        "identifier": "10.59350/hjy5d-b3g07",
        "scheme": "doi",
        "reference": "Fenner, M. (2023). Citations.",
    },
]


def test_keep_citations_restores_a_field_the_push_omits():
    "citations no source describes survive a push that says nothing about them"
    output = {"custom_fields": {"rs:content_html": "<p>Test</p>"}}
    published = {"custom_fields": {"pidbox:citations": STORED_CITATIONS}}

    keep_citations(output, published)

    assert output["custom_fields"]["pidbox:citations"] == STORED_CITATIONS


def test_keep_citations_leaves_a_record_that_has_none_alone():
    "nothing stored, nothing to carry over -- and no empty field written"
    output = {"custom_fields": {"rs:content_html": "<p>Test</p>"}}

    keep_citations(output, {"custom_fields": {}})

    assert "pidbox:citations" not in output["custom_fields"]


def test_keep_citations_keeps_the_stored_reference_text():
    "the writer sends bare identifiers, so the rendered citation is folded back in"
    output = {
        "custom_fields": {
            "pidbox:citations": [
                {"identifier": "10.59350/4q8j1-1ap35", "scheme": "doi"},
            ]
        }
    }
    published = {"custom_fields": {"pidbox:citations": STORED_CITATIONS}}

    keep_citations(output, published)

    assert output["custom_fields"]["pidbox:citations"] == [STORED_CITATIONS[0]]


def test_keep_citations_follows_the_payload_when_it_names_citations():
    "which citations there are is the payload's to say; only the text is reused"
    citation = {"identifier": "10.59350/new-one", "scheme": "doi"}
    output = {"custom_fields": {"pidbox:citations": [citation]}}
    published = {"custom_fields": {"pidbox:citations": STORED_CITATIONS}}

    keep_citations(output, published)

    assert output["custom_fields"]["pidbox:citations"] == [citation]


ARCHIVE_IT_CAPTURES = [
    {
        "url": "https://jabberwocky.weecology.org/2024/05/01/post/",
        "collection": "22103",
        "first": "20231201000000",
        "last": "20250101000000",
    }
]


def test_keep_custom_fields_keeps_fields_other_packages_own():
    "a field this writer does not describe survives a push; an owned one does not"
    output = {"custom_fields": {"rs:content_html": "<p>New</p>"}}
    published = {
        "custom_fields": {
            "rs:content_html": "<p>Old</p>",
            "rs:image": "https://example.org/old.png",
            "ia:captures": ARCHIVE_IT_CAPTURES,
        }
    }

    keep_custom_fields(output, published, custom_fields_written())

    assert output["custom_fields"] == {
        "rs:content_html": "<p>New</p>",
        "ia:captures": ARCHIVE_IT_CAPTURES,
    }


def test_keep_custom_fields_does_not_override_the_payload():
    "a payload that names the field has the last word"
    output = {"custom_fields": {"ia:captures": []}}
    published = {"custom_fields": {"ia:captures": ARCHIVE_IT_CAPTURES}}

    keep_custom_fields(output, published, custom_fields_written())

    assert output["custom_fields"]["ia:captures"] == []


def test_keep_custom_fields_leaves_a_record_with_only_owned_fields_alone():
    "nothing to carry over -- and no empty custom_fields written"
    output = {"metadata": {}}

    keep_custom_fields(
        output, {"custom_fields": {"rs:image": "x.png"}}, custom_fields_written()
    )

    assert "custom_fields" not in output


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_upsert_record_does_not_clear_citations():
    """A push describing no citations leaves the ones the record holds.

    Without this the record loses them on every push, and gets them back on
    invenio-pidbox's next sweep -- two revisions and a citeproc run per push,
    for a field neither side meant to change.
    """
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    output = json.loads(subject.write(to="inveniordm"))
    assert "pidbox:citations" not in output["custom_fields"]

    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}
    published = {
        "id": "fktsh-g4g95",
        "created": "2024-01-01T00:00:00+00:00",
        "updated": "2024-01-02T00:00:00+00:00",
        **{k: v for k, v in output.items() if k != "pids"},
    }
    published["custom_fields"] = {
        **published["custom_fields"],
        "pidbox:citations": STORED_CITATIONS,
    }

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="fktsh-g4g95",
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.get_published_record",
            return_value=published,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record",
            side_effect=lambda r, *a: {**r, "status": "edited"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: {**r, "status": "updated"},
        ) as mock_update,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        result = upsert_record(
            subject, "rogue-scholar.org", "token", record, skip_unchanged=False
        )

    assert result["status"] == "published"
    sent = mock_update.call_args.args[3]
    assert sent["custom_fields"]["pidbox:citations"] == STORED_CITATIONS


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_upsert_record_citations_alone_are_not_a_change():
    "carrying them over rather than clearing them keeps the record unchanged"
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    output = json.loads(subject.write(to="inveniordm"))

    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}
    published = {
        "id": "fktsh-g4g95",
        "created": "2024-01-01T00:00:00+00:00",
        "updated": "2024-01-02T00:00:00+00:00",
        **{k: v for k, v in output.items() if k != "pids"},
    }
    published["custom_fields"] = {
        **published["custom_fields"],
        "pidbox:citations": STORED_CITATIONS,
    }

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="fktsh-g4g95",
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.get_published_record",
            return_value=published,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record"
        ) as mock_edit,
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record"
        ) as mock_update,
    ):
        result = upsert_record(subject, "rogue-scholar.org", "token", record)

    assert result["status"] == "unchanged"
    mock_edit.assert_not_called()
    mock_update.assert_not_called()


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_upsert_record_skips_an_unchanged_record():
    "an unchanged record is not republished, since that writes a new revision"
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    assert subject.is_valid

    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}
    # what the writer is about to send, as InvenioRDM would return it
    output = json.loads(subject.write(to="inveniordm"))
    published = {
        "id": "fktsh-g4g95",
        "created": "2024-01-01T00:00:00+00:00",
        "updated": "2024-01-02T00:00:00+00:00",
        **{k: v for k, v in output.items() if k != "pids"},
    }

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="fktsh-g4g95",
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.get_published_record",
            return_value=published,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record"
        ) as mock_edit,
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record"
        ) as mock_update,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record"
        ) as mock_publish,
    ):
        result = upsert_record(subject, "rogue-scholar.org", "token", record)

    assert result["status"] == "unchanged"
    assert result["updated"] == "2024-01-02T00:00:00+00:00"
    mock_edit.assert_not_called()
    mock_update.assert_not_called()
    mock_publish.assert_not_called()


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_upsert_record_skip_unchanged_can_be_turned_off():
    "skip_unchanged=False forces the republish of a record that did not change"
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}
    # a record that already holds exactly what is about to be sent
    output = json.loads(subject.write(to="inveniordm"))
    published = {
        "id": "fktsh-g4g95",
        **{k: v for k, v in output.items() if k != "pids"},
    }

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="fktsh-g4g95",
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.get_published_record",
            return_value=published,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record",
            side_effect=lambda r, *a: {**r, "status": "edited"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: {**r, "status": "updated"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        result = upsert_record(
            subject, "rogue-scholar.org", "token", record, skip_unchanged=False
        )

    assert result["status"] == "published"


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_upsert_record_uploads_the_pdf_before_publishing():
    """Publishing locks a record's files, so the upload goes on the draft."""
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}
    calls = []

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="fktsh-g4g95",
        ),
        patch("commonmeta.writers.inveniordm_writer.get_published_record"),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record",
            side_effect=lambda r, *a: r,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: r,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.upload_pdf",
            side_effect=lambda m, h, t, r, **kw: calls.append("upload") or r,
        ) as mock_upload,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: (
                calls.append("publish") or {**r, "status": "published"}
            ),
        ),
    ):
        result = upsert_record(
            subject,
            "rogue-scholar.org",
            "token",
            record,
            skip_unchanged=False,
            write_pdf=True,
        )

    assert calls == ["upload", "publish"]
    assert mock_upload.call_args.args[0] is subject
    assert result["status"] == "published"


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_upsert_record_does_not_publish_a_discarded_draft():
    """A draft thrown away for carrying an unpublishable file is not published.

    Publishing it would fail with "One or more files have not completed their
    transfer", which is the state the draft was discarded to escape.
    """
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="fktsh-g4g95",
        ),
        patch("commonmeta.writers.inveniordm_writer.get_published_record"),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record",
            side_effect=lambda r, *a: r,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: r,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.upload_pdf",
            side_effect=lambda m, h, t, r, **kw: {**r, "status": "draft_discarded"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record"
        ) as mock_publish,
    ):
        result = upsert_record(
            subject,
            "rogue-scholar.org",
            "token",
            record,
            skip_unchanged=False,
            write_pdf=True,
        )

    assert result["status"] == "draft_discarded"
    mock_publish.assert_not_called()


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_upsert_record_does_not_skip_a_record_without_its_pdf():
    """Unchanged metadata is no reason to skip while the file is still missing."""
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}
    output = json.loads(subject.write(to="inveniordm", write_pdf=True))
    published = {
        "id": "fktsh-g4g95",
        "files": {"enabled": True, "entries": {}},
        **{k: v for k, v in output.items() if k not in ("pids", "files")},
    }

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="fktsh-g4g95",
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.get_published_record",
            return_value=published,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record",
            side_effect=lambda r, *a: r,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: r,
        ),
        patch("commonmeta.writers.inveniordm_writer.upload_pdf") as mock_upload,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        result = upsert_record(
            subject, "rogue-scholar.org", "token", record, write_pdf=True
        )

    assert result["status"] == "published"
    mock_upload.assert_called_once()


def test_citations_written_to_pidbox_field():
    """IsReferencedBy relations are written to custom_fields.pidbox:citations."""
    record = {
        "id": "fktsh-g4g95",
        "pids": {"doi": {"identifier": "10.53731/kdqkf-nf052"}},
        "metadata": {
            "title": "Test",
            "publication_date": "2024-01-01",
            "resource_type": {"id": "blogpost"},
            "creators": [],
        },
        # deposited under the legacy name; the writer emits the new one
        "custom_fields": {
            "rs:citations": [{"identifier": "10.59350/4q8j1-1ap35", "scheme": "doi"}]
        },
    }
    subject = Metadata(record, via="inveniordm")
    output = subject.write(to="inveniordm")
    assert output is not None
    inveniordm = json.loads(output)
    # no license on this record: rights is omitted rather than raising
    assert dig(inveniordm, "metadata.rights") is None
    assert dig(inveniordm, "custom_fields.pidbox:citations") == [
        {"identifier": "10.59350/4q8j1-1ap35", "scheme": "doi"}
    ]
    assert dig(inveniordm, "custom_fields.rs:citations") is None


@pytest.mark.vcr
def test_write_pdf_defaults_to_false():
    """Records stay metadata-only unless a caller asks for a pdf."""
    from commonmeta.writers.inveniordm_writer import write_inveniordm

    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    assert write_inveniordm(subject)["files"] == {"enabled": False}


@pytest.mark.vcr
def test_write_pdf_without_content_keeps_files_disabled():
    """A record with no rs:content_html cannot produce a pdf.

    Enabling files for it would fail the publish with "Missing uploaded files".
    """
    from commonmeta.writers.inveniordm_writer import write_inveniordm

    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    assert not subject.content
    assert write_inveniordm(subject, write_pdf=True)["files"] == {"enabled": False}


@pytest.mark.vcr
def test_write_pdf_with_content_enables_files():
    """Content is what the pdf is rendered from, so files are enabled."""
    from commonmeta.writers.inveniordm_writer import write_inveniordm

    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    subject.content = "<p>Some post content</p>"
    output = write_inveniordm(subject, write_pdf=True)
    assert output["files"] == {"enabled": True}
    assert output["custom_fields"]["rs:content_html"] == "<p>Some post content</p>"


@pytest.mark.vcr
def test_write_forwards_kwargs_to_the_writer():
    """Metadata.write passes options through to the json writers."""

    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    subject.content = "<p>Some post content</p>"

    default = json.loads(subject.write(to="inveniordm"))
    with_pdf = json.loads(subject.write(to="inveniordm", write_pdf=True))

    assert default["files"] == {"enabled": False}
    assert with_pdf["files"] == {"enabled": True}


@pytest.mark.vcr
def test_write_ignores_options_meant_for_another_writer():
    """Every json writer tolerates kwargs it does not use."""
    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    for fmt in ("commonmeta", "datacite", "schema_org", "csl"):
        assert subject.write(to=fmt, write_pdf=True, style="apa") is not None


@pytest.mark.vcr
def test_push_inveniordm_forwards_write_pdf():
    """push_inveniordm passes the option down to upsert_record."""
    from commonmeta.writers import inveniordm_writer as w

    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    with (
        patch.object(w, "upsert_record", return_value={}) as upsert,
        patch.object(w, "add_record_to_communities", side_effect=lambda m, h, t, r: r),
        patch.object(
            w, "update_external_services", side_effect=lambda m, h, t, r, **k: r
        ),
    ):
        w.push_inveniordm(subject, "example.org", "token", write_pdf=True)

    assert upsert.call_args.kwargs["write_pdf"] is True


@pytest.mark.vcr
def test_push_inveniordm_defaults_write_pdf_to_false():
    """Callers that say nothing keep metadata-only records."""
    from commonmeta.writers import inveniordm_writer as w

    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    with (
        patch.object(w, "upsert_record", return_value={}) as upsert,
        patch.object(w, "add_record_to_communities", side_effect=lambda m, h, t, r: r),
        patch.object(
            w, "update_external_services", side_effect=lambda m, h, t, r, **k: r
        ),
    ):
        w.push_inveniordm(subject, "example.org", "token")

    assert upsert.call_args.kwargs["write_pdf"] is False


@pytest.mark.parametrize(
    "record",
    [
        {"id": "abcd-1234", "status": "error_publish_draft_record"},
        {"id": "abcd-1234", "status": "error_update_draft_record"},
        {"id": None, "status": "error_draft"},
        {"status": "failed_rate_limited"},
    ],
)
@pytest.mark.vcr
def test_communities_are_left_alone_without_a_published_record(record):
    """A new record whose draft could not be published has no published
    record behind its id, and reading one failed with PIDUnregistered."""
    from commonmeta.writers import inveniordm_writer as w

    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    with patch.object(w, "get_record_communities") as communities:
        result = w.add_record_to_communities(subject, "example.org", "token", record)

    communities.assert_not_called()
    assert result == record


@pytest.mark.parametrize("status", ["published", "unchanged", "draft_discarded"])
@pytest.mark.vcr
def test_communities_are_read_for_a_published_record(status):
    from commonmeta.writers import inveniordm_writer as w

    subject = Metadata("10.5281/zenodo.5244404", via="datacite")
    record = {"id": "abcd-1234", "status": status}
    with patch.object(w, "get_record_communities", return_value=[]) as communities:
        w.add_record_to_communities(subject, "example.org", "token", record)

    communities.assert_called_once_with(record, "example.org", "token")


def test_a_record_is_not_added_to_subject_area_communities():
    """A post is found by its OpenAlex subfield or field with a search, so it
    is no longer added to the subject area community of its subfield, or of
    its topic's subfield. A topic community a subject names is still joined."""
    from types import SimpleNamespace

    from commonmeta.writers import inveniordm_writer as w

    subject = SimpleNamespace(
        subjects=[
            {
                "id": "https://openalex.org/subfields/1710",
                "subject": "Information Systems",
            },
            {"id": "https://openalex.org/T10039", "subject": "Open Science"},
        ],
        relations=[],
    )
    record = {"id": "abcd-1234", "status": "published"}
    looked_up = []

    def search_by_slug(slug, type, host, token):
        looked_up.append((slug, type))
        return None

    with (
        patch.object(w, "get_record_communities", return_value=[]),
        patch.object(w, "search_by_slug", side_effect=search_by_slug),
    ):
        w.add_record_to_communities(subject, "example.org", "token", record)

    assert looked_up == [
        ("informationsystems", "topic"),
        ("openscience", "topic"),
    ]


def test_pdf_resources_are_packaged():
    """The pdf stylesheet and its fonts ship with the package."""
    from pathlib import Path

    import commonmeta

    pdf_dir = Path(commonmeta.__file__).parent / "resources" / "pdf"
    assert (pdf_dir / "style.css").is_file()

    fonts = pdf_dir / "fonts"
    expected = {
        "FiraMono-Regular.otf",
        "FiraSans-Bold.otf",
        "FiraSans-Light.otf",
        "FiraSans-LightItalic.otf",
        "FiraSans-SemiBold.otf",
        "FiraSans-SemiBoldItalic.otf",
    }
    assert expected <= {f.name for f in fonts.iterdir()}
    # Fira Sans is SIL OFL 1.1, which requires the licence to travel with it
    assert (fonts / "LICENSE").is_file()


def test_pdf_stylesheet_font_urls_resolve():
    """Every @font-face url points at a file that is actually shipped."""
    import re
    from pathlib import Path

    import commonmeta

    pdf_dir = Path(commonmeta.__file__).parent / "resources" / "pdf"
    css = (pdf_dir / "style.css").read_text(encoding="utf-8")

    urls = re.findall(r'src:\s*url\("([^"]+)"\)', css)
    assert urls, "no @font-face src urls found"
    for url in urls:
        assert (pdf_dir / url).is_file(), f"{url} is referenced but not shipped"


def test_pdf_stylesheet_has_no_stray_src_declarations():
    """`src` outside @font-face is ignored by every css engine."""
    import re
    from pathlib import Path

    import commonmeta

    css = (
        Path(commonmeta.__file__).parent / "resources" / "pdf" / "style.css"
    ).read_text(encoding="utf-8")

    depth_is_font_face = False
    for line in css.split("\n"):
        stripped = line.strip()
        if stripped.startswith("@font-face"):
            depth_is_font_face = True
        elif stripped == "}":
            depth_is_font_face = False
        elif re.match(r"src:\s*url\(", stripped):
            assert depth_is_font_face, f"stray src declaration: {stripped}"


def test_pdf_stylesheet_font_faces_are_top_level():
    """A nested @font-face is dead css: WeasyPrint does not implement nesting."""
    css = (PDF_RESOURCES / "style.css").read_text(encoding="utf-8")

    depth = 0
    for line in css.split("\n"):
        stripped = line.strip()
        if stripped.startswith("@font-face"):
            assert depth == 0, f"@font-face nested inside another rule: {stripped}"
        depth += stripped.count("{") - stripped.count("}")


def test_pdf_embeds_the_shipped_fonts(render_pdf):
    """The bundled Fira faces reach the pdf rather than a system fallback.

    WeasyPrint applies @font-face only when the same FontConfiguration reaches
    both the stylesheet and the render; miss it and the text silently comes out
    in DejaVu Sans. Embedded font names are readable in an uncompressed pdf,
    where they carry the subset prefix WeasyPrint generates (``EYBJQT+``).
    """
    sample = sample_metadata(
        "<h1>Heading</h1>"
        "<p>Body text, <em>emphasis</em> and <code>inline_code()</code>.</p>"
    )
    pdf = render_pdf(sample, uncompressed_pdf=True)

    fonts = {m.decode() for m in re.findall(rb"/BaseFont\s*/\w+\+([\w-]+)", pdf)}
    assert "Fira-Sans-Light" in fonts  # html { font-family: Fira Sans; weight 300 }
    assert "Fira-Sans-Bold" in fonts  # h1
    assert "Fira-Sans-Light-Italic" in fonts  # em
    assert "Fira-Mono-Light" in fonts  # code, pre, at weight 300


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_pdf_is_tagged_and_archival(render_pdf):
    """The rendition is PDF/A-3a: archival, and tagged for a screen reader.

    A tagged pdf carries a structure tree, so headings, lists and figures reach
    assistive technology as structure rather than as placed glyphs.
    """
    subject = Metadata(
        "https://rogue-scholar.org/api/records/7tatc-wh557", via="inveniordm"
    )

    metadata = read_pdf_metadata(render_pdf(subject))

    assert metadata["variant"] == "PDF/A-3a"
    assert metadata["tagged"] is True


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_pdf_embeds_the_feature_image(render_pdf):
    """The feature image reaches the title page as an image.

    An image the render cannot fetch leaves its alt text printed across the
    page instead, so this checks for the image object itself.
    """
    import pikepdf

    subject = Metadata(
        "https://rogue-scholar.org/api/records/7tatc-wh557", via="inveniordm"
    )

    pdf = render_pdf(subject)

    with pikepdf.open(BytesIO(pdf)) as document:
        page = pikepdf.Page(document.pages[0])
        # get_images() since pikepdf 10, .images on the 9.x line Python 3.9 gets
        images = page.get_images() if hasattr(page, "get_images") else page.images
    assert len(images) == 1


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_pdf_images_are_not_interpolated(render_pdf):
    """PDF/A forbids /Interpolate on an image (ISO 19005-3 6.2.8).

    WeasyPrint sets it on every image it draws, and veraPDF fails the file on
    it, so the writer takes the key back out.
    """
    import pikepdf

    subject = Metadata(
        "https://rogue-scholar.org/api/records/7tatc-wh557", via="inveniordm"
    )

    pdf = render_pdf(subject)

    with pikepdf.open(BytesIO(pdf)) as document:
        images = [
            obj
            for obj in document.objects
            if isinstance(obj, pikepdf.Stream)
            and obj.get("/Subtype", None) == pikepdf.Name.Image
        ]
        assert images, "no image to check"
        assert all("/Interpolate" not in image for image in images)


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_pdf_embeds_the_post_content(render_pdf):
    """rs:content_html travels inside the pdf as the source it was rendered from.

    PDF/A-3 is the variant that allows an embedded file of any type, and it is
    what makes the deposited pdf a container for the post rather than only a
    rendering of it. The content is the body of that file, which carries the
    record in its head as schema.org json-ld and as meta tags.
    """
    subject = Metadata(
        "https://rogue-scholar.org/api/records/7tatc-wh557", via="inveniordm"
    )

    pdf = render_pdf(subject)

    assert read_pdf_metadata(pdf)["attachments"] == {
        "10.59350_dn2mm-m9q51.html": "text/html"
    }
    assert f"<body>\n{subject.content}\n</body>" in read_pdf_attachment(pdf).decode(
        "utf-8"
    )
    assert read_pdf_attachment(pdf, "10.59350_dn2mm-m9q51.html") is not None
    assert read_pdf_attachment(pdf, "absent.html") is None


def test_pdf_of_an_untagged_render_is_reported_as_untagged(render_pdf):
    """`tagged` says what the pdf carries, rather than what was asked for."""
    pdf = render_pdf(sample_metadata("<p>Body</p>"), pdf_variant=None)

    metadata = read_pdf_metadata(pdf)

    assert metadata["tagged"] is False
    assert "variant" not in metadata


@pytest.mark.vcr("test_rogue_scholar.yaml")
def test_pdf_metadata_round_trip(render_pdf):
    """What the writer puts in the head of the document comes back out of the pdf."""
    subject = Metadata(
        "https://rogue-scholar.org/api/records/1xr7q-9fp18", via="inveniordm"
    )

    metadata = read_pdf_metadata(render_pdf(subject))

    assert metadata["title"] == "Rogue Scholar learns about communities"
    assert metadata["authors"] == ["Martin Fenner"]
    assert metadata["description"].startswith("The Rogue Scholar infrastructure")
    # the keywords the title page prints, said once for the whole pdf: the
    # classification names what it is, the field of science is left out
    assert metadata["keywords"] == ["Information Systems (Subfield)", "Rogue Scholar"]
    assert metadata["generator"] == "Ghost"  # the blog platform, from rs:generator
    assert metadata["created"] == "2024-10-07"
    assert metadata["modified"] == "2025-01-23"
    assert metadata["language"] == "en"
    assert metadata["producer"].startswith("WeasyPrint")


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_to_pdf_html_front_matter(feature_image):
    """The title page carries what the rogue-scholar-api pdf template carried."""
    subject = Metadata(
        "https://rogue-scholar.org/api/records/7tatc-wh557", via="inveniordm"
    )

    html = to_pdf_html(subject)

    assert "<title>Linguistic roots of connectionism</title>" in html
    assert "<h1>Linguistic roots of connectionism</h1>" in html
    # what every page after the title page carries at its head and its foot,
    # written once here and taken out of the flow by `position: running()`
    assert (
        '<div class="running-head"><b>The Ideophone</b> • Linguistic roots of '
        'connectionism</div><div class="running-foot">'
        '<a href="https://doi.org/10.59350/dn2mm-m9q51">'
        "https://doi.org/10.59350/dn2mm-m9q51</a></div>" in html
    )
    assert '<p class="author"><span>Mark\u00a0Dingemanse</span></p>' in html
    # what the record is, when it came out, and what it came out in
    assert (
        '<div class="date">Blog post published July 22, 2021 in '
        "<i>The Ideophone</i></div>" in html
    )
    assert 'class="identifier"><a href="https://doi.org/10.59350/dn2mm-m9q51"' in html
    assert '<div class="abstract"><h4>Abstract</h4>This Lingbuzz preprint' in html
    # the tags the post gave itself, not the subjects it was classified into
    assert (
        '<div class="keywords"><h4>Keywords</h4>Language and Linguistics '
        "(Subfield), Linguistics, Threads</div>" in html
    )
    # the image travels in the document rather than being linked from the blog
    assert feature_image.call_args.args[0] == (
        "https://ideophone.org/files/E4FEkLuWUAI6IwO-696x1024.png"
    )
    # asked for as an image: a blog behind a filter answers a bare request
    # with 406 Not Acceptable
    assert feature_image.call_args.kwargs["headers"]["Accept"].startswith("image/")
    assert (
        '<img class="feature-image" alt="Feature image" src="data:image/png;base64,'
        in html
    )
    # how to cite it, in apa and in the language of the rendition
    assert (
        '<div class="recommended-citation"><h4>Recommended citation</h4>'
        "Dingemanse, M. (2021, July 22). Linguistic roots of connectionism. "
        "<i>The Ideophone</i>. https://doi.org/10.59350/dn2mm-m9q51</div>" in html
    )
    assert '<div class="rights"><h4>Copyright</h4>Copyright ' in html
    assert (
        "&copy;</span> Mark Dingemanse 2021. Distributed under the terms of the "
        '<a href="https://creativecommons.org/licenses/by/4.0/legalcode">Creative '
        "Commons Attribution 4.0 International License</a>, which permits" in html
    )
    # the body is the post content, with an alt description on every image
    assert html.endswith(
        f"</section>{to_pdf_content(subject.content, 'en')}</body></html>"
    )
    assert 'alt="Image"' in html


@pytest.mark.parametrize(
    "content, expected",
    [
        # a tagged pdf needs a description for every image, and WeasyPrint
        # logs an error for each one that has none
        ('<p><img src="rnn.jpg"></p>', 'alt="Image"'),
        ('<p><img src="rnn.jpg" alt=""></p>', 'alt="Image"'),
        # the caption of the figure it sits in says more than a label does
        (
            '<figure><img src="rnn.jpg"><figcaption>A low-rank RNN</figcaption></figure>',
            'alt="A low-rank RNN"',
        ),
        # the caption paragraph of a WordPress wrapper is a caption too
        (
            '<div class="wp-caption"><img src="axis.jpg">'
            '<p class="wp-caption-text">Fused atlas of Apatosaurus</p></div>',
            'alt="Fused atlas of Apatosaurus"',
        ),
        # as is the one WordPress copies into an attribute, markup and all
        (
            '<p><img src="rnn.jpg" data-image-caption="&lt;p&gt;A low-rank '
            'RNN&lt;/p&gt;"></p>',
            'alt="A low-rank RNN"',
        ),
        ('<p><img src="rnn.jpg" title="Figure 1"></p>', 'alt="Figure 1"'),
        # a caption field filled in with "image" has said nothing a label does
        # not say, so the search goes on rather than stopping there
        ('<p><img src="rnn.jpg" title="image"></p>', 'alt="Image"'),
        (
            '<figure><img src="rnn.jpg" title="A low-rank RNN">'
            "<figcaption>Photo</figcaption></figure>",
            'alt="A low-rank RNN"',
        ),
        # the media title WordPress writes is the name of the file, which
        # describes nothing: it is not read
        (
            '<p><img src="rnn.jpg" data-image-title="MA5-15569_annotated"></p>',
            'alt="Image"',
        ),
    ],
)
def test_to_pdf_content_describes_every_image(content, expected):
    """An image without an alt description gets one."""
    assert expected in to_pdf_content(content, "en")


def test_to_pdf_content_keeps_the_description_a_post_gives():
    """Content that describes its own images is passed through untouched."""
    content = '<p><img src="rnn.jpg" alt="A low-rank RNN"></p>'

    assert to_pdf_content(content, "en") == content
    assert to_pdf_content("<p>No image here</p>", "en") == "<p>No image here</p>"
    assert to_pdf_content(None, "en") == ""


def test_to_pdf_content_labels_an_image_in_the_language_of_the_post():
    """The label a screen reader reads is in the document's language."""
    assert 'alt="Bild"' in to_pdf_content('<p><img src="rnn.jpg"></p>', "de")


@pytest.mark.parametrize(
    "response",
    [
        # the blog no longer serves it
        SimpleNamespace(raise_for_status=Mock(side_effect=RequestException("404"))),
        # or serves something that is not an image, e.g. an error page
        image_response(b"<html>Not found</html>", "text/html"),
    ],
)
def test_to_pdf_html_leaves_out_an_unusable_feature_image(response):
    """An image that cannot be fetched is left out, not left as a broken img.

    WeasyPrint draws the alt text where an image fails, which would print
    "Feature image" across the title page.
    """
    from commonmeta import io_utils

    sample = sample_metadata("<p>Body</p>")
    sample.image = "https://example.org/feature.png"

    with patch.object(
        io_utils, "http", SimpleNamespace(get=Mock(return_value=response))
    ):
        html = to_pdf_html(sample)

    assert "feature-image" not in html
    assert "Feature image" not in html


@pytest.mark.vcr("test_external_doi.yaml")
def test_to_pdf_html_in_another_language():
    """Front matter labels and the date follow the language of the post."""
    subject = Metadata(
        "https://rogue-scholar.org/api/records/9jsrb-jtc73", via="inveniordm"
    )

    html = to_pdf_html(subject)

    assert html.startswith("<html lang='de'>")
    assert (
        '<div class="date">Blogbeitrag veröffentlicht am 12. Juli 2021 in '
        "<i>Gemeinsamer Blog der DINI AGs</i></div>" in html
    )
    assert "<h4>Zusammenfassung</h4>" in html
    assert "<h4>Urheberrecht</h4>" in html


@pytest.mark.parametrize(
    "license_, expected",
    [
        (
            {"id": "CC-BY-4.0", "url": "https://creativecommons.org/licenses/by/4.0"},
            'Copyright <span class="copyright">&copy;</span> Ada Lovelace 2024. '
            'Distributed under the terms of the <a href="https://creativecommons.org'
            '/licenses/by/4.0">Creative Commons Attribution 4.0 International '
            "License</a>, which permits unrestricted use, distribution, and "
            "reproduction in any medium, provided the original author and source "
            "are credited.",
        ),
        (
            {
                "id": "CC0-1.0",
                "url": "https://creativecommons.org/publicdomain/zero/1.0",
            },
            "This is an open access article, free of all copyright, and may be "
            "freely reproduced, distributed, transmitted, modified, built upon, or "
            "otherwise used by anyone for any lawful purpose. The work is made "
            'available under the <a href="https://creativecommons.org/publicdomain'
            '/zero/1.0">Creative Commons CC0 public domain dedication</a>.',
        ),
        (None, None),
    ],
)
def test_to_pdf_rights(license_, expected):
    """CC0 waives copyright rather than asserting it, and a post may have neither."""
    from commonmeta.io_utils import to_pdf_rights

    sample = sample_metadata("<p>Body</p>")
    sample.license = license_
    sample.date_published = "2024-05-06"

    assert to_pdf_rights(sample, ["Ada Lovelace"], "en") == expected


def test_to_pdf_rights_credits_more_than_one_author():
    """The copyright line names the first author, then et al."""
    from commonmeta.io_utils import to_pdf_rights

    sample = sample_metadata("<p>Body</p>")
    sample.license = {"id": "CC-BY-4.0", "url": "https://example.org/by"}
    sample.date_published = "2024-05-06"

    rights = to_pdf_rights(sample, ["Ada Lovelace", "Charles Babbage"], "en")

    assert "Ada Lovelace et al. 2024." in rights


def test_to_pdf_html_keeps_the_markup_a_title_carries():
    """Post titles are html: an italicised species name is not the same string.

    https://rogue-scholar.org/records/0fvwt-b6s55 is one whose title reads
    wrong without it.
    """
    sample = sample_metadata(
        "<p>Body</p>",
        title="The atlas/axis complex of <i>Apatosaurus louisae</i> CM 3018",
    )
    sample.description = "A <em>very</em> short description"

    html = to_pdf_html(sample)

    assert (
        "<h1>The atlas/axis complex of <i>Apatosaurus louisae</i> CM 3018</h1>" in html
    )
    assert "<h4>Abstract</h4>A <em>very</em> short description</div>" in html
    # the pdf's own title is text, so the tags come out of it
    assert (
        "<title>The atlas/axis complex of Apatosaurus louisae CM 3018</title>" in html
    )


def test_to_pdf_html_drops_markup_that_is_not_inline():
    """Anything that would lay out, load or run is dropped, not shown as text."""
    sample = sample_metadata(
        "<p>Body</p>", title='Fish & <chips onclick="x()">today</chips>'
    )
    sample.description = "<script>alert(1)</script><p>A description</p>"

    html = to_pdf_html(sample)

    assert "<h1>Fish &amp; today</h1>" in html
    assert "<chips" not in html and "onclick" not in html
    assert '<div class="abstract"><h4>Abstract</h4>A description</div>' in html
    assert "alert(1)" not in html


def test_write_pdf_rendition_without_content(weasyprint):
    """A record with no post content is rendered as its title page alone.

    That is every input but a record read through the InvenioRDM reader, which
    is the one that carries the html of a post.
    """
    sample = sample_metadata(None, title="A record with no post behind it")

    pdf = write_pdf_rendition(sample, url_fetcher=offline_url_fetcher())
    assert pdf is not None

    metadata = read_pdf_metadata(pdf)
    assert metadata["title"] == "A record with no post behind it"
    assert metadata["variant"] == "PDF/A-3a"
    # the html the pdf was rendered from is the only file it ever carries
    assert "attachments" not in metadata


def test_upload_pdf_registers_uploads_and_commits():
    """InvenioRDM takes a file in three calls, in that order."""
    from commonmeta.writers import inveniordm_writer as w

    record = {"id": "fktsh-g4g95"}
    sample = sample_metadata("<p>Body</p>")
    with (
        patch.object(w, "write_pdf_rendition", return_value=b"%PDF-1.7 pdf"),
        patch.object(w, "http") as mock_http,
    ):
        mock_http.post.return_value.status_code = 201
        result = w.upload_pdf(sample, "rogue-scholar.org", "token", record)

    base = "https://rogue-scholar.org/api/records/fktsh-g4g95/draft/files"
    assert mock_http.post.call_args_list[0].args[0] == base
    assert mock_http.post.call_args_list[0].kwargs["json"] == [
        {"key": "10.53731_kdqkf-nf052.pdf"}
    ]
    assert mock_http.put.call_args.args[0] == f"{base}/10.53731_kdqkf-nf052.pdf/content"
    assert mock_http.put.call_args.kwargs["data"] == b"%PDF-1.7 pdf"
    assert (
        mock_http.post.call_args_list[1].args[0]
        == f"{base}/10.53731_kdqkf-nf052.pdf/commit"
    )
    assert result["files"] == ["10.53731_kdqkf-nf052.pdf"]


def test_upload_pdf_survives_a_refused_upload():
    """A published record's files are locked; the record is still published."""
    from commonmeta.writers import inveniordm_writer as w

    record = {"id": "fktsh-g4g95"}
    with (
        patch.object(w, "write_pdf_rendition", return_value=b"%PDF-1.7 pdf"),
        patch.object(w, "http") as mock_http,
    ):
        mock_http.post.return_value.status_code = 403
        result = w.upload_pdf(
            sample_metadata("<p>Body</p>"), "rogue-scholar.org", "token", record
        )

    mock_http.put.assert_not_called()
    assert "files" not in result
    assert "status" not in result


def test_to_pdf_byline_links_a_name_to_its_orcid():
    """An author with an orcid gets the iD icon, and the name carries the link."""
    from commonmeta.io_utils import to_pdf_byline

    byline = to_pdf_byline(
        [
            {"name": "Mike Taylor", "orcid": "0000-0002-1003-5675"},
            {"name": "Matt Wedel", "orcid": None},
        ]
    )

    # a name is held together by no-break spaces, so a byline that runs to a
    # second line breaks at the comma between two names and not inside one
    assert byline == (
        '<p class="author">'
        '<a href="https://orcid.org/0000-0002-1003-5675"><span>Mike\u00a0Taylor</span>'
        '<img class="orcid" alt="ORCID iD" src="orcid.svg" /></a>, '
        "<span>Matt\u00a0Wedel</span></p>"
    )


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_to_pdf_authors_reads_the_orcid_of_each_author(feature_image):
    """The orcid comes off the contributor, validated rather than assumed."""
    from commonmeta.io_utils import to_pdf_authors

    subject = Metadata(
        "https://rogue-scholar.org/api/records/7tatc-wh557", via="inveniordm"
    )

    assert to_pdf_authors(subject) == [{"name": "Mark Dingemanse", "orcid": None}]

    subject.contributors[0]["person"]["id"] = "https://orcid.org/0000-0002-1003-5675"
    assert to_pdf_authors(subject) == [
        {"name": "Mark Dingemanse", "orcid": "0000-0002-1003-5675"}
    ]


def test_the_orcid_icon_ships_with_the_pdf_resources():
    """The byline references it next to the stylesheet, so it has to be there."""
    assert (PDF_RESOURCES / "orcid.svg").is_file()


def test_to_pdf_keywords_says_what_each_subject_is():
    """A record carries its classifications alongside the blog's own tags.

    The classification has an id saying what it is - an OpenAlex subfield or
    topic - and the tag the post gave itself has none, so a reader can tell
    which of them the post claimed for itself. The field of science is left
    out: it is the coarsest of them and says the least about a post.
    """
    from commonmeta.io_utils import to_pdf_keywords

    sample = sample_metadata("<p>Body</p>")
    sample.subjects = [
        {"id": "https://openalex.org/subfields/1203", "subject": "Language"},
        {"id": "https://openalex.org/T12417", "subject": "Morphology"},
        # the field of science is the coarsest classification, and left out
        {"id": "http://www.oecd.org/science/inno/38235147.pdf?6.2", "subject": "Arts"},
        {"subject": "Linguistics"},
        {"subject": "Threads"},
        {"scheme": "Keyword"},  # nothing to name
    ]

    assert to_pdf_keywords(sample) == [
        "Language (Subfield)",
        "Morphology (Topic)",
        "Linguistics",
        "Threads",
    ]

    sample.subjects = None
    assert to_pdf_keywords(sample) == []


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_pdf_renders_the_orcid_icon_and_its_link(render_pdf):
    """The icon is drawn and the byline links to the orcid it belongs to."""
    import pikepdf

    subject = Metadata(
        "https://rogue-scholar.org/api/records/7tatc-wh557", via="inveniordm"
    )
    subject.contributors[0]["person"]["id"] = "https://orcid.org/0000-0002-1003-5675"

    pdf = render_pdf(subject)

    with pikepdf.open(BytesIO(pdf)) as document:
        links = [
            str(annotation.A.URI)
            for annotation in document.pages[0].get("/Annots", [])
            if "/A" in annotation and "/URI" in annotation.A
        ]
    assert "https://orcid.org/0000-0002-1003-5675" in links


def test_no_pids_when_the_id_is_not_a_doi():
    """A blog that registers its own DOIs elsewhere and has not put one in its
    feed yet leaves the record with a url for an id.

    InvenioRDM's PID schema requires an identifier, so declaring an external
    DOI without one is refused and the draft is never created. No pids at all
    is a valid draft; the DOI is added to it later.
    """
    subject = Metadata(
        {
            "id": "https://example.org/blog/a-post/",
            "type": "BlogPost",
            "titles": [{"title": "A post"}],
        },
        via="commonmeta",
    )

    inveniordm = json.loads(subject.write(to="inveniordm"))

    assert inveniordm["pids"] == {}


def test_an_external_doi_is_still_declared():
    subject = Metadata(
        {
            "id": "https://doi.org/10.5438/abc1-2345",
            "type": "BlogPost",
            "titles": [{"title": "A post"}],
        },
        via="commonmeta",
    )

    inveniordm = json.loads(subject.write(to="inveniordm"))

    assert inveniordm["pids"] == {
        "doi": {"identifier": "10.5438/abc1-2345", "provider": "external"}
    }


def test_a_record_survives_a_pdf_that_will_not_render():
    """WeasyPrint fails on some posts -- a tagged-pdf assertion on a figure it
    has already marked, among others. The exception came out of upload_pdf,
    through upsert_record, and took the record with it: a post went unwritten
    because a picture in it could not be drawn."""
    from commonmeta.writers import inveniordm_writer

    record = {"id": "hbnb8-1rw96"}

    with patch.object(
        inveniordm_writer, "write_pdf_rendition", side_effect=AssertionError()
    ):
        result = inveniordm_writer.upload_pdf(Mock(), "example.org", None, dict(record))

    assert result == record


def test_a_record_survives_having_no_pdf_to_upload():
    from commonmeta.writers import inveniordm_writer

    record = {"id": "hbnb8-1rw96"}

    with patch.object(inveniordm_writer, "write_pdf_rendition", return_value=None):
        result = inveniordm_writer.upload_pdf(Mock(), "example.org", None, dict(record))

    assert result == record


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_a_record_without_a_pdf_is_published_metadata_only():
    """Surviving the render is not enough: the draft still has to publish.

    A draft with files enabled and none uploaded is refused with "Missing
    uploaded files", so a rendition that could not be made took the post with
    it anyway. The record goes out metadata-only instead.
    """
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}

    with (
        patch("commonmeta.writers.inveniordm_writer.search_by_doi", return_value=None),
        patch("commonmeta.writers.inveniordm_writer.search_by_guid", return_value=None),
        patch(
            "commonmeta.writers.inveniordm_writer.create_draft_record",
            side_effect=lambda r, *a: {**r, "id": "fktsh-g4g95", "status": "draft"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.write_pdf_rendition",
            side_effect=AssertionError(),
        ),
        patch("commonmeta.writers.inveniordm_writer.draft_file_keys", return_value=[]),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: {**r, "status": "updated"},
        ) as mock_update,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        result = upsert_record(
            subject, "rogue-scholar.org", "token", record, write_pdf=True
        )

    assert result["status"] == "published"
    assert mock_update.call_args.args[3]["files"] == {"enabled": False}


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_a_record_that_already_has_a_pdf_keeps_its_files_enabled():
    """A file the record already carries publishes it, so files stay on.

    Only a record with none at all is turned metadata-only; one whose upload
    was refused -- a published record locks its files -- still has the pdf of
    an earlier run to publish.
    """
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}
    output = json.loads(subject.write(to="inveniordm", write_pdf=True))
    published = {
        "id": "fktsh-g4g95",
        "files": {"enabled": True, "entries": {"10.59350_dn2mm-m9q51.pdf": {}}},
        **{k: v for k, v in output.items() if k not in ("pids", "files")},
    }

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="fktsh-g4g95",
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.get_published_record",
            return_value=published,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record",
            side_effect=lambda r, *a: r,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.write_pdf_rendition",
            side_effect=AssertionError(),
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: {**r, "status": "updated"},
        ) as mock_update,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        result = upsert_record(
            subject,
            "rogue-scholar.org",
            "token",
            record,
            skip_unchanged=False,
            write_pdf=True,
        )

    assert result["status"] == "published"
    for call in mock_update.call_args_list:
        assert call.args[3].get("files", {}) != {"enabled": False}


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_a_pdf_attached_this_run_keeps_files_enabled():
    """A first publish whose rendition arrived is not turned metadata-only.

    upload_pdf reports the file it attached, and the service backend reported
    it under a key the check did not read -- so every record getting its first
    pdf was logged as "without a pdf rendition" and published with files
    turned off, the very thing that strips the file it had just been given.
    """
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}

    with (
        patch("commonmeta.writers.inveniordm_writer.search_by_doi", return_value=None),
        patch("commonmeta.writers.inveniordm_writer.search_by_guid", return_value=None),
        patch(
            "commonmeta.writers.inveniordm_writer.create_draft_record",
            side_effect=lambda r, *a: {**r, "id": "fktsh-g4g95", "status": "draft"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.upload_pdf",
            side_effect=lambda m, h, t, r, **kw: {
                **r,
                "files": ["10.59350_dn2mm-m9q51.pdf"],
            },
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: {**r, "status": "updated"},
        ) as mock_update,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        result = upsert_record(
            subject, "rogue-scholar.org", "token", record, write_pdf=True
        )

    assert result["status"] == "published"
    for call in mock_update.call_args_list:
        assert call.args[3].get("files", {}) != {"enabled": False}


@pytest.mark.vcr("test_rogue_scholar_blog_post.yaml")
def test_a_draft_that_already_carries_a_file_keeps_files_enabled():
    """The draft is asked, not assumed empty from what this run attached.

    A rendition that could not be made leaves whatever the draft already has --
    an earlier run's pdf, one this run could not replace -- and turning files
    off on a draft that carries one strips it on publish.
    """
    string = "https://rogue-scholar.org/api/records/7tatc-wh557"
    subject = Metadata(string, via="inveniordm")
    record = {"doi": "10.59350/dn2mm-m9q51", "previous_doi": None}

    with (
        patch("commonmeta.writers.inveniordm_writer.search_by_doi", return_value=None),
        patch("commonmeta.writers.inveniordm_writer.search_by_guid", return_value=None),
        patch(
            "commonmeta.writers.inveniordm_writer.create_draft_record",
            side_effect=lambda r, *a: {**r, "id": "fktsh-g4g95", "status": "draft"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.write_pdf_rendition",
            side_effect=AssertionError(),
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.draft_file_keys",
            return_value=["10.59350_dn2mm-m9q51.pdf"],
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, *a: {**r, "status": "updated"},
        ) as mock_update,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        result = upsert_record(
            subject, "rogue-scholar.org", "token", record, write_pdf=True
        )

    assert result["status"] == "published"
    for call in mock_update.call_args_list:
        assert call.args[3].get("files", {}) != {"enabled": False}


def _rogue_scholar_metadata(doi="https://doi.org/10.59350/wg8rv-awm24"):
    """A record carrying a Rogue Scholar doi, read from a local fixture.

    Offline on purpose: what is under test is which provider the writer
    declares, which is decided from the doi alone.
    """
    subject = Metadata("tests/fixtures/commonmeta.json")
    subject.id = doi
    return subject


def test_doi_provider_defaults_to_the_one_the_prefix_implies():
    """Unchanged for the instance that mints the doi."""
    inveniordm = write_inveniordm(_rogue_scholar_metadata())

    assert dig(inveniordm, "pids.doi") == {
        "identifier": "10.59350/wg8rv-awm24",
        "provider": "crossref",
    }


def test_doi_provider_can_name_the_provider_the_target_offers():
    """A Rogue Scholar doi is another instance's external doi.

    The prefix says who mints the doi, not which providers the instance being
    pushed to configures. Zenodo has datacite and external and no crossref, so
    a record declaring crossref there names a provider that does not exist.
    """
    inveniordm = write_inveniordm(_rogue_scholar_metadata(), doi_provider="external")

    assert dig(inveniordm, "pids.doi") == {
        "identifier": "10.59350/wg8rv-awm24",
        "provider": "external",
    }


def test_doi_provider_still_needs_a_doi_to_declare():
    """InvenioRDM refuses a pid with a provider and no identifier."""
    subject = _rogue_scholar_metadata(doi="not-a-doi")

    # Empty rather than absent, as the untouched branch below it already was.
    assert not write_inveniordm(subject, doi_provider="external").get("pids")


def test_a_supplied_pdf_enables_files_a_post_could_not_render():
    """The content check is about rendering, and nothing is rendered here.

    Files stay disabled for a post with no rs:content_html, because enabling
    them for a record that cannot produce a file fails the publish. A caller
    bringing its own file has one regardless.
    """
    subject = _rogue_scholar_metadata()
    assert not subject.content

    assert write_inveniordm(subject, write_pdf=True)["files"] == {"enabled": False}
    assert write_inveniordm(subject, write_pdf=True, pdf_supplied=True)["files"] == {
        "enabled": True
    }


def test_upload_pdf_deposits_the_file_it_was_given():
    """A caller's own file is deposited as it stands, not re-rendered.

    An archived rendition is the file that was archived; rendering the post
    again would deposit a different one, and could fail where the first did
    not.
    """
    subject = _rogue_scholar_metadata()
    record = {"id": "fktsh-g4g95", "doi": "10.59350/wg8rv-awm24"}

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.write_pdf_rendition"
        ) as mock_render,
        patch("commonmeta.writers.inveniordm_writer.http") as mock_http,
    ):
        mock_http.post.return_value = Mock(status_code=201)
        mock_http.put.return_value = Mock(status_code=200)
        result = upload_pdf(
            subject, "zenodo.org", "token", record, pdf=b"%PDF-supplied"
        )

    mock_render.assert_not_called()
    assert result["files"] == ["10.59350_wg8rv-awm24.pdf"]
    assert mock_http.put.call_args.kwargs["data"] == b"%PDF-supplied"


# Zenodo, a generic InvenioRDM: it has the contrib field journal:journal and
# neither the rs: namespace nor invenio-pidbox.

ROGUE_SCHOLAR_RECORD = (
    Path(__file__).parent / "fixtures" / "inveniordm-rogue-scholar.json"
)

BLOG_TITLE = "Aaron Tay's Musings about Librarianship"


def _zenodo_input() -> Metadata:
    """A Rogue Scholar post, read the way the InvenioRDM reader reads one.

    Read from a fixture rather than over the wire: what is under test is what
    the writer says about a record, and this one says everything a target
    without the Rogue Scholar custom fields has to be told another way -- a
    blog identified by a doi, the post's html and feature image, and a pdf
    rendition already deposited as a record file.
    """
    return Metadata(str(ROGUE_SCHOLAR_RECORD), via="inveniordm")


def test_zenodo_input_carries_what_the_custom_fields_hold():
    """The fixture is only interesting while it exercises every branch below."""
    subject = _zenodo_input()

    assert subject.id == "https://doi.org/10.59350/5cj54-ha154"
    assert subject.container.get("title") == BLOG_TITLE
    assert subject.content and subject.image
    assert subject.files[0]["key"] == "10.59350-5cj54-ha154.pdf"


def test_zenodo_writes_only_the_custom_fields_the_target_installs():
    """rs: and pidbox: are refused as unknown fields, and take the record."""
    subject = _zenodo_input()

    generic = write_inveniordm(subject, profile="generic", doi_provider="external")
    rogue_scholar = write_inveniordm(subject, doi_provider="external")

    assert list(generic["custom_fields"]) == ["journal:journal"]
    assert dig(generic, "custom_fields.journal:journal.title") == BLOG_TITLE
    # unchanged for the instance that has them
    assert (
        dig(rogue_scholar, "custom_fields.rs:doi") == "https://doi.org/10.59350/musings"
    )
    assert dig(rogue_scholar, "custom_fields.rs:generator") == {"id": "Substack"}
    assert dig(rogue_scholar, "custom_fields.rs:content_html") == subject.content
    assert dig(rogue_scholar, "custom_fields.rs:image") == subject.image


def test_zenodo_relates_the_blog_that_journal_journal_cannot_name():
    """journal:journal has a title and an issn and no doi, so the blog doi,
    which is all this blog has, is an ispartof related identifier instead."""
    subject = _zenodo_input()

    generic = write_inveniordm(subject, profile="generic", doi_provider="external")
    rogue_scholar = write_inveniordm(subject, doi_provider="external")

    assert dig(generic, "metadata.related_identifiers") == [
        {
            "identifier": "10.59350/sfw0f-2fe65",
            "scheme": "doi",
            "relation_type": {"id": "isversionof"},
        },
        {
            "identifier": "10.59350/musings",
            "scheme": "doi",
            "relation_type": {"id": "ispartof"},
        },
    ]
    # said once, though the reader states the blog doi twice: as the
    # container's identifier and as an IsPartOf relation
    assert dig(rogue_scholar, "metadata.related_identifiers") == [
        {
            "identifier": "10.59350/sfw0f-2fe65",
            "scheme": "doi",
            "relation_type": {"id": "isversionof"},
        }
    ]


def test_zenodo_relates_the_works_citing_the_post():
    """Citing works live in pidbox:citations, which a generic target has not."""
    subject = _zenodo_input()
    subject.relations = subject.relations + [
        {"id": "https://doi.org/10.59350/n2tya-6c468", "type": "IsReferencedBy"}
    ]
    citation = {
        "identifier": "10.59350/n2tya-6c468",
        "scheme": "doi",
        "relation_type": {"id": "isreferencedby"},
    }

    generic = write_inveniordm(subject, profile="generic", doi_provider="external")
    rogue_scholar = write_inveniordm(subject, doi_provider="external")

    assert citation in dig(generic, "metadata.related_identifiers")
    assert "pidbox:citations" not in generic["custom_fields"]
    assert dig(rogue_scholar, "custom_fields.pidbox:citations") == [
        {"identifier": "10.59350/n2tya-6c468", "scheme": "doi"}
    ]
    assert citation not in dig(rogue_scholar, "metadata.related_identifiers")


def test_zenodo_writes_the_subjects_it_needs_no_vocabulary_for():
    """The subject ids name vocabularies only this instance installs -- the
    OpenAlex ones and the OECD fields of science. A target without them
    refuses the whole record for one it cannot resolve ("400 Invalid value
    https://openalex.org/subfields/1710"), so it is told the names instead."""
    subject = _zenodo_input()

    generic = write_inveniordm(subject, profile="generic", doi_provider="external")
    rogue_scholar = write_inveniordm(subject, doi_provider="external")

    assert dig(generic, "metadata.subjects") == [
        {"subject": "Library and Information Sciences"},
        {"subject": "Social Sciences"},
        {"subject": "Other humanities"},
    ]
    # unchanged for the instance whose vocabularies those are
    assert dig(rogue_scholar, "metadata.subjects") == [
        {
            "id": "https://openalex.org/subfields/3309",
            "subject": "Library and Information Sciences",
            "scheme": "Subfields",
        },
        {
            "id": "https://openalex.org/fields/33",
            "subject": "Social Sciences",
            "scheme": "Fields",
        },
        {
            "id": "http://www.oecd.org/science/inno/38235147.pdf?6.5",
            "subject": "Other humanities",
            "scheme": "FOS",
        },
    ]


def test_a_subject_without_a_name_is_left_out():
    """An empty tag in a feed becomes a subject with neither an id nor a
    name. InvenioRDM keeps it in a draft but refuses to publish it ("An
    existing id or a free text subject must be present.")."""
    subject = _zenodo_input()
    subject.subjects = [
        {"subject": ""},
        {"subject": "   "},
        {"id": None, "subject": " Open Science "},
        {"subject": None},
    ]

    record = write_inveniordm(subject, doi_provider="external")

    assert dig(record, "metadata.subjects") == [{"subject": "Open Science"}]


def test_subfields_in_different_fields_bring_both_fields():
    """Each subfield is followed by its own field: 1710 by Computer Science,
    3309 by Social Sciences."""
    subject = _zenodo_input()
    subject.subjects = [
        {"id": "https://openalex.org/subfields/1710", "subject": "Information Systems"},
        {
            "id": "https://openalex.org/subfields/3309",
            "subject": "Library and Information Sciences",
        },
    ]

    record = write_inveniordm(subject, doi_provider="external")

    assert dig(record, "metadata.subjects") == [
        {
            "id": "https://openalex.org/subfields/1710",
            "subject": "Information Systems",
            "scheme": "Subfields",
        },
        {
            "id": "https://openalex.org/fields/17",
            "subject": "Computer Science",
            "scheme": "Fields",
        },
        {
            "id": "https://openalex.org/subfields/3309",
            "subject": "Library and Information Sciences",
            "scheme": "Subfields",
        },
        {
            "id": "https://openalex.org/fields/33",
            "subject": "Social Sciences",
            "scheme": "Fields",
        },
    ]


def _community_response(status_code, body):
    """One answer from POST /api/records/<id>/communities."""
    response = Mock(status_code=status_code, content=b"{}", text=str(body))
    response.json.return_value = body
    return response


def test_a_community_that_took_none_of_the_record_is_not_reported_as_added():
    """The endpoint answers 400 when it processed nothing at all. Answering
    the caller that the record was added is how one ends up deposited and in
    no community with nothing said about it."""
    from commonmeta.writers import inveniordm_writer as w

    body = {"errors": [{"community_id": "cid", "message": "Permission denied."}]}
    with patch.object(w, "http") as mock_http:
        mock_http.post.return_value = _community_response(400, body)
        record = w.add_record_to_community({"id": "zen-1"}, "zenodo.org", "t", "cid")

    assert record["community_status"] == "failed_add_to_community"


def test_a_community_that_took_only_some_of_the_record_says_so_with_a_200():
    """A per-community refusal comes back in an errors list, and the status is
    200 as long as anything at all was processed."""
    from commonmeta.writers import inveniordm_writer as w

    body = {"processed": [], "errors": [{"community_id": "cid", "message": "no"}]}
    with patch.object(w, "http") as mock_http:
        mock_http.post.return_value = _community_response(200, body)
        record = w.add_record_to_community({"id": "zen-1"}, "zenodo.org", "t", "cid")

    assert record["community_status"] == "failed_add_to_community"


def test_a_record_already_in_the_community_is_not_a_record_that_failed():
    """A second run of a blog asks again for every post it deposited before.
    The record is in the community, or waiting for a curator to accept it into
    one -- neither is something the run should report or retry."""
    from commonmeta.writers import inveniordm_writer as w

    already = {
        "errors": [{"message": "The record is already included in this community."}]
    }
    pending = {
        "errors": [
            {
                "message": "There is already an open inclusion request for this community."
            }
        ]
    }
    with patch.object(w, "http") as mock_http:
        mock_http.post.return_value = _community_response(400, already)
        added = w.add_record_to_community({"id": "zen-1"}, "zenodo.org", "t", "cid")
        mock_http.post.return_value = _community_response(400, pending)
        waiting = w.add_record_to_community({"id": "zen-1"}, "zenodo.org", "t", "cid")

    assert added["community_status"] == "already_added"
    assert waiting["community_status"] == "pending"


def test_a_record_asks_to_be_reviewed_where_it_cannot_include_itself():
    """Only a community's curators can include a record directly, so the flag
    changes nothing for a depositor who could not have included it anyway. It
    is left out of the payload otherwise: including directly is what an
    instance does with its own communities."""
    from commonmeta.writers import inveniordm_writer as w

    with patch.object(w, "http") as mock_http:
        mock_http.post.return_value = _community_response(200, {"processed": [{}]})
        direct = w.add_record_to_community({"id": "zen-1"}, "zenodo.org", "t", "cid")
        submitted = w.add_record_to_community(
            {"id": "zen-1"}, "zenodo.org", "t", "cid", require_review=True
        )

    assert direct["community_status"] == "added"
    assert submitted["community_status"] == "added"
    assert mock_http.post.call_args_list[0].kwargs["json"] == {
        "communities": [{"id": "cid"}]
    }
    assert mock_http.post.call_args_list[1].kwargs["json"] == {
        "communities": [{"id": "cid", "require_review": True}]
    }


def test_zenodo_says_other_for_the_identifier_schemes_only_this_instance_has():
    """guid and uuid are Rogue Scholar's additions to the core vocabulary, and
    a target refuses a whole record for a scheme it cannot resolve. The
    identifier is still deposited, under the scheme core InvenioRDM keeps for
    one it has no name for."""
    subject = _zenodo_input()

    generic = write_inveniordm(subject, profile="generic", doi_provider="external")
    rogue_scholar = write_inveniordm(subject, doi_provider="external")

    assert dig(generic, "metadata.identifiers") == [
        {"identifier": "172147764", "scheme": "other"},
        {"identifier": "pevm6-kx104", "scheme": "other"},
        {
            "identifier": "https://aarontay.substack.com/p/the-petrol-tank-for-ai-discovery",
            "scheme": "url",
        },
    ]
    # unchanged for the instance that has the scheme
    assert {"identifier": "172147764", "scheme": "guid"} in dig(
        rogue_scholar, "metadata.identifiers"
    )


def test_zenodo_still_takes_the_doi_provider_it_offers():
    """The two options are independent: Zenodo needs both."""
    inveniordm = write_inveniordm(
        _zenodo_input(), profile="generic", doi_provider="external"
    )

    assert dig(inveniordm, "pids.doi") == {
        "identifier": "10.59350/5cj54-ha154",
        "provider": "external",
    }


def test_a_blog_post_is_a_preprint_to_an_instance_with_no_blog_post_type():
    """publication-blogpost is Rogue Scholar's addition to the vocabulary.

    A stock InvenioRDM refuses the whole record for it -- Zenodo answers "400
    Invalid value publication-blogpost" -- so the generic profile says the
    nearest type every instance has.
    """
    subject = _zenodo_input()
    subject.type = "BlogPost"

    assert dig(write_inveniordm(subject), "metadata.resource_type.id") == (
        "publication-blogpost"
    )
    assert (
        dig(write_inveniordm(subject, profile="generic"), "metadata.resource_type.id")
        == "publication-preprint"
    )


def test_a_type_both_vocabularies_have_is_left_alone():
    """Only the types a stock instance lacks are translated."""
    subject = _zenodo_input()
    subject.type = "JournalArticle"

    for profile in ("rogue-scholar", "generic"):
        assert (
            dig(write_inveniordm(subject, profile=profile), "metadata.resource_type.id")
            == "publication-article"
        )


def test_an_unknown_profile_is_refused():
    """A profile the writer does not know would silently write the default."""
    with pytest.raises(ValueError, match="unknown InvenioRDM profile"):
        write_inveniordm(_zenodo_input(), profile="zenodo")


def test_zenodo_deposits_the_pdf_the_post_already_has():
    """The rendition Rogue Scholar holds is deposited as it stands.

    A record read from Rogue Scholar carries its pdf as a record file; pushing
    it on to Zenodo deposits that file rather than rendering the post again.
    """
    subject = _zenodo_input()
    record = {"doi": "10.59350/5cj54-ha154", "previous_doi": None}
    sent = {}

    def create_draft(record, host, token, output):
        sent.update(output)
        return {**record, "id": "abc12-34567"}

    with (
        patch("commonmeta.writers.inveniordm_writer.search_by_doi", return_value=None),
        patch("commonmeta.writers.inveniordm_writer.search_by_guid", return_value=None),
        patch(
            "commonmeta.writers.inveniordm_writer.create_draft_record",
            side_effect=create_draft,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.write_pdf_rendition"
        ) as mock_render,
        patch("commonmeta.writers.inveniordm_writer.http") as mock_http,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        mock_http.post.return_value = Mock(status_code=201)
        mock_http.put.return_value = Mock(status_code=200)
        result = upsert_record(
            subject,
            "zenodo.org",
            "token",
            record,
            skip_unchanged=False,
            write_pdf=True,
            doi_provider="external",
            pdf=b"%PDF-the-rendition",
            profile="generic",
        )

    assert list(sent["custom_fields"]) == ["journal:journal"]
    assert sent["files"] == {"enabled": True}
    assert dig(sent, "pids.doi.provider") == "external"
    mock_render.assert_not_called()
    assert mock_http.put.call_args.kwargs["data"] == b"%PDF-the-rendition"
    assert result["files"] == ["10.59350_5cj54-ha154.pdf"]
    assert result["status"] == "published"


def test_zenodo_update_does_not_send_back_citations_it_cannot_store():
    """keep_citations restores a field the target has no place for.

    Whatever a generic record holds under pidbox:citations was not put there
    by invenio-pidbox, and sending the field back would be refused.
    """
    subject = _zenodo_input()
    record = {"doi": "10.59350/5cj54-ha154", "previous_doi": None}
    published = {
        "id": "abc12-34567",
        "custom_fields": {
            "journal:journal": {"title": BLOG_TITLE},
            "pidbox:citations": [
                {"identifier": "10.59350/n2tya-6c468", "scheme": "doi"}
            ],
        },
    }
    sent = {}

    with (
        patch(
            "commonmeta.writers.inveniordm_writer.search_by_doi",
            return_value="abc12-34567",
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.get_published_record",
            return_value=published,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.edit_published_record",
            side_effect=lambda r, *a: r,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.update_draft_record",
            side_effect=lambda r, h, t, output: sent.update(output) or r,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        upsert_record(
            subject,
            "zenodo.org",
            "token",
            record,
            skip_unchanged=False,
            doi_provider="external",
            profile="generic",
        )

    assert list(sent["custom_fields"]) == ["journal:journal"]


def test_zenodo_leaves_alone_a_record_carrying_a_field_it_does_not_write():
    """A field the writer does not own on this target is nobody's to clear."""
    output = write_inveniordm(
        _zenodo_input(), profile="generic", doi_provider="external"
    )
    published = {
        "id": "abc12-34567",
        **output,
        "custom_fields": {
            **output["custom_fields"],
            "rs:image": "https://example.org/feature.png",
        },
    }

    assert record_matches(output, published, profile="generic")
    # the Rogue Scholar profile writes rs:image, so one it did not send is stale
    assert not record_matches(output, published)


def test_push_inveniordm_forwards_the_profile():
    """push_inveniordm passes the option down to upsert_record."""
    from commonmeta.writers import inveniordm_writer as w

    subject = _zenodo_input()
    with (
        patch.object(w, "upsert_record", return_value={}) as upsert,
        patch.object(w, "add_record_to_communities", side_effect=lambda m, h, t, r: r),
        patch.object(
            w, "update_external_services", side_effect=lambda m, h, t, r, **k: r
        ),
    ):
        w.push_inveniordm(subject, "zenodo.org", "token", profile="generic")
        w.push_inveniordm(subject, "rogue-scholar.org", "token")

    assert upsert.call_args_list[0].kwargs["profile"] == "generic"
    assert upsert.call_args_list[1].kwargs["profile"] == "rogue-scholar"


# The Zenodo records the InvenioRDM reader tests read, written back out for
# Zenodo and read again: what the reader takes from a record is what the writer
# has to be able to say for one.

ZENODO_ROUNDTRIP = [
    pytest.param(
        "https://zenodo.org/api/records/5244404",
        "JournalArticle",
        "publication-article",
        id="publication",
    ),
    pytest.param(
        "https://zenodo.org/api/records/8173303",
        "Presentation",
        "presentation",
        id="presentation",
    ),
    pytest.param(
        "https://zenodo.org/api/records/7834392",
        "Dataset",
        "dataset",
        id="dataset",
    ),
    pytest.param(
        str(Path(__file__).parent / "fixtures" / "inveniordm-software.json"),
        "Software",
        "software",
        id="software",
    ),
]

# What the payload that creates a record does not say, and the record read back
# therefore loses: files are deposited by their own calls, one at a time, and
# the entries the reader reads describe files a record already holds.
ROUNDTRIP_LOSSES = ("files",)


@pytest.mark.vcr("test_publication.yaml", "test_presentation.yaml", "test_dataset.yaml")
@pytest.mark.parametrize("string,cm_type,resource_type", ZENODO_ROUNDTRIP)
def test_zenodo_record_survives_a_roundtrip(string, cm_type, resource_type):
    """A Zenodo record written back for Zenodo reads back as the same record.

    The same records the InvenioRDM reader tests read, so a mapping the reader
    gains and the writer does not is caught here rather than on a push.
    """
    subject = Metadata(string)
    assert subject.type == cm_type

    written = json.loads(subject.write(to="inveniordm", profile="generic"))
    assert dig(written, "metadata.resource_type.id") == resource_type
    # nothing Zenodo would refuse: these records have no journal metadata
    assert written["custom_fields"] == {"journal:journal": {}}

    # The landing page is the one thing a deposit payload cannot carry -- the
    # instance assigns it on publish, and the reader takes it from
    # links.self_html -- so it is handed back the way the reader takes a url
    # for a record read from anywhere else. It is what the reader recognises
    # Zenodo by, and with it the container it gives a record there.
    back = Metadata(written, via="inveniordm", url=subject.url)

    assert back.is_valid
    before = json.loads(subject.write(to="commonmeta"))
    after = json.loads(back.write(to="commonmeta"))
    assert {k: v for k, v in before.items() if k not in ROUNDTRIP_LOSSES} == after


@pytest.mark.vcr("test_publication.yaml")
def test_a_roundtrip_leaves_behind_what_the_instance_owns():
    """The url and the files belong to the record, not to what deposits it."""
    subject = Metadata("https://zenodo.org/api/records/5244404")

    written = json.loads(subject.write(to="inveniordm", profile="generic"))
    back = Metadata(written, via="inveniordm")

    assert subject.url == "https://zenodo.org/records/5244404"
    assert back.url is None
    # the reader knows a Zenodo record by the host of its url
    assert subject.container.get("title") == "Zenodo"
    assert back.container.get("title") is None
    # deposited one at a time by upload_pdf, not described in the payload
    assert len(subject.files) == 3
    assert back.files is None


def test_additional_descriptions_are_written_with_a_type():
    """InvenioRDM requires a type on every additional description."""
    subject = _zenodo_input()
    subject.additional_descriptions = [
        {"description": "How it was done", "type": "Methods"},
        {"description": "Zusammenfassung", "type": "Summary", "language": "de"},
        {"description": "Just a note"},
    ]

    inveniordm = write_inveniordm(subject, profile="generic")

    assert dig(inveniordm, "metadata.additional_descriptions") == [
        {"description": "How it was done", "type": {"id": "methods"}},
        # InvenioRDM's vocabulary has no summary, and nothing is said about a
        # description that says nothing about itself
        {
            "description": "Zusammenfassung",
            "type": {"id": "other"},
            "lang": {"id": "deu"},
        },
        {"description": "Just a note", "type": {"id": "other"}},
    ]


def test_a_description_without_text_is_not_written():
    """InvenioRDM requires the text too, and an empty one is nothing to say."""
    subject = _zenodo_input()
    subject.additional_descriptions = [{"type": "Methods"}, {"description": ""}]

    inveniordm = write_inveniordm(subject, profile="generic")

    assert "additional_descriptions" not in inveniordm["metadata"]


# A pdf rendition of a post, the file and the record in one: the commonmeta it
# was written from travels as an attachment inside it, so the reader takes the
# metadata off the pdf and those same bytes are what gets deposited.
#
# Each of the 144 images in the rendition of https://doi.org/10.63517/kshzw-ay335
# was replaced with a 1x1 grey pixel to keep the fixture small (2.2 MB -> 144 kB).
# Nothing the reader looks at is drawn: the attachment, the XMP packet and the
# text are all as rendered.
POST_RENDITION = Path(__file__).parent / "fixtures" / "10.63517_kshzw-ay335.pdf"


@pytest.mark.vcr
def test_a_rendition_is_read_as_the_record_it_carries():
    """Nothing here is read off the page, and nothing is fetched."""
    subject = Metadata(str(POST_RENDITION))

    assert subject.via == "pdf"
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.63517/kshzw-ay335"
    assert subject.type == "BlogPost"
    assert subject.title == "InvenioRDM v14.0 released"
    assert subject.container.get("title") == "Invenio Blog"
    assert subject.relations == [
        {"id": "https://doi.org/10.63517/invenio", "type": "IsPartOf"}
    ]


@pytest.mark.vcr
def test_a_rendition_is_written_for_zenodo():
    """A post read from a pdf is written like one read from anywhere else."""
    subject = Metadata(str(POST_RENDITION))

    inveniordm = write_inveniordm(
        subject,
        profile="generic",
        doi_provider="external",
        write_pdf=True,
        pdf_supplied=True,
    )

    assert dig(inveniordm, "pids.doi") == {
        "identifier": "10.63517/kshzw-ay335",
        "provider": "external",
    }
    # Not publication-blogpost: Zenodo has no such type and refused the whole
    # record for it, which is what this profile is for.
    assert dig(inveniordm, "metadata.resource_type.id") == "publication-preprint"
    assert dig(inveniordm, "metadata.title") == "InvenioRDM v14.0 released"
    # the blog, which Zenodo can hold as a relation and not as a custom field
    assert dig(inveniordm, "metadata.related_identifiers") == [
        {
            "identifier": "10.63517/invenio",
            "scheme": "doi",
            "relation_type": {"id": "ispartof"},
        }
    ]
    assert inveniordm["custom_fields"] == {"journal:journal": {"title": "Invenio Blog"}}
    # the file the record was read from is the file it will carry
    assert inveniordm["files"] == {"enabled": True}


@pytest.mark.vcr
def test_a_rendition_is_deposited_on_zenodo():
    """Read a post from its pdf and push both to Zenodo.

    The rendition is deposited as it stands rather than rendered again: it is
    the file the metadata was read from, and it already carries that metadata
    as an attachment.
    """
    subject = Metadata(str(POST_RENDITION))
    pdf = POST_RENDITION.read_bytes()
    record = {"doi": "10.63517/kshzw-ay335", "previous_doi": None}
    sent = {}

    def create_draft(record, host, token, output):
        sent.update(output)
        return {**record, "id": "kshzw-ay335"}

    with (
        patch("commonmeta.writers.inveniordm_writer.search_by_doi", return_value=None),
        patch("commonmeta.writers.inveniordm_writer.search_by_guid", return_value=None),
        patch(
            "commonmeta.writers.inveniordm_writer.create_draft_record",
            side_effect=create_draft,
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.write_pdf_rendition"
        ) as mock_render,
        patch("commonmeta.writers.inveniordm_writer.http") as mock_http,
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record",
            side_effect=lambda r, *a: {**r, "status": "published"},
        ),
    ):
        mock_http.post.return_value = Mock(status_code=201)
        mock_http.put.return_value = Mock(status_code=200)
        result = upsert_record(
            subject,
            "zenodo.org",
            "token",
            record,
            skip_unchanged=False,
            write_pdf=True,
            doi_provider="external",
            pdf=pdf,
            profile="generic",
        )

    # registered under the name the rendition already has, uploaded whole,
    # committed, and only then published
    assert mock_http.post.call_args_list[0].kwargs["json"] == [
        {"key": "10.63517_kshzw-ay335.pdf"}
    ]
    assert mock_http.put.call_args.kwargs["data"] == pdf
    mock_render.assert_not_called()
    assert result["files"] == ["10.63517_kshzw-ay335.pdf"]
    assert result["status"] == "published"
    assert sent["files"] == {"enabled": True}
    assert list(sent["custom_fields"]) == ["journal:journal"]


def test_a_draft_that_was_not_created_is_not_published():
    """The publish replaced the reason with "Missing record id".

    create_draft_record answers a refusal with a status and no id -- Zenodo
    refusing a resource type it does not have, say -- and publishing that
    raised InvenioRDMError from the step after the one that failed, so what
    the target actually said was only in a log line. It also made a permanent
    refusal retryable.
    """
    subject = _zenodo_input()
    record = {"doi": "10.63517/kshzw-ay335", "previous_doi": None}

    with (
        patch("commonmeta.writers.inveniordm_writer.search_by_doi", return_value=None),
        patch("commonmeta.writers.inveniordm_writer.search_by_guid", return_value=None),
        patch(
            "commonmeta.writers.inveniordm_writer.create_draft_record",
            side_effect=lambda r, *a: {**r, "status": "failed_create_draft"},
        ),
        patch(
            "commonmeta.writers.inveniordm_writer.publish_draft_record"
        ) as mock_publish,
    ):
        result = upsert_record(subject, "zenodo.org", "token", record)

    mock_publish.assert_not_called()
    assert result["status"] == "failed_create_draft"
    assert not result.get("id")


def test_a_doi_linked_through_the_resolver_twice_is_stored_as_a_doi():
    """https://doi.org/https://doi.org/10.31223/X58H9G, from a Substack post,
    was stored as a url and broke the record's Crossref deposit."""
    reference = to_inveniordm_reference(
        {
            "id": "https://doi.org/https://doi.org/10.31223/X58H9G",
            "reference": "Blouin, S. (2024). Global industrial disruption.",
        }
    )

    assert reference["identifier"] == "10.31223/x58h9g"
    assert reference["scheme"] == "doi"


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        # a subfield brings the OpenAlex field it is in, and no FOS subject
        (
            {
                "id": "https://openalex.org/subfields/1710",
                "subject": "Information Systems",
            },
            [
                {
                    "id": "https://openalex.org/subfields/1710",
                    "subject": "Information Systems",
                    "scheme": "Subfields",
                },
                {
                    "id": "https://openalex.org/fields/17",
                    "subject": "Computer Science",
                    "scheme": "Fields",
                },
            ],
        ),
        # a field is not doubled
        (
            {"id": "https://openalex.org/fields/17", "subject": "Computer Science"},
            [
                {
                    "id": "https://openalex.org/fields/17",
                    "subject": "Computer Science",
                    "scheme": "Fields",
                },
            ],
        ),
        # a FOS subject of the work's own is kept
        (
            {
                "id": "http://www.oecd.org/science/inno/38235147.pdf?1.2",
                "subject": "Computer and information sciences",
            },
            [
                {
                    "id": "http://www.oecd.org/science/inno/38235147.pdf?1.2",
                    "subject": "Computer and information sciences",
                    "scheme": "FOS",
                },
            ],
        ),
    ],
)
def test_a_subfield_brings_its_openalex_field(subject, expected):
    assert to_inveniordm_subject(subject) == expected


def _cito(references, **kwargs):
    """The rs:cito of a post with these references."""
    post = {
        "id": "https://doi.org/10.59350/v7f5q-e2t67",
        "type": "BlogPost",
        "url": "https://example.org/a",
        "title": "A",
        "contributors": [
            {"type": "Person", "person": {"given_name": "A", "family_name": "B"}}
        ],
        "references": references,
    }
    subject = Metadata(post, via="commonmeta")
    return write_inveniordm(subject, **kwargs)["custom_fields"].get("rs:cito")


def test_why_a_reference_is_cited_is_a_custom_field():
    """By the identifier the reference has in the record."""
    assert _cito(
        [
            {"id": "https://doi.org/10.1234/A", "cito": ["usesMethodIn", "extends"]},
            {"id": "https://doi.org/10.1234/b"},
            {"id": "https://example.org/c", "cito": ["cites"]},
            {"unstructured": "no identifier", "cito": ["cites"]},
            {"id": "https://doi.org/10.1234/a", "cito": ["extends", "credits"]},
        ]
    ) == [
        {
            "identifier": "10.1234/a",
            "scheme": "doi",
            "cito": ["usesMethodIn", "extends", "credits"],
        },
        {"identifier": "https://example.org/c", "scheme": "url", "cito": ["cites"]},
    ]


def test_a_record_without_citation_intent_has_no_field_for_it():
    assert _cito([{"id": "https://doi.org/10.1234/a"}]) is None
    # nor has a plain InvenioRDM, which would refuse the record
    given = [{"id": "https://doi.org/10.1234/a", "cito": ["cites"]}]
    assert _cito(given, profile="generic") is None


def test_citation_intent_no_longer_given_is_cleared():
    """An update that sends none has to be written, not taken for unchanged."""
    assert "rs:cito" in custom_fields_written()
    assert "rs:cito" not in custom_fields_written("generic")
