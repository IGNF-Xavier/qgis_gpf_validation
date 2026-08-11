"""Tests de construction des URLs / payloads de l'API Validation.

Ces tests ne dépendent ni de Qt ni de QGIS : `gpf_validation.core.urls`
est un module 100% pur.
"""

from gpf_validation.core import urls


def test_validations_url_strips_trailing_slash():
    assert urls.validations_url("https://example.org/api/") == "https://example.org/api/validations"


def test_validation_detail_url():
    assert urls.validation_detail_url("https://example.org/api", "abc123") == "https://example.org/api/validations/abc123"


def test_results_csv_url():
    assert urls.results_csv_url("https://example.org/api", "abc") == "https://example.org/api/validations/abc/results.csv"


def test_source_and_normalized_urls():
    assert urls.source_file_url("https://example.org/api", "abc") == "https://example.org/api/validations/abc/files/source"
    assert urls.normalized_file_url("https://example.org/api", "abc") == "https://example.org/api/validations/abc/files/normalize"


def test_logs_url_pagination():
    url = urls.logs_url("https://example.org/api", "abc", page=3, limit=500)
    assert url == "https://example.org/api/validations/abc/logs?page=3&limit=500"


def test_list_validations_url_with_filters():
    url = urls.list_validations_url("https://example.org/api", page=2, limit=10, dataset_name="jeu de test", status="SUCCESS")
    assert url.startswith("https://example.org/api/validations?page=2&limit=10")
    assert "dataset_name=jeu%20de%20test" in url
    assert "status=SUCCESS" in url


def test_list_validations_url_without_optional_filters():
    assert urls.list_validations_url("https://example.org/api") == "https://example.org/api/validations?page=1&limit=100"


def test_build_start_arguments_basic():
    args = urls.build_start_arguments(
        model_url="https://example.org/model.json", srs="EPSG:2154", max_errors=30, normalize=True, encoding="UTF-8"
    )
    assert args == {
        "model": "https://example.org/model.json",
        "srs": "EPSG:2154",
        "max-errors": 30,
        "normalize": True,
        "encoding": "UTF-8",
    }


def test_build_start_arguments_with_plugins_and_extra():
    args = urls.build_start_arguments(
        model_url="https://example.org/model.json",
        srs="EPSG:2154",
        max_errors=30,
        normalize=False,
        encoding="UTF-8",
        plugins=["pluginA", "", "pluginB"],
        extra={"model": "ne-doit-pas-ecraser", "extra_field": "value"},
    )
    assert args["plugins"] == ["pluginA", "pluginB"]
    # 'extra' ne doit jamais écraser un champ connu (ici 'model').
    assert args["model"] == "https://example.org/model.json"
    assert args["extra_field"] == "value"


def test_parse_plugins_field():
    assert urls.parse_plugins_field("a, b ,  c") == ["a", "b", "c"]
    assert urls.parse_plugins_field("") == []
    assert urls.parse_plugins_field(None) == []
