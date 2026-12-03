# pylint: disable=invalid-name,too-many-lines
"""Crossref reader tests"""

import re
from os import path

import pytest

from commonmeta import Metadata, MetadataList
from commonmeta.readers.crossref_reader import (
    get_crossref,
    get_crossref_list,
    get_random_crossref_id,
    get_reference,
    read_crossref,
)


def vcr_config():
    return {"record_mode": "new_episodes"}


@pytest.mark.vcr
def test_doi_with_data_citation():
    "DOI with data citation"
    string = "10.7554/elife.01567"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.7554/elife.01567"
    assert subject.type == "JournalArticle"
    assert subject.url == "https://elifesciences.org/articles/01567"
    assert (
        subject.title
        == "Automated quantitative histology reveals vascular morphodynamics during Arabidopsis hypocotyl secondary growth"
    )
    assert len(subject.contributors) == 5
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "given_name": "Martial",
            "family_name": "Sankar",
            "affiliations": [
                {
                    "name": "Department of Plant Molecular Biology, University of Lausanne, Lausanne, Switzerland"
                }
            ],
        },
        "roles": ["Author"],
    }
    assert subject.license == {
        "id": "CC-BY-3.0",
        "title": "Creative Commons Attribution 3.0 Unported",
        "url": "https://creativecommons.org/licenses/by/3.0/legalcode",
    }

    assert subject.date_published == "2014-02-11"
    assert subject.publisher == {
        "name": "eLife Sciences Publications, Ltd",
    }
    assert len(subject.references) == 27
    assert subject.references[0] == {
        "key": "bib1",
        "id": "https://doi.org/10.1038/nature02100",
        "reference": "APL regulates vascular tissue identity in Arabidopsis",
        "publication_year": "2003",
        "volume": "426",
        "first_page": "181",
        "asserted_by": "Publisher",
    }
    assert subject.relations == [
        {"type": "IsSupplementedBy", "id": "https://doi.org/10.5061/dryad.b835k"},
        # {"type": "HasReview", "id": "https://doi.org/10.7554/elife.01567.017"},
        # {"type": "HasReview", "id": "https://doi.org/10.7554/elife.01567.016"},
        {"type": "IsPartOf", "id": "http://issn.org/resource/ISSN/2050-084X"},
    ]
    assert subject.funding_references == [
        {"funder_name": "SystemsX"},
        {"funder_name": "EMBO longterm post-doctoral fellowships"},
        {"funder_name": "Marie Heim-Voegtlin"},
        {
            "funder_id": "https://ror.org/019whta54",
            "funder_name": "University of Lausanne",
        },
        {"funder_id": "https://ror.org/04wfr2810", "funder_name": "EMBO"},
        {
            "funder_id": "https://ror.org/00yjd3n13",
            "funder_name": "Swiss National Science Foundation",
        },
    ]
    assert subject.container == {
        "identifiers": [{"identifier": "2050-084X", "identifier_type": "ISSN"}],
        "title": "eLife",
        "type": "Journal",
        "volume": "3",
    }
    assert subject.description.startswith(
        "Among various advantages, their small size makes"
    )
    assert subject.subjects is None
    assert subject.language == "en"
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert len(subject.files) == 2
    assert subject.files[0] == {
        "url": "https://cdn.elifesciences.org/articles/01567/elife-01567-v1.pdf",
        "mime_type": "application/pdf",
    }


