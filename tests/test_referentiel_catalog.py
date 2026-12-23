"""Tests du catalogue de modèles (sans réseau ni QGIS)."""

from gpf_validation.core import referentiel_catalog as catalog

RAW = "https://raw.githubusercontent.com/IGNF/validator-config-gpu/main/config/cnig_PLU_2024/files.json"
PUBLISHED = "https://ignf.github.io/validator-config-gpu/config/cnig_PLU_2024/files.json"


def test_model_name_becomes_published_url():
    assert catalog.normalize_model_url(" cnig_PLU_2024 ") == PUBLISHED


def test_github_page_becomes_raw_file():
    page = "https://github.com/IGNF/validator-config-gpu/blob/main/config/cnig_PLU_2024/files.json"
    assert catalog.normalize_model_url(page) == RAW


def test_other_urls_are_untouched():
    assert catalog.normalize_model_url("https://example.org/document.json") == "https://example.org/document.json"


def test_builtin_catalogue_starts_with_pcrs_and_lists_urbanism_models():
    referentiels = catalog.builtin_referentiels()
    assert referentiels[0].nom == "CNIG_PCRS_v2.0"
    by_name = {r.nom: r for r in referentiels}
    assert by_name["cnig_PLU_2024"].url_doc == PUBLISHED
    assert by_name["cnig_PLU_2024"].plugins == "CNIG"
    assert by_name["cnig_SUP_PM1_2016"].famille == "SUP"
    assert by_name["GPU_MEC_2025"].plugins == ""
    assert len(referentiels) > 100


def test_parse_gpu_listing_keeps_model_folders_only():
    listing = [
        {"type": "dir", "name": "cnig_CC_2024"},
        {"type": "file", "name": "variables.json"},
        {"type": "dir", "name": "autre"},
    ]
    assert catalog.parse_gpu_listing(listing) == ["cnig_CC_2024"]
    assert catalog.parse_gpu_listing({"message": "rate limit"}) == []


def test_write_csv(tmp_path):
    out_path = tmp_path / "referentiels.csv"
    assert catalog.write_csv(str(out_path), catalog.builtin_referentiels(["cnig_PLU_2024"])) == 3
    content = out_path.read_text(encoding="utf-8")
    assert content.startswith("nom,titre,famille,source,plugins,url_doc")
    assert PUBLISHED in content
