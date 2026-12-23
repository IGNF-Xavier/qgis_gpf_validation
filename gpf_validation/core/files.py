"""Noms et formats de fichiers (sans Qt ni QGIS)."""

from __future__ import annotations

import re
import unicodedata

from .constants import ARCHIVE_TYPES


def archive_suffix(path: str) -> str:
    """Extension d'archive reconnue (`.tar.gz` compris), ou chaîne vide."""
    lower = (path or "").lower()
    for suffix in sorted(ARCHIVE_TYPES, key=len, reverse=True):
        if lower.endswith(suffix):
            return suffix
    return ""


def is_archive(path: str) -> bool:
    return bool(archive_suffix(path))


def archive_content_type(path: str) -> str:
    return ARCHIVE_TYPES.get(archive_suffix(path), "application/octet-stream")


def safe_stem(name: str, default: str = "dataset") -> str:
    """Nom de fichier et de table sûr, dérivé d'un nom de couche.

    Le validateur reconnaît les tables d'après leur nom (ZONE_URBA,
    PointLeveReseaux...) : il faut le conserver autant que possible.
    """
    ascii_name = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", ascii_name).strip("_")
    return cleaned or default