@pytest.mark.vcr
def test_journal_article():
    "journal article"
    string = "10.1371/journal.pone.0000030"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1371/journal.pone.0000030"
    assert subject.type == "JournalArticle"
    assert subject.url == "https://dx.plos.org/10.1371/journal.pone.0000030"
    assert (
        subject.title
        == "Triose Phosphate Isomerase Deficiency Is Caused by Altered Dimerization–Not Catalytic Inactivity–of the Mutant Enzymes"
    )
    assert len(subject.contributors) == 6
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Markus", "family_name": "Ralser"},
        "roles": ["Author"],
    }
    assert subject.contributors[5] == {
        "type": "Person",
        "person": {"given_name": "Guilhem", "family_name": "Janbon"},
        "roles": ["Editor"],
    }

    assert subject.license == {
        "id": "CC-BY-4.0",
        "title": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/legalcode",
    }
    assert subject.date_published == "2006-12-20"
    assert subject.publisher == {
        "name": "Public Library of Science (PLoS)",
    }
    assert len(subject.references) == 73
    assert subject.references[-1] == {
        "key": "ref73",
        "id": "https://doi.org/10.1056/nejm199109123251104",
        "reference": "Efficacy of statewide neonatal screening for cystic fibrosis by assay of trypsinogen concentrations.",
        "publication_year": "1991",
        "volume": "325",
        "first_page": "769",
        "asserted_by": "Crossref",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [{"identifier": "1932-6203", "identifier_type": "ISSN"}],
        "title": "PLoS ONE",
        "type": "Journal",
        "issue": "1",
        "volume": "1",
        "first_page": "e30",
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_journal_article_with_funding():
    "journal article with funding"
    string = "10.3389/fpls.2019.00816"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.3389/fpls.2019.00816"
    assert subject.type == "JournalArticle"
    assert (
        subject.url
        == "https://www.frontiersin.org/article/10.3389/fpls.2019.00816/full"
    )
    assert (
        subject.title
        == "Transcriptional Modulation of Polyamine Metabolism in Fruit Species Under Abiotic and Biotic Stress"
    )
    assert len(subject.contributors) == 4
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Ana Margarida", "family_name": "Fortes"},
        "roles": ["Author"],
    }
    assert subject.license == {
        "id": "CC-BY-4.0",
        "title": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/legalcode",
    }
    assert subject.date_published == "2019-07-02"
    assert subject.publisher == {
        "name": "Frontiers Media SA",
    }
    assert len(subject.references) == 70
    assert subject.references[-1] == {
        "key": "ref70",
        "id": "https://doi.org/10.17660/actahortic.2004.632.41",
        "reference": "Effects of polyamines and salicylic acid on postharvest storage of “Ponkan” mandarin",
        "publication_year": "2004",
        "volume": "632",
        "first_page": "317",
        "asserted_by": "Publisher",
    }
    assert subject.funding_references == [
        {
            "funder_name": "COST (European Cooperation in Science and Technology)",
            "grant_number": "CA17111",
        }
    ]
    assert subject.container == {
        "identifiers": [{"identifier": "1664-462X", "identifier_type": "ISSN"}],
        "title": "Frontiers in Plant Science",
        "type": "Journal",
        "volume": "10",
    }
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_journal_article_original_language():
    "journal article with original language"
    string = "https://doi.org/10.7600/jspfsm.56.60"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.7600/jspfsm.56.60"
    assert subject.type == "JournalArticle"
    assert (
        subject.url
        == "https://www.jstage.jst.go.jp/article/jspfsm/56/1/56_1_60/_article/-char/ja/"
    )
    assert subject.title is None
    assert subject.contributors is None
    assert subject.license is None
    assert subject.date_published == "2007"
    assert subject.publisher == {
        "name": "The Japanese Society of Physical Fitness and Sports Medicine",
    }
    assert len(subject.references) == 7
    assert subject.references[-1] == {
        "key": "7",
        "id": "https://doi.org/10.1161/01.cir.95.6.1686",
        "reference": "Cheitlin MD et al. Circulation 95 : 1686-1744, 1997",
        "asserted_by": "Crossref",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [{"identifier": "1881-4751", "identifier_type": "ISSN"}],
        "title": "Japanese Journal of Physical Fitness and Sports Medicine",
        "type": "Journal",
        "issue": "1",
        "volume": "56",
        "first_page": "60",
        "last_page": "60",
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_journal_article_with_rdf_for_container():
    "journal article with RDF for container"
    string = "https://doi.org/10.1163/1937240X-00002096"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1163/1937240x-00002096"
    assert subject.type == "JournalArticle"
    assert (
        subject.url
        == "https://academic.oup.com/jcb/article-lookup/doi/10.1163/1937240X-00002096"
    )
    assert (
        subject.title
        == "Global distribution of Fabaeformiscandona subacuta: an exotic invasive Ostracoda on the Iberian Peninsula?"
    )
    assert len(subject.contributors) == 8
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Andreu", "family_name": "Escriv\u00e0"},
        "roles": ["Author"],
    }
    assert subject.license is None
    assert subject.date_published == "2012-01-01"
    assert subject.publisher == {
        "name": "Oxford University Press (OUP)",
    }
    assert len(subject.references) == 111
    assert subject.references[-1] == {
        "key": "bibr111",
        "reference": "Ostracod assemblages of the freshened part of Amursky Bay and lower reaches of Razdolnaya River (Sea of Japan)",
        "publication_year": "2008",
        "volume": "Vol. 1",
        "first_page": "156",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [{"identifier": "1937-240X", "identifier_type": "ISSN"}],
        "title": "Journal of Crustacean Biology",
        "type": "Journal",
        "issue": "6",
        "volume": "32",
        "first_page": "949",
        "last_page": "961",
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_book_chapter_with_rdf_for_container():
    "book chapter with RDF for container"
    string = "https://doi.org/10.1007/978-3-642-33191-6_49"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1007/978-3-642-33191-6_49"
    assert subject.type == "BookChapter"
    assert subject.url == "http://link.springer.com/10.1007/978-3-642-33191-6_49"
    assert subject.title == "Human Body Orientation Estimation in Multiview Scenarios"
    assert len(subject.contributors) == 3
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Lili", "family_name": "Chen"},
        "roles": ["Author"],
    }
    assert subject.license is None
    assert subject.date_published == "2012"
    assert subject.publisher == {"name": "Springer Berlin Heidelberg"}
    assert len(subject.references) == 11
    assert subject.references[-1] == {
        "key": "49_CR11",
        "reference": "Griesser, A., Roeck, D.S., Neubeck, A., Van Gool, L.: Gpu-based foreground-background segmentation using an extended colinearity criterion. In: Proc. of Vison, Modeling, and Visualization (VMV), pp. 319–326 (2005)",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [{"identifier": "1611-3349", "identifier_type": "ISSN"}],
        "title": "Lecture Notes in Computer Science",
        "type": "Book",
        "first_page": "499",
        "last_page": "508",
    }
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_posted_content():
    "posted content"
    string = "https://doi.org/10.1101/097196"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1101/097196"
    assert subject.type == "Preprint"
    assert subject.additional_type == "preprint"
    assert subject.url == "http://biorxiv.org/lookup/doi/10.1101/097196"
    assert subject.title == "A Data Citation Roadmap for Scholarly Data Repositories"
    assert len(subject.contributors) == 11
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "id": "https://orcid.org/0000-0003-1419-2405",
            "given_name": "Martin",
            "family_name": "Fenner",
            "asserted_by": "Publisher",
        },
        "roles": ["Author"],
    }
    assert subject.license == {
        "id": "CC-BY-4.0",
        "title": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/legalcode",
    }
    assert subject.date_published == "2016-12-28"
    assert subject.publisher == {
        "name": "openRxiv",
    }
    assert len(subject.references) == 26
    assert subject.references[0] == {
        "key": "2024080313022960000_097196v2.1",
        "reference": "An introduction to the joint principles for data citation",
        "publication_year": "2015",
        "volume": "41",
        "issue": "3",
        "first_page": "43",
    }
    assert subject.relations is None
    assert subject.funding_references is None
    assert subject.container == {
        "type": "Periodical",
        "title": "Scientific Communication and Education",
    }
    assert subject.subjects is None
    assert subject.description.startswith(
        "Abstract This article presents a practical roadmap for scholarly data repositories"
    )
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_blog_post():
    "blog post"
    string = "https://doi.org/10.53731/ybhah-9jy85"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.53731/ybhah-9jy85"
    assert subject.type == "BlogPost"
    assert (
        subject.url
        == "https://blog.front-matter.de/posts/the-rise-of-the-science-newsletter/"
    )
    assert subject.title == "The rise of the (science) newsletter"
    assert len(subject.contributors) == 1
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "id": "https://orcid.org/0000-0003-1419-2405",
            "given_name": "Martin",
            "family_name": "Fenner",
            "asserted_by": "Publisher",
        },
        "roles": ["Author"],
    }
    assert subject.license == {
        "id": "CC-BY-4.0",
        "title": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/legalcode",
    }
    assert subject.date_published == "2023-10-04"
    assert subject.publisher == {"name": "Front Matter"}
    assert len(subject.references) == 3
    assert subject.references[0] == {
        "id": "https://doi.org/10.1038/d41586-023-02554-0",
        "key": "ref1",
        "reference": "Vidal Valero, M. (2023). Thousands of scientists are cutting back on Twitter, seeding angst and uncertainty. <i>Nature</i>, <i>620</i>(7974), 482–484.",
        "asserted_by": "Publisher",
    }
    assert subject.relations == [
        {"type": "IsVersionOf", "id": "https://doi.org/10.53731/q5ges-cp507"},
        {"id": "http://issn.org/resource/ISSN/2749-9952", "type": "IsPartOf"},
    ]
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [{"identifier": "2749-9952", "identifier_type": "ISSN"}],
        "title": "Front Matter",
        "type": "Blog",
    }
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description.startswith(
        "Newsletters have been around forever, but their popularity has significantly increased in the past few years"
    )
    assert subject.version == "v1"
    assert subject.provider == "Crossref"


