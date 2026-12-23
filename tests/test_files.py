"""Tests des formats d'archive et des noms de fichiers."""

from gpf_validation.core import files


def test_accepted_archives():
    assert files.is_archive("A.ZIP") and files.is_archive("a.tar.gz") and files.is_archive("a.7z")
    assert not files.is_archive("a.gpkg")
    assert files.archive_content_type("a.tar.gz") == "application/gzip"


def test_safe_stem_keeps_table_names():
    assert files.safe_stem("ZONE_URBA") == "ZONE_URBA"
    assert files.safe_stem("Réseaux d'été (v2)") == "Reseaux_d_ete_v2"
    assert files.safe_stem("***") == "dataset"
