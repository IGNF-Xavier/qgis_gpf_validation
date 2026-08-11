"""Tests du parsing du catalogue de référentiels (schema.data.gouv.fr).

Le module `gpf_validation.core.referentiel_catalog` n'utilise que
`urllib`/`json`/`csv` : ces tests s'exécutent sans QGIS.
"""

from gpf_validation.core.models import Referentiel
from gpf_validation.core.referentiel_catalog import builtin_referentiels, parse_schema_index, write_csv

SAMPLE_INDEX = {
    "schemas": [
        {
            "name": "cnig/pcrs",
            "title": "PCRS CNIG",
            "schema_type": "jsonschema",
            "contact": "cnig",
            "schema_url": "https://example.org/pcrs/document.json",
            "versions": [
                {"version": "1.0", "schema_url": "https://example.org/pcrs/1.0/document.json"},
                {"version": "2.0", "schema_url": "https://example.org/pcrs/2.0/document.json"},
            ],
            "status": "stable",
        },
        {
            "name": "non-json",
            "title": "Schéma non JSON",
            "schema_type": "jsonschema",
            "schema_url": "https://example.org/non-json/document.yaml",
            "versions": [],
        },
        {
            "name": "other-type",
            "title": "Autre type",
            "schema_type": "tableschema",
            "schema_url": "https://example.org/other/document.json",
            "versions": [],
        },
    ]
}


def test_parse_schema_index_filters_non_json_schema_urls():
    referentiels = parse_schema_index(SAMPLE_INDEX)
    urls_found = {r.url_doc for r in referentiels}
    assert "https://example.org/pcrs/document.json" in urls_found
    assert "https://example.org/non-json/document.yaml" not in urls_found


def test_parse_schema_index_type_filter():
    referentiels = parse_schema_index(SAMPLE_INDEX, type_filter="tableschema")
    assert len(referentiels) == 1
    assert referentiels[0].nom == "other-type"


def test_parse_schema_index_versions_all_vs_latest_only():
    all_versions = parse_schema_index(SAMPLE_INDEX, include_all_versions=True)
    pcrs = next(r for r in all_versions if r.nom == "cnig/pcrs")
    assert pcrs.versions == ("1.0", "2.0")

    latest_only = parse_schema_index(SAMPLE_INDEX, include_all_versions=False)
    pcrs_latest = next(r for r in latest_only if r.nom == "cnig/pcrs")
    assert pcrs_latest.versions == ("2.0",)


def test_builtin_referentiels_not_empty():
    referentiels = builtin_referentiels()
    assert len(referentiels) >= 1
    assert all(r.url_doc.startswith("https://") for r in referentiels)


def test_write_csv(tmp_path):
    referentiels = [
        Referentiel(nom="a", titre="A", url_doc="https://example.org/a.json", versions=("1.0",), statut="stable")
    ]
    out_path = tmp_path / "referentiels.csv"
    count = write_csv(str(out_path), referentiels)
    assert count == 1
    content = out_path.read_text(encoding="utf-8")
    assert "nom,titre,type,mandataire,url_doc,versions,statut" in content
    assert "https://example.org/a.json" in content