@pytest.mark.vcr
def test_peer_review():
    "peer review"
    string = "10.7554/elife.55167.sa2"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.7554/elife.55167.sa2"
    assert subject.type == "PeerReview"
    assert subject.url == "https://elifesciences.org/articles/55167v1/peer-reviews"
    assert (
        subject.title
        == "Author response: SpikeForest, reproducible web-facing ground-truth validation of automated neural spike sorters"
    )
    assert len(subject.contributors) == 8
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "id": "https://orcid.org/0000-0002-5286-4375",
            "given_name": "Jeremy",
            "family_name": "Magland",
            "affiliations": [
                {"name": "Center for Computational Mathematics, Flatiron Institute"}
            ],
            "asserted_by": "Contributor",
        },
        "roles": ["Author"],
    }
    assert subject.identifiers is None
    assert subject.license == {
        "id": "CC-BY-4.0",
        "title": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/legalcode",
    }
    assert subject.date_published == "2020-04-29"
    assert subject.publisher == {
        "name": "eLife Sciences Publications, Ltd",
    }
    assert subject.references is None
    assert subject.relations == [
        {"id": "https://doi.org/10.7554/elife.55167", "type": "IsReviewOf"}
    ]
    assert subject.funding_references is None
    assert subject.container is None
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_dissertation():
    "dissertation"
    string = "10.14264/uql.2020.791"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.14264/uql.2020.791"
    assert subject.type == "Dissertation"
    assert subject.url == "http://espace.library.uq.edu.au/view/UQ:23a1e74"
    assert (
        subject.title
        == "School truancy and financial independence during emerging adulthood: a longitudinal analysis of receipt of and reliance on cash transfers"
    )
    assert len(subject.contributors) == 1
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "id": "https://orcid.org/0000-0003-3086-4443",
            "given_name": "Patricia Maree",
            "family_name": "Collingwood",
            "asserted_by": "Contributor",
        },
        "roles": ["Author"],
    }
    assert subject.license is None
    assert subject.date_published == "2020-06-08T05:08:58Z"
    assert subject.publisher == {
        "name": "University of Queensland Library",
    }
    assert subject.references is None
    assert subject.funding_references is None
    assert subject.container == {"title": "The University of Queensland"}
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_doi_with_sici():
    "doi with sici"
    string = "10.1890/0012-9658(2006)87[2832:tiopma]2.0.co;2"
    subject = Metadata(string)
    assert subject.is_valid
    assert (
        subject.id == "https://doi.org/10.1890/0012-9658(2006)87[2832:tiopma]2.0.co;2"
    )
    assert subject.type == "JournalArticle"
    assert (
        subject.url
        == "http://doi.wiley.com/10.1890/0012-9658(2006)87[2832:TIOPMA]2.0.CO;2"
    )
    assert (
        subject.title
        == "THE IMPACT OF PARASITE MANIPULATION AND PREDATOR FORAGING BEHAVIOR ON PREDATOR–PREY COMMUNITIES"
    )
    assert len(subject.contributors) == 2
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "A.", "family_name": "Fenton"},
        "roles": ["Author"],
    }
    assert subject.license == {"url": "https://doi.wiley.com/10.1002/tdm_license_1.1"}
    assert subject.date_published == "2006-11"
    assert subject.publisher == {"name": "Wiley"}
    assert len(subject.references) == 39
    assert subject.references[-1] == {
        "key": "i0012-9658-87-11-2832-ydenberg1",
        "reference": "R. C. Ydenberg, 1998 .Behavioral decisions about foraging and predator avoidance .Pages343 -378\n                      in\n                      R. Dukas, editorCognitive ecology: the evolutionary ecology of information processing and decision making University of Chicago Press, Chicago, Illinois, USA.",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "first_page": "2832",
        "identifiers": [{"identifier": "0012-9658", "identifier_type": "ISSN"}],
        "issue": "11",
        "last_page": "2841",
        "title": "Ecology",
        "type": "Journal",
        "volume": "87",
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_doi_with_orcid():
    "doi_with_orcid"
    string = "10.1155/2012/291294"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1155/2012/291294"
    assert subject.type == "JournalArticle"
    assert subject.url == "http://www.hindawi.com/journals/pm/2012/291294/"
    assert (
        subject.title
        == "Delineating a Retesting Zone Using Receiver Operating Characteristic Analysis on Serial QuantiFERON Tuberculosis Test Results in US Healthcare Workers"
    )
    assert len(subject.contributors) == 7
    assert subject.contributors[2] == {
        "type": "Person",
        "person": {
            "id": "https://orcid.org/0000-0003-2043-4925",
            "given_name": "Beatriz",
            "family_name": "Hernandez",
            "affiliations": [
                {
                    "name": "War Related Illness and Injury Study Center (WRIISC) and Mental Illness Research Education and Clinical Center (MIRECC), Department of Veterans Affairs, Palo Alto, CA 94304, USA"
                },
                {
                    "name": "Department of Psychiatry and Behavioral Sciences, Stanford University School of Medicine, Stanford, CA 94304, USA"
                },
            ],
            "asserted_by": "Contributor",
        },
        "roles": ["Author"],
    }
    assert subject.license == {
        "id": "CC-BY-3.0",
        "title": "Creative Commons Attribution 3.0 Unported",
        "url": "https://creativecommons.org/licenses/by/3.0/legalcode",
    }
    assert subject.date_published == "2012"
    assert subject.publisher == {"name": "Wiley"}
    assert len(subject.references) == 27
    assert subject.references[-1] == {
        "key": "30",
        "id": "https://doi.org/10.1378/chest.12-0045",
        "asserted_by": "Publisher",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [{"identifier": "2090-1844", "identifier_type": "ISSN"}],
        "title": "Pulmonary Medicine",
        "type": "Journal",
        "volume": "2012",
        "first_page": "1",
        "last_page": "7",
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert (
        subject.description
        == "Objective. To find a statistically significant separation point for the QuantiFERON Gold In-Tube (QFT) interferon gamma release assay that could define an optimal “retesting zone” for use in serially tested low-risk populations who have test “reversions” from initially positive to subsequently negative results.Method. Using receiver operating characteristic analysis (ROC) to analyze retrospective data collected from 3 major hospitals, we searched for predictors of reversion until statistically significant separation points were revealed. A confirmatory regression analysis was performed on an additional sample.Results. In 575 initially positive US healthcare workers (HCWs), 300 (52.2%) had reversions, while 275 (47.8%) had two sequential positive tests. The most statistically significant (Kappa = 0.48, chi-square = 131.0,P&lt;0.001) separation point identified by the ROC for predicting reversion was the tuberculosis antigen minus-nil (TBag-nil) value at 1.11 International Units per milliliter (IU/mL). The second separation point was found at TBag-nil at 0.72 IU/mL (Kappa = 0.16, chi-square = 8.2,P&lt;0.01). The model was validated by the regression analysis of 287 HCWs.Conclusion. Reversion likelihood increases as the TBag-nil approaches the manufacturer's cut-point of 0.35 IU/mL. The most statistically significant separation point between those who test repeatedly positive and those who revert is 1.11 IU/mL. Clinicians should retest low-risk individuals with initial QFT results &lt; 1.11 IU/mL."
    )
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert len(subject.files) == 2
    assert subject.files[0] == {
        "url": "http://downloads.hindawi.com/journals/pm/2012/291294.pdf",
        "mime_type": "application/pdf",
    }


@pytest.mark.vcr
def test_date_in_future():
    "date_in_future"
    string = "10.1016/j.ejphar.2015.03.018"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1016/j.ejphar.2015.03.018"
    assert subject.type == "JournalArticle"
    assert (
        subject.url == "https://linkinghub.elsevier.com/retrieve/pii/S0014299915002332"
    )
    assert (
        subject.title
        == "Paving the path to HIV neurotherapy: Predicting SIV CNS disease"
    )
    assert len(subject.contributors) == 10
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Sarah E.", "family_name": "Beck"},
        "roles": ["Author"],
    }
    assert subject.license == {"url": "https://www.elsevier.com/tdm/userlicense/1.0"}
    assert subject.date_published == "2015-07"
    assert subject.publisher == {"name": "Elsevier BV"}
    assert len(subject.references) == 98
    assert subject.references[-1] == {
        "key": "10.1016/j.ejphar.2015.03.018_bib94",
        "id": "https://doi.org/10.1111/hiv.12134",
        "reference": "Immune activation despite suppressive highly active antiretroviral therapy is associated with higher risk of viral blips in HIV-1-infected individuals",
        "publication_year": "2014",
        "volume": "15",
        "first_page": "449",
        "asserted_by": "Crossref",
    }
    assert subject.relations == [
        {"id": "http://issn.org/resource/ISSN/0014-2999", "type": "IsPartOf"},
    ]
    assert subject.funding_references == [
        {"funder_name": "NIH", "grant_number": "R01 NS089482"},
        {"funder_name": "NIH", "grant_number": "R01 NS077869"},
        {"funder_name": "NIH", "grant_number": "P01 MH070306"},
        {"funder_name": "NIH", "grant_number": "P40 OD013117"},
        {"funder_name": "NIH", "grant_number": "T32 OD011089"},
    ]
    assert subject.container == {
        "identifiers": [{"identifier": "0014-2999", "identifier_type": "ISSN"}],
        "title": "European Journal of Pharmacology",
        "type": "Journal",
        "volume": "759",
        "first_page": "303",
        "last_page": "312",
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert len(subject.files) == 2
    assert subject.files[0] == {
        "url": "https://api.elsevier.com/content/article/PII:S0014299915002332?httpAccept=text/xml",
        "mime_type": "text/xml",
    }


@pytest.mark.vcr
def test_vor_with_url():
    "vor_with_url"
    string = "10.1038/hdy.2013.26"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1038/hdy.2013.26"
    assert subject.type == "JournalArticle"
    assert subject.url == "https://www.nature.com/articles/hdy201326"
    assert (
        subject.title
        == "Albinism in phylogenetically and geographically distinct populations of Astyanax cavefish arises through the same loss-of-function Oca2 allele"
    )
    assert len(subject.contributors) == 2
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "J B", "family_name": "Gross"},
        "roles": ["Author"],
    }
    assert subject.license == {"url": "https://www.springer.com/tdm"}
    assert subject.date_published == "2013-04-10"
    assert subject.publisher == {"name": "Springer Science and Business Media LLC"}
    assert len(subject.references) == 41
    assert subject.references[-1] == {
        "key": "BFhdy201326_CR41",
        "id": "https://doi.org/10.1111/j.1095-8312.2003.00230.x",
        "publication_year": "2003",
        "volume": "80",
        "first_page": "545",
        "reference": "Wilkens H, Strecker U . (2003). Convergent evolution of the "
        "cavefish Astyanax (Characidae: Teleostei): Genetic evidence "
        "from reduced eye-size and pigmentation. Biol J Linn Soc 80: "
        "545–554.",
        "asserted_by": "Publisher",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [{"identifier": "1365-2540", "identifier_type": "ISSN"}],
        "title": "Heredity",
        "type": "Journal",
        "volume": "111",
        "issue": "2",
        "first_page": "122",
        "last_page": "130",
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert len(subject.files) == 2
    assert subject.files[0] == {
        "url": "http://www.nature.com/articles/hdy201326.pdf",
        "mime_type": "application/pdf",
    }


@pytest.mark.vcr
def test_dataset():
    "dataset the agency lookup names DataCite for, read from Crossref"
    # DataCite has no record of it (404), Crossref still has one
    string = "10.2210/pdb4hhb/pdb"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.2210/pdb4hhb/pdb"
    assert subject.type == "Dataset"
    assert subject.url == "https://www.wwpdb.org/pdb?id=pdb_00004hhb"
    assert (
        subject.title
        == "THE CRYSTAL STRUCTURE OF HUMAN DEOXYHAEMOGLOBIN AT 1.74 ANGSTROMS RESOLUTION"
    )
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "G.", "family_name": "Fermi"},
        "roles": ["Author"],
    }
    assert subject.license is None
    assert subject.date_published == "1984"
    assert subject.publisher == {"name": "Worldwide Protein Data Bank"}
    assert subject.references is None
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [
            {
                "identifier": "ryng.eocfuh",
                "identifier_type": "DataCite",
            },
        ],
    }
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description == "EXPERIMENTAL"
    assert subject.version == "4.3"
    assert subject.provider == "DataCite"
    assert subject.files is None


