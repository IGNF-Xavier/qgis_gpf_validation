"""Tests des structures de données pures."""

import json
from dataclasses import asdict

from gpf_validation.core.models import Referentiel, ValidationSummary, format_date


def test_referentiel_roundtrip():
    referentiel = Referentiel(nom="x", titre="X", famille="PLU", source="IGN", plugins="CNIG", url_doc="https://x")
    assert Referentiel.from_row(referentiel.to_dict()) == referentiel


def test_referentiel_reads_entries_saved_by_version_1_0():
    old = {"nom": "x", "titre": "X", "type": "t", "mandataire": "m", "url_doc": "https://x", "versions": ""}
    referentiel = Referentiel.from_row(old)
    assert (referentiel.famille, referentiel.source, referentiel.url_doc) == ("t", "m", "https://x")


def test_success_does_not_mean_no_errors():
    summary = ValidationSummary.from_json(
        {
            "validationID": "abc",
            "status": "success",
            "finished": "2026-01-12T15:30:29.245168Z",
            "arguments": {"normalize": True, "plugins": "CNIG"},
            "results": [
                {"code": "VALIDATOR_INFO", "level": "INFO", "message": "m"},
                {"code": "ATTRIBUTE_UNEXPECTED_NULL", "level": "ERROR", "fileModel": "ZONE_URBA"},
                {"code": "X", "level": "ERROR"},
            ],
        }
    )
    assert summary.is_success and summary.is_finished and summary.has_normalized_output
    assert summary.level_counts() == {"ERROR": 2, "INFO": 1}
    assert summary.issues[1].file_model == "ZONE_URBA"


def test_states_and_allowed_actions():
    running = ValidationSummary.from_json({"validationID": "x", "status": "progress"})
    assert running.can_abort and not running.is_finished and running.status_label == "En cours"
    assert not ValidationSummary.from_json({"validationID": "x", "status": "created"}).can_abort
    failed = ValidationSummary.from_json({"validationID": "x", "status": "failure", "results": None})
    assert failed.is_finished and not failed.can_abort and failed.issues == []
    deleted = ValidationSummary.from_json({"validationID": "x", "status": "deleted"})
    assert deleted.is_deleted and deleted.is_finished


def test_malformed_results_are_not_read_as_no_error():
    # Réponse observée sur le service : l'objet Java à la place de la liste.
    summary = ValidationSummary.from_json({"status": "success", "results": {"array": True, "node_type": "ARRAY"}})
    assert summary.issues == [] and not summary.issues_readable
    assert ValidationSummary.from_json({"status": "success", "results": []}).issues_readable


def test_summary_read_back_from_processing_outputs():
    """La fenêtre relit les sorties JSON des algorithmes : rien ne doit se perdre."""
    detail = ValidationSummary.from_json(
        {
            "validationID": "abc",
            "status": "success",
            "finished": "2026-12-23T10:01:00Z",
            "arguments": {"normalize": True, "srs": "EPSG:2154"},
            "results": [{"code": "X", "level": "ERROR", "fileModel": "ZONE_URBA", "featureId": "3"}],
        }
    )
    assert ValidationSummary.from_dict(json.loads(json.dumps(asdict(detail)))) == detail

    item = {"validationID": "abc", "status": "progress", "dataset_name": "a.zip", "normalize": False, "max-errors": 30}
    summary = ValidationSummary.from_listing(item)
    assert (summary.validation_id, summary.normalize, summary.max_errors, summary.can_abort) == ("abc", False, 30, True)


def test_format_date():
    assert format_date("2026-01-12T15:19:10.037805858Z") == "2026-01-12 15:19"
    assert format_date("") == ""
