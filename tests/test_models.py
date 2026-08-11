"""Tests des structures de données pures (`gpf_validation.core.models`)."""

from gpf_validation.core.models import Referentiel, ValidationSummary


def test_referentiel_display_label_and_latest_version():
    referentiel = Referentiel(nom="x", titre="Titre X", versions=("1.0", "2.0"), statut="stable")
    assert referentiel.latest_version == "2.0"
    assert referentiel.display_label == "Titre X (v2.0 — stable)"


def test_referentiel_row_roundtrip():
    referentiel = Referentiel(
        nom="x", titre="Titre X", type="jsonschema", mandataire="IGN",
        url_doc="https://x", versions=("1.0", "2.0"), statut="stable",
    )
    row = {
        "nom": referentiel.nom,
        "titre": referentiel.titre,
        "type": referentiel.type,
        "mandataire": referentiel.mandataire,
        "url_doc": referentiel.url_doc,
        "versions": "|".join(referentiel.versions),
        "statut": referentiel.statut,
    }
    assert Referentiel.from_row(row) == referentiel


def test_validation_summary_from_json_success_and_normalize():
    data = {
        "validationID": "abc",
        "status": "SUCCESS",
        "dataset_name": "jeu",
        "created": "2026-01-01T00:00:00Z",
        "arguments": {
            "model": "https://x",
            "srs": "EPSG:2154",
            "normalize": True,
            "max-errors": 30,
            "plugins": ["p1"],
            "encoding": "UTF-8",
        },
    }
    summary = ValidationSummary.from_json(data)
    assert summary.is_success is True
    assert summary.has_normalized_output is True
    assert summary.plugins == ["p1"]


def test_validation_summary_failure_has_no_normalized_output():
    summary = ValidationSummary.from_json({"validationID": "x", "status": "FAILURE", "arguments": {"normalize": True}})
    assert summary.is_success is False
    assert summary.has_normalized_output is False