@pytest.mark.vcr
def test_component():
    "component"
    string = "10.1371/journal.pmed.0030277.g001"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1371/journal.pmed.0030277.g001"
    assert subject.type == "Component"
    assert subject.url == "https://dx.plos.org/10.1371/journal.pmed.0030277.g001"
    assert subject.title is None
    assert subject.contributors is None
    assert subject.license is None
    assert subject.date_published == "2015-10-20T16:01:19Z"
    assert subject.publisher == {"name": "Public Library of Science (PLoS)"}
    assert subject.references is None
    assert subject.funding_references is None
    assert subject.container is None
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_dataset_usda():
    "dataset usda"
    string = "10.2737/RDS-2018-0001"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.2737/rds-2018-0001"
    assert subject.type == "Dataset"
    assert subject.url == "https://www.fs.usda.gov/rds/archive/Catalog/RDS-2018-0001"
    assert subject.title == "Fledging times of grassland birds"
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "id": "https://orcid.org/0000-0003-2583-1778",
            "given_name": "Christine A.",
            "family_name": "Ribic",
            "affiliations": [{"name": "U.S. Geological Survey"}],
            "asserted_by": "Contributor",
        },
        "roles": ["Author"],
    }
    assert subject.license is None
    assert subject.date_published == "2017-08-09T19:44:20Z"
    assert subject.publisher == {"name": "Forest Service Research Data Archive"}
    assert len(subject.references) == 6
    assert subject.references[-1] == {
        "key": "ref6",
        "id": "https://doi.org/10.1674/0003-0031-178.1.47",
        "asserted_by": "Publisher",
    }
    assert subject.funding_references == [{"funder_name": "U.S. Forest Service"}]
    assert subject.container == {
        "title": "Forest Service Research Data Archive",
        "type": "DataRepository",
    }
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"


