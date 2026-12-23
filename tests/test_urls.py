"""Tests de construction des URLs / payloads de l'API Validation (module pur)."""

from gpf_validation.core import urls

BASE = "https://example.org/api"


def test_validations_url_strips_trailing_slash():
    assert urls.validations_url(f"{BASE}/") == f"{BASE}/validations"


def test_retention_is_a_query_parameter():
    assert urls.create_validation_url(BASE, 7) == f"{BASE}/validations?retention=7"


def test_resource_urls():
    root = f"{BASE}/validations/abc"
    assert urls.validation_detail_url(BASE, " abc ") == root
    assert urls.results_csv_url(BASE, "abc") == f"{root}/results.csv"
    assert urls.source_file_url(BASE, "abc") == f"{root}/files/source"
    assert urls.normalized_file_url(BASE, "abc") == f"{root}/files/normalized"
    assert urls.logs_url(BASE, "abc") == f"{root}/logs"
    assert urls.abort_url(BASE, "abc") == f"{root}/abort"


def test_validation_id_cannot_change_the_route():
    assert urls.validation_detail_url(BASE, "../x?y") == f"{BASE}/validations/..%2Fx%3Fy"


def test_list_url_filters_keep_wildcard_and_clamp_limit():
    url = urls.list_validations_url(BASE, page=2, limit=500, dataset_name="jeu de *", status="success")
    assert url == f"{BASE}/validations?page=2&limit=50&dataset_name=jeu%20de%20*&status=SUCCESS"


def test_list_url_defaults():
    assert urls.list_validations_url(BASE) == f"{BASE}/validations?page=1&limit=50"


def test_start_arguments_minimal():
    args = urls.build_start_arguments("https://m.json", "EPSG:2154", 30, True, "UTF-8")
    assert args == {
        "model": "https://m.json",
        "srs": "EPSG:2154",
        "max-errors": 30,
        "normalize": True,
        "encoding": "UTF-8",
    }


def test_plugins_is_a_string_and_extra_is_nested():
    args = urls.build_start_arguments(
        "https://m.json", "EPSG:2154", 30, False, "UTF-8", plugins=["CNIG", "", "DGPR"], extra={"model": "x"}
    )
    assert args["plugins"] == "CNIG,DGPR"
    assert args["extra"] == {"model": "x"}
    assert args["model"] == "https://m.json"


def test_parse_plugins_field():
    assert urls.parse_plugins_field("a, b ,  c") == ["a", "b", "c"]
    assert urls.parse_plugins_field(None) == []