def test_crossref_json():
    """crossref.json"""
    string = path.join(path.dirname(__file__), "fixtures", "crossref.json")
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.7554/elife.01567"
    assert len(subject.files) == 2
    assert subject.files[0] == {
        "mime_type": "application/pdf",
        "url": "https://cdn.elifesciences.org/articles/01567/elife-01567-v1.pdf",
    }


@pytest.mark.vcr
def test_book_chapter():
    "book chapter"
    string = "10.1007/978-3-662-46370-3_13"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1007/978-3-662-46370-3_13"
    assert subject.type == "BookChapter"
    assert subject.url == "https://link.springer.com/10.1007/978-3-662-46370-3_13"
    assert subject.title == "Clinical Symptoms and Physical Examinations"
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Ronald L.", "family_name": "Diercks"},
        "roles": ["Author"],
    }
    assert subject.license == {
        "url": "https://www.springernature.com/gp/researchers/text-and-data-mining"
    }
    assert subject.date_published == "2015"
    assert subject.publisher == {"name": "Springer Berlin Heidelberg"}
    assert len(subject.references) == 22
    assert subject.references[0] == {
        "key": "13_CR1",
        "id": "https://doi.org/10.1007/s00256-012-1391-8",
        "publication_year": "2012",
        "volume": "41",
        "issue": "10",
        "first_page": "1301",
        "reference": "Ahn KS, Kang CH, Oh YW, Jeong WK. Correlation between "
        "magnetic resonance imaging and clinical impairment in "
        "patients with adhesive capsulitis. Skeletal Radiol. "
        "2012;41(10):1301–8.",
        "asserted_by": "Publisher",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "type": "Book",
        "identifiers": [{"identifier": "9783662463703", "identifier_type": "ISBN"}],
        "title": "Shoulder Stiffness",
        "first_page": "155",
        "last_page": "158",
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_another_book_chapter():
    "another book chapter"
    string = "10.1007/978-3-319-75889-3_1"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1007/978-3-319-75889-3_1"
    assert subject.type == "BookChapter"
    assert subject.url == "http://link.springer.com/10.1007/978-3-319-75889-3_1"
    assert subject.title == "Climate Change and Increasing Risk of Extreme Heat"
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Hunter M.", "family_name": "Jones"},
        "roles": ["Author"],
    }
    assert subject.license == {"url": "https://www.springer.com/tdm"}
    assert subject.date_published == "2018"
    assert subject.publisher == {"name": "Springer International Publishing"}
    assert len(subject.references) == 44
    assert subject.references[0] == {
        "key": "1_CR1",
        "reference": "Associated Press First heat, now fog dogging Olympic event planning in Sochi (2014) The National [Internet]. 2014 Feb 17; Available from: https://www.thenational.ae/sport/first-heat-now-fog-dogging-olympic-event-planning-in-sochi-1.280874",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "type": "Book",
        "title": "SpringerBriefs in Medical Earth Sciences",
        "identifiers": [{"identifier": "2523-3629", "identifier_type": "ISSN"}],
        "first_page": "1",
        "last_page": "13",
    }
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_yet_another_book_chapter():
    "yet another book chapter"
    string = "https://doi.org/10.4018/978-1-4666-1891-6.ch004"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.4018/978-1-4666-1891-6.ch004"
    assert subject.type == "BookChapter"
    assert (
        subject.url
        == "http://services.igi-global.com/resolvedoi/resolve.aspx?doi=10.4018/978-1-4666-1891-6.ch004"
    )
    assert (
        subject.title
        == "Unsupervised and Supervised Image Segmentation Using Graph Partitioning"
    )
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "given_name": "Charles-Edmond",
            "family_name": "Bichot",
            "affiliations": [{"name": "Universit\u00e9 de Lyon, France"}],
        },
        "roles": ["Author"],
    }
    assert subject.license is None
    assert subject.date_published == "2012-08-08T16:54:07Z"
    assert subject.publisher == {"name": "IGI Global"}
    assert len(subject.references) == 33
    assert subject.funding_references is None
    assert subject.container == {
        "type": "Book",
        "title": "Graph-Based Methods in Computer Vision",
        "identifiers": [{"identifier": "9781466618923", "identifier_type": "ISBN"}],
        "first_page": "72",
        "last_page": "94",
    }
    assert subject.subjects is None
    assert subject.language is None
    assert (
        subject.description
        == "Image segmentation is an important research area in computer vision and its applications in different disciplines, such as medicine, are of great importance. It is often one of the very first steps of computer vision or pattern recognition methods. This is because segmentation helps to locate objects and boundaries into images. The objective of segmenting an image is to partition it into disjoint and homogeneous sets of pixels. When segmenting an image it is natural to try to use graph partitioning, because segmentation and partitioning share the same high-level objective, to partition a set into disjoints subsets. However, when using graph partitioning for segmenting an image, several big questions remain: What is the best way to convert an image into a graph? Or to convert image segmentation objectives into graph partitioning objectives (not to mention what are image segmentation objectives)? What are the best graph partitioning methods and algorithms for segmenting an image? In this chapter, the author tries to answer these questions, both for unsupervised and supervised image segmentation approach, by presenting methods and algorithms and by comparing them."
    )
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_missing_contributor():
    "missing contributor"
    string = "https://doi.org/10.3390/publications6020015"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.3390/publications6020015"
    assert subject.type == "JournalArticle"
    assert subject.url == "https://www.mdpi.com/2304-6775/6/2/15"
    assert (
        subject.title
        == "Converting the Literature of a Scientific Field to Open Access through Global Collaboration: The Experience of SCOAP3 in Particle Physics"
    )
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "id": "https://orcid.org/0000-0002-3836-8885",
            "given_name": "Alexander",
            "family_name": "Kohls",
            "affiliations": [{"name": "CERN, CH-1211 Geneva 23, Switzerland"}],
            "asserted_by": "Publisher",
        },
        "roles": ["Author"],
    }
    assert subject.license == {
        "id": "CC-BY-4.0",
        "title": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/legalcode",
    }
    assert subject.date_published == "2018-04-09"
    assert subject.publisher == {"name": "MDPI AG"}
    assert len(subject.references) == 23
    assert subject.references[-1] == {
        "key": "ref_23",
        "reference": "(2018, February 20). SCOAP3 News: APS Joins SCOAP3. Available online: http://www.webcitation.org/6xNFQb5iD.",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "type": "Journal",
        "title": "Publications",
        "first_page": "15",
        "issue": "2",
        "volume": "6",
        "identifiers": [{"identifier": "2304-6775", "identifier_type": "ISSN"}],
    }
    assert subject.subjects is None
    assert subject.language == "en"
    assert (
        subject.description
        == "Gigantic particle accelerators, incredibly complex detectors, an antimatter factory and the discovery of the Higgs boson—this is part of what makes CERN famous. Only a few know that CERN also hosts the world largest Open Access initiative: SCOAP3. The Sponsoring Consortium for Open Access Publishing in Particle Physics started operation in 2014 and has since supported the publication of 20,000 Open Access articles in the field of particle physics, at no direct cost, nor burden, for individual authors worldwide. SCOAP3 is made possible by a 3000-institute strong partnership, where libraries re-direct funds previously used for subscriptions to ‘flip’ articles to ‘Gold Open Access’. With its recent expansion, the initiative now covers about 90% of the journal literature of the field. This article describes the economic principles of SCOAP3, the collaborative approach of the partnership, and finally summarizes financial results after four years of successful operation."
    )
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_missing_contributor_name():
    "missing contributor name"
    string = "https://doi.org/10.14264/3e10f66"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.14264/3e10f66"
    assert subject.type == "Dissertation"
    assert subject.url == "https://espace.library.uq.edu.au/view/UQ:3e10f66"
    assert (
        subject.title
        == "A computational impact analysis approach leveraging non-conforming spatial, temporal and methodological discretisations"
    )
    assert len(subject.contributors) == 1
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "id": "https://orcid.org/0000-0001-5777-3141",
            "given_name": "Peter",
            "family_name": "Wilson",
            "asserted_by": "Contributor",
        },
        "roles": ["Author"],
    }
    assert subject.license is None
    assert subject.date_published == "2022-12-21T04:12:27Z"
    assert subject.publisher == {"name": "University of Queensland Library"}


@pytest.mark.vcr
def test_too_many_contributor_names():
    "too many contributor names"
    string = "https://doi.org/10.3934/nhm.2009.4.249"
    subject = Metadata(string)
    # assert subject.is_valid
    assert subject.id == "https://doi.org/10.3934/nhm.2009.4.249"
    assert subject.type == "JournalArticle"
    assert subject.url == "http://aimsciences.org//article/doi/10.3934/nhm.2009.4.249"
    assert (
        subject.title
        == "A Hamiltonian perspective to the stabilization of systems of two conservation laws"
    )
    assert len(subject.contributors) == 3
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Val\u00e9rie", "family_name": "Dos Santos"},
        "roles": ["Author"],
    }
    assert subject.contributors[2] == {
        "type": "Person",
        "person": {"given_name": "Yann", "family_name": "Le Gorrec"},
        "roles": ["Author"],
    }
    assert subject.license is None
    assert subject.date_published == "2009"
    assert subject.publisher == {
        "name": "American Institute of Mathematical Sciences (AIMS)"
    }


@pytest.mark.vcr
def test_book():
    "book"
    string = "https://doi.org/10.1017/9781108348843"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1017/9781108348843"
    assert subject.type == "Book"
    assert (
        subject.url
        == "https://www.cambridge.org/core/product/identifier/9781108348843/type/book"
    )
    assert subject.title == "The Politics of the Past in Early China"
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "Vincent S.", "family_name": "Leung"},
        "roles": ["Author"],
    }
    assert subject.license == {"url": "https://www.cambridge.org/core/terms"}
    assert subject.publisher == {"name": "Cambridge University Press"}
    assert len(subject.references) == 273
    assert subject.references[0] == {
        "key": "9781108348843#EMT-rl-1_BIBe-r-273",
        "reference": "Lu Jia de lishi yishi ji qi wenhua yiyi",
        "publication_year": "1997",
        "volume": "5",
        "first_page": "67",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "identifiers": [{"identifier": "9781108348843", "identifier_type": "ISBN"}],
        "type": "BookSeries",
    }
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert subject.files is None


@pytest.mark.vcr
def test_proceedings_article():
    "proceedings article"
    string = "10.1145/3448016.3452841"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1145/3448016.3452841"
    assert subject.type == "ProceedingsArticle"
    assert subject.url == "https://dl.acm.org/doi/10.1145/3448016.3452841"
    assert subject.title == "Vector Quotient Filters"
    assert subject.additional_titles == [
        {
            "title": "Overcoming the Time/Space Trade-Off in Filter Design",
            "type": "Subtitle",
        },
    ]
    assert len(subject.contributors) == 6
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {
            "given_name": "Prashant",
            "family_name": "Pandey",
            "affiliations": [
                {
                    "name": "Lawrence Berkeley National Lab &amp; University of California, Berkeley, Berkeley, CA, USA"
                }
            ],
        },
        "roles": ["Author"],
    }
    assert subject.license == {
        "id": "CC-BY-4.0",
        "title": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/legalcode",
    }
    assert subject.date_published == "2021-06-09"
    assert subject.publisher == {"name": "ACM"}
    assert len(subject.references) == 56
    assert subject.references[-1] == {
        "key": "e_1_3_2_2_56_1",
        "id": "https://doi.org/10.5555/1364813.1364831",
        "asserted_by": "Publisher",
    }
    assert subject.funding_references == [
        {
            "funder_id": "https://ror.org/021nxhr62",
            "funder_name": "NSF (National Science Foundation)",
            "grant_number": "CCF 805476, CCF 822388, CCF 1724745,CCF 1715777, CCF 1637458, IIS 1541613, CRII 1947789, CNS 1408695, CNS 1755615, CCF 1439084, CCF 1725543, CSR 1763680, CCF 1716252, CCF 1617618, CNS 1938709, IIS 1247726, CNS-1938709,CCF-1750472,CCF-1452904,CNS-1763680",
        },
        {
            "funder_id": "https://ror.org/01bj3aw27",
            "funder_name": "DOE U.S. Department of Energy",
            "grant_number": "DE-AC02-05CH11231,17-SC-20-SC",
        },
    ]
    assert subject.container == {
        "type": "Proceedings",
        "title": "Proceedings of the 2021 International Conference on Management of Data",
        "first_page": "1386",
        "last_page": "1399",
    }
    assert subject.subjects is None
    assert subject.language is None
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert len(subject.files) == 1
    assert subject.files[0] == {
        "url": "https://dl.acm.org/doi/pdf/10.1145/3448016.3452841",
        "mime_type": "application/pdf",
    }


@pytest.mark.vcr
def test_multipe_titles():
    "multiple titles"
    string = "10.1007/s00120-007-1345-2"
    subject = Metadata(string)
    assert subject.is_valid
    assert subject.id == "https://doi.org/10.1007/s00120-007-1345-2"
    assert subject.type == "JournalArticle"
    assert subject.url == "https://link.springer.com/10.1007/s00120-007-1345-2"
    assert subject.title == "Penisverletzung durch eine Moulinette"
    assert subject.additional_titles == [
        {"title": "Penile injury caused by a Moulinette"},
        {
            "title": "Folge einer autoerotischen Selbstverstümmelung",
            "type": "Subtitle",
        },
        {"title": "Result of autoerotic self-mutilation", "type": "Subtitle"},
    ]
    assert len(subject.contributors) == 1
    assert subject.contributors[0] == {
        "type": "Person",
        "person": {"given_name": "M.", "family_name": "Lehsnau"},
        "roles": ["Author"],
    }
    assert subject.license == {"url": "https://www.springer.com/tdm"}
    assert subject.date_published == "2007-07"
    assert subject.publisher == {"name": "Springer Science and Business Media LLC"}
    assert len(subject.references) == 20
    assert subject.references[-1] == {
        "key": "1345_CR20",
        "id": "https://doi.org/10.1159/000281702",
        "publication_year": "1990",
        "volume": "45",
        "first_page": "177",
        "reference": "Wandschneider G, Hellbom B, Pummer K, Primus G (1990) Successful replantation of a totally amputated penis by using microvascular techniques. Urol Int 45: 177–180",
        "asserted_by": "Crossref",
    }
    assert subject.funding_references is None
    assert subject.container == {
        "type": "Journal",
        "identifiers": [{"identifier": "1433-0563", "identifier_type": "ISSN"}],
        "title": "Der Urologe",
        "volume": "46",
        "issue": "7",
        "first_page": "776",
        "last_page": "779",
    }
    assert subject.subjects is None
    assert subject.language == "de"
    assert subject.description is None
    assert subject.version is None
    assert subject.provider == "Crossref"
    assert len(subject.files) == 2
    assert subject.files[0] == {
        "url": "https://link.springer.com/content/pdf/10.1007/s00120-007-1345-2.pdf",
        "mime_type": "application/pdf",
    }


@pytest.mark.vcr
def test_get_random_crossref_id():
    """Random DOI from Crossref API"""
    data = get_random_crossref_id()
    assert len(data) == 1
    assert re.match("^10\\.\\d{4,5}/.+", data[0])
    # 5 random DOIs
    data = get_random_crossref_id(5)
    assert len(data) == 5
    assert re.match("^10\\.\\d{4,5}/.+", data[0])


@pytest.mark.vcr
def test_get_crossref():
    """get_crossref"""
    data = get_crossref("https://doi.org/10.1017/9781108348843")
    assert isinstance(data, dict)
    assert data.get("DOI") == "10.1017/9781108348843"


@pytest.mark.vcr
def test_read_crossref():
    """read_crossref"""
    data = get_crossref("https://doi.org/10.1017/9781108348843")
    meta = read_crossref(data)
    assert isinstance(meta, dict)
    assert meta.get("id") == "https://doi.org/10.1017/9781108348843"


@pytest.mark.vcr
def test_get_crossref_list():
    """get_crossref_list"""
    query = {"prefix": "10.5555", "type": "journal-article"}
    data = get_crossref_list(query)
    assert isinstance(data, list)
    assert len(data) == 20
    assert data[0].get("DOI") == "10.3969/j.issn.1004-4132.2010.01.020"
    assert data[0].get("type") == "journal-article"


def test_read_crossref_list():
    """read_crossref_list"""
    string = path.join(path.dirname(__file__), "fixtures", "crossref-list.json")
    subject_list = MetadataList(string)
    assert len(subject_list.items) == 20
    subject = subject_list.items[0]
    assert subject.id == "https://doi.org/10.1306/703c7c64-1707-11d7-8645000102c1865d"
    assert subject.type == "JournalArticle"


def test_get_reference():
    """get_reference"""
    doi_metadata = {
        "key": "978-1-4666-1891-6.ch004.-31",
        "doi-asserted-by": "crossref",
        "unstructured": "Sinop, A. K., & Grady, L. (2007). A seeded image segmentation framework unifying graph cuts and random walker which yields a new algorithm. Proceedings of the 2007 International Conference on Computer Vision, (pp. 1-8).",
        "DOI": "https://doi.org/10.1109/ICCV.2007.4408927",
    }
    unstructured_metadata = {
        "key": "978-1-4666-1891-6.ch004.-14",
        "first-page": "938",
        "article-title": "Algorithms for partitioning graphs and computer logic based on eigenvectors of connection matrices.",
        "volume": "15",
        "author": "W.Donath",
        "year": "1972",
        "journal-title": "IBM Technical Disclosure Bulletin",
    }
    assert {
        "key": "978-1-4666-1891-6.ch004.-31",
        "id": "https://doi.org/10.1109/iccv.2007.4408927",
        "reference": "Sinop, A. K., & Grady, L. (2007). A seeded image segmentation framework unifying graph cuts and random walker which yields a new algorithm. Proceedings of the 2007 International Conference on Computer Vision, (pp. 1-8).",
        "asserted_by": "Crossref",
    } == get_reference(doi_metadata)
    assert {
        "key": "978-1-4666-1891-6.ch004.-14",
        "reference": "Algorithms for partitioning graphs and computer logic based on eigenvectors of connection matrices.",
        "publication_year": "1972",
        "volume": "15",
        "first_page": "938",
    } == get_reference(unstructured_metadata)
    assert None is get_reference(None)
